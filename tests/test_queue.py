"""Review queue, worktrees and author checks. Local git repos only; nothing may be left behind."""
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.models import GraphPayload  # noqa: E402,F401  (models import must come first)
from app import history, llm_provider, pipeline, review_queue, storage  # noqa: E402

SRC = textwrap.dedent('''
    def handler():
        return service()


    def service():
        return helper()


    def helper():
        return 1


    def lonely():
        return 2
''')
TEST = "from app import handler, lonely\n\n\ndef test_h():\n    assert handler() == 1\n\n\ndef test_l():\n    assert lonely() == 3\n"


def git(repo, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_DB_PATH", tmp_path / "q.db")
    monkeypatch.setattr(storage, "_local", threading.local())
    monkeypatch.setattr(storage, "_STORE_DIR", tmp_path / "store")
    monkeypatch.setattr(llm_provider, "_active_provider", None, raising=False)
    from app import trace
    trace._cache.clear()
    history.incidents.cache_clear()
    r = tmp_path / "r"
    (r / "tests").mkdir(parents=True)
    (r / "app.py").write_text(SRC)
    (r / "tests" / "__init__.py").write_text("")
    (r / "tests" / "test_app.py").write_text(TEST)
    (r / "conftest.py").write_text("")
    git(r, "init", "-q", "-b", "main"); git(r, "add", "-A"); git(r, "commit", "-qm", "base")
    git(r, "checkout", "-qb", "feat/helper")
    (r / "app.py").write_text(SRC.replace("return 1", "return 11"))
    git(r, "commit", "-qam", "change helper")
    git(r, "checkout", "-qb", "chore/lonely", "main")
    (r / "app.py").write_text(SRC.replace("return 2", "return 22") + "\n\ndef extra():\n    return 3\n")
    git(r, "commit", "-qam", "change lonely")
    git(r, "checkout", "-q", "main")
    return r


def test_queue_lists_branches_and_scores_them_from_the_base_graph(repo):
    payload = pipeline.ingest(str(repo))
    refs = {b["ref"]: b for b in review_queue.branches(str(repo), "main")}
    assert set(refs) == {"feat/helper", "chore/lonely"} and refs["feat/helper"]["ahead"] == 1
    t = review_queue.triage(payload, "main", "feat/helper")
    assert t["worst"]["name"] == "helper" and t["estimate"] and t["added"] == 1 and t["removed"] == 1
    lone = review_queue.triage(payload, "main", "chore/lonely")
    assert lone["worst"]["name"] == "lonely" and lone["new_functions"] == 1    # `extra` is counted, not scored
    assert t["worst"]["score"] > lone["worst"]["score"]                         # helper has callers, lonely none


def test_worktrees_open_update_evict_and_leave_nothing_behind(repo, monkeypatch):
    monkeypatch.setattr(review_queue, "MAX_WORKTREES", 1)
    a = review_queue.open_worktree(str(repo), "feat/helper")
    assert (a / "app.py").read_text().count("return 11") == 1
    g = pipeline.ingest(str(a))
    assert storage.find_graph_by_repo_path(str(a)) == g.graph_id
    again = review_queue.open_worktree(str(repo), "feat/helper")               # reused, not re-created
    assert again == a
    b = review_queue.open_worktree(str(repo), "chore/lonely")                  # evicts the older one
    assert not a.exists() and b.exists() and storage.find_graph_by_repo_path(str(a)) is None
    review_queue.remove_worktree(str(repo), "chore/lonely")
    assert review_queue.worktrees(str(repo)) == [] and not b.exists()
    listed = subprocess.run(["git", "worktree", "list"], cwd=repo, capture_output=True, text=True).stdout
    assert len(listed.strip().splitlines()) == 1                               # only the main checkout


def test_run_tests_reports_each_reaching_test(repo):
    got = review_queue.run_tests(str(repo), ["tests/test_app.py::test_h", "tests/test_app.py::test_l",
                                             "tests/test_app.py::test_missing", "--evil", "x.py; rm -rf /"])
    assert got["outcomes"] == {"tests/test_app.py::test_h": "passed", "tests/test_app.py::test_l": "failed",
                               "tests/test_app.py::test_missing": "not run"}    # bad ids never reach pytest
    assert not list(Path(repo).glob("**/*.xml"))                               # the junit file was a temp file
    assert review_queue.run_tests(str(repo), [])["outcomes"] == {}


def test_notes_round_trip_and_reject_bad_input(repo):
    data = review_queue.write_notes(str(repo), "abc", {"app.py::helper": {"hash": "h1", "note": "checked by hand",
                                                                          "tests": [{"id": "t", "outcome": "passed"}]}})
    assert review_queue.read_notes(str(repo)) == data and data["chunks"]["app.py::helper"]["head"] == "abc"
    with pytest.raises(ValueError):
        review_queue.write_notes(str(repo), "abc", {"no-separator": {"hash": "h"}})


def test_parts_groups_connected_changes():
    row = lambda i, callers: {"id": i, "name": i, "file": f"{i}.py", "hunks": [[1, 10]], "direct": [{"id": c} for c in callers]}  # noqa: E731
    got = review_queue.parts([row("a", ["x"]), row("b", ["x"]), row("c", ["a"]), row("d", [])])
    assert sorted(sorted(g["chunks"]) for g in got) == [["a", "b", "c"], ["d"]]   # shared caller x, c calls into a


def test_endpoints_run_reaching_tests_list_the_queue_and_open_a_branch(repo, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)   # never call the real API from a test
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    from app import ai_review
    monkeypatch.setattr(ai_review, "ENV_FILE", repo / "no.env")      # nor from the developer's .env
    from fastapi import HTTPException
    from app import main
    from app.models import QueueOpenRequest, ReviewAIRequest, ReviewTestsRequest
    payload = pipeline.ingest(str(repo))
    (repo / "app.py").write_text(SRC.replace("return 1", "return 1  # same"))
    out = main.review_change(payload.graph_id, "HEAD")
    (helper,) = out["functions"]
    assert "tests/test_app.py::test_h" in helper["impact"]["tests"]["run"] and out["parts"] and "ai_available" in out
    ran = main.review_tests(ReviewTestsRequest(graph_id=payload.graph_id, chunk_id=helper["id"]))
    assert ran["outcomes"] == {"tests/test_app.py::test_h": "passed"} and ran["hash"] == helper["hash"]
    q = main.review_queue_list(payload.graph_id, "main")
    assert [b["ref"] for b in q["branches"]][0] == "feat/helper"                 # worst first
    opened = main.review_queue_open(QueueOpenRequest(graph_id=payload.graph_id, ref="feat/helper"))
    full = main.review_change(opened["graph_id"], "main", committed=True)
    assert [r["name"] for r in full["functions"]] == ["helper"]
    main.review_queue_remove(payload.graph_id, "feat/helper")
    assert review_queue.worktrees(str(repo)) == []
    with pytest.raises(HTTPException):
        main.review_ai(ReviewAIRequest(graph_id=payload.graph_id, chunk_ids=[helper["id"]]))   # no key: refused


def test_a_test_run_that_cannot_start_says_why(repo, monkeypatch):
    monkeypatch.setenv("FLOWIFY_TEST_PYTHON", sys.executable)
    (repo / "tests" / "test_app.py").write_text("import not_a_module_xyz\n\ndef test_h():\n    pass\n")
    got = review_queue.run_tests(str(repo), ["tests/test_app.py::test_h"])
    assert got["error"].startswith("pytest could not run") and "not_a_module_xyz" in got["output"]


def test_refs_that_sanitise_alike_get_separate_worktrees():
    assert review_queue.worktree_path("r", "feature/a") != review_queue.worktree_path("r", "feature_a")


def test_repo_info_branches_commits_and_switching(repo):
    from app import main
    from app.models import LocalChangesRequest, QueueOpenRequest
    git(repo, "remote", "add", "origin", "https://github.com/acme/widgets.git")
    info = review_queue.repo_info(str(repo))
    assert info["name"] == "acme/widgets" and info["github"] == "acme/widgets" and info["branch"] == "main"
    assert set(info["branches"]) == {"main", "feat/helper", "chore/lonely"} and info["default_branch"] == "main" and not info["clone"]
    assert review_queue.ref_for(str(repo), "feat/helper") == "feat/helper"
    assert review_queue.ref_for(str(repo), "gone") == "origin/gone"
    log = review_queue.commits(str(repo), "feat/helper")
    assert [c["subject"] for c in log] == ["change helper", "base"] and log[0]["when"] > 0

    payload = pipeline.ingest(str(repo))
    assert main.open_branch(QueueOpenRequest(graph_id=payload.graph_id, ref="main")) == {"graph_id": payload.graph_id, "ref": "main", "worktree": False}
    other = main.open_branch(QueueOpenRequest(graph_id=payload.graph_id, ref="feat/helper"))
    assert other["worktree"] and other["graph_id"] != payload.graph_id
    review_queue.remove_worktree(str(repo), "feat/helper")

    (repo / "app.py").write_text(SRC.replace("return 1", "return 111"))   # what a coding agent left behind
    out = main.mcp_local_changes(LocalChangesRequest(repo_path=str(repo)))
    assert out["graph_id"] == payload.graph_id and [c["name"] for c in out["chunks"]] == ["helper"]
    assert out["chunks"][0]["bucket"] in ("must", "glance", "skim") and "helper" in out["markdown"]
    assert out["ui_url"].endswith(f"?graph_id={payload.graph_id}&mode=local")


def test_pull_requests_come_from_github_and_only_from_github(monkeypatch):
    calls = []
    monkeypatch.setattr(review_queue, "_github", lambda slug, path, token=None: calls.append((slug, path)) or [{
        "number": 7, "title": "Fix it", "user": {"login": "ada"}, "head": {"ref": "fix"}, "base": {"ref": "main"},
        "draft": False, "html_url": "https://github.com/acme/widgets/pull/7", "updated_at": "2026-11-30T10:00:00Z"}])
    (pr,) = review_queue.pull_requests("acme/widgets")
    assert pr["number"] == 7 and pr["author"] == "ada" and pr["base"] == "main" and pr["updated"] > 0
    assert calls[0][0] == "acme/widgets"
    assert review_queue.github_slug("git@github.com:acme/widgets.git") == "acme/widgets"
    assert review_queue.github_slug("https://gitlab.com/acme/widgets") is None


def test_hosted_demo_reviews_prs_and_commit_ranges_only_with_a_token(repo, tmp_path, monkeypatch):
    from fastapi import HTTPException
    from app import cloner, hosted, main
    from app.models import HostedReviewRequest, QueueOpenRequest
    bare = tmp_path / "remote.git"                           # stands in for github.com/acme/widgets
    subprocess.run(["git", "clone", "-q", "--bare", str(repo), str(bare)], check=True)
    git(repo, "push", "-q", str(bare), "feat/helper:refs/pull/1/head")
    url, token = "https://github.com/acme/widgets", "ghp_" + "a" * 36
    real_env = hosted.env

    def env(t):
        e = real_env(t)
        e.update(GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_1=f"url.{bare.as_uri()}.insteadOf", GIT_CONFIG_VALUE_1=url,
                 GIT_ALLOW_PROTOCOL="https:file")
        return e
    monkeypatch.setattr(hosted, "env", env)
    monkeypatch.setattr(cloner, "FLOWIFY_WORKDIR", str(tmp_path / "work"))
    monkeypatch.setattr(main, "IS_SERVER_MODE", True)
    monkeypatch.setattr(review_queue, "_github", lambda slug, path, token=None: {"base": {"ref": "main"}, "title": "Change helper"})
    home = pipeline.ingest(str(repo))
    storage.set_repo_path(home.graph_id, url)
    storage.set_owner(home.graph_id, "s1")
    session = main._session_ctx.set("s1")
    try:
        info = main.repo_details(home.graph_id)                # no token: what the UI greys out
        assert info["hosted"] and not info["token"] and info["branches"] == []
        with pytest.raises(HTTPException) as no_token:
            main.review_hosted(HostedReviewRequest(graph_id=home.graph_id, pr=1))
        assert no_token.value.status_code == 401

        reset = hosted.token_ctx.set(token)
        try:
            info = main.repo_details(home.graph_id)
            assert info["default_branch"] == "main" and set(info["branches"]) == {"main", "feat/helper", "chore/lonely"}
            pr = main.review_hosted(HostedReviewRequest(graph_id=home.graph_id, pr=1))
            assert pr["label"] == "#1 Change helper" and pr["base"] == "origin/main" and pr["review"]["hosted"]
            (helper,) = pr["review"]["functions"]
            assert helper["name"] == "helper" and not pr["review"]["ai_available"]
            assert main.get_node_source(pr["graph_id"], helper["id"])["code"]   # source outlives the checkout
            clone = hosted.clone(url, token, "s1")
            assert review_queue.worktrees(str(clone)) == [] and storage.repo_path(pr["graph_id"]) == url
            assert "a" * 36 not in (clone / ".git" / "config").read_text()       # the token is never written down

            assert [c["subject"] for c in main.list_commits(home.graph_id)["commits"]] == ["base"]
            branch = main.open_branch(QueueOpenRequest(graph_id=home.graph_id, ref="feat/helper"))
            log = main.list_commits(branch["graph_id"])["commits"]
            assert [c["subject"] for c in log] == ["change helper", "base"]
            rng = main.review_hosted(HostedReviewRequest(graph_id=branch["graph_id"], base=log[1]["short"], head=log[0]["short"]))
            assert [f["name"] for f in rng["review"]["functions"]] == ["helper"]
            with pytest.raises(HTTPException):
                main.review_hosted(HostedReviewRequest(graph_id=home.graph_id, base="nope", head=log[0]["short"]))
        finally:
            hosted.token_ctx.reset(reset)
    finally:
        main._session_ctx.reset(session)
    assert hosted.sweep(0) == 1 and not any((tmp_path / "work" / "flowify-hosted").iterdir())
