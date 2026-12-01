"""Git work on the hosted demo, only for a visitor who brings a GitHub token.

A server-mode instance keeps no checkout of its own. A visitor's token (the X-Flowify-GitHub-Token
header, held in `token_ctx` for one request, never logged or stored) unlocks branches, pull requests
and commit compare, read-only. Each clone belongs to one session and one repository, so a private
repository fetched with one visitor's token is never served to another. Clones are shallow (DEPTH
commits, deepened once when a branch point is further back) and the janitor removes them with the
graphs. Test runs, Claude notes and author notes stay local-only: the first runs the repository's code.
"""
from __future__ import annotations

import base64
import contextvars
import hashlib
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from app import cloner, review_queue

token_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("github_token", default="")
_TOKEN = re.compile(r"^[A-Za-z0-9_]{20,255}$")
DEPTH = 200
DEEPEN = 800


def _rmtree(path: Path) -> None:
    """rmtree that also removes git's read-only object files (Windows refuses those otherwise)."""
    def retry(func, p, _exc):
        os.chmod(p, 0o700)
        func(p)
    if path.exists():
        shutil.rmtree(path, onerror=retry)


class HostedGitError(ValueError):
    """A git step failed; the message is safe to show (it never contains the token)."""


def valid_token(token: str) -> bool:
    return bool(_TOKEN.match(token or ""))


def env(token: str) -> dict:
    """The clone hardening plus the token as an HTTP header for github.com only. Never in argv or a
    URL: either would put it in the process list or in .git/config."""
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return {**os.environ, **cloner._CLONE_ENV, "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
            "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}"}


def _run(token: str, *args: str, timeout: int = cloner.CLONE_TIMEOUT) -> str:
    try:
        return subprocess.run(["git", *args], env=env(token), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", check=True, timeout=timeout).stdout
    except subprocess.TimeoutExpired as e:
        raise HostedGitError(f"git took longer than {timeout} s") from e
    except subprocess.CalledProcessError as e:
        if re.search(r"Authentication failed|could not read Username|Repository not found", e.stderr or ""):
            raise HostedGitError("GitHub did not accept this token for this repository.") from e
        last = ((e.stderr or "").strip().splitlines() or [f"git exited {e.returncode}"])[-1]
        raise HostedGitError(last.replace(token, "***")[:300]) from e


def root() -> Path:
    return Path(cloner.FLOWIFY_WORKDIR) / "flowify-hosted"


def remote_branches(url: str, token: str) -> tuple[str, list]:
    """(default branch, every branch) from `git ls-remote`, without cloning."""
    url = cloner.validate_repo_url(url)
    head = re.search(r"^ref: refs/heads/(\S+)\s+HEAD", _run(token, "ls-remote", "--symref", url, "HEAD"), re.M)
    names = [l.split("refs/heads/", 1)[1] for l in _run(token, "ls-remote", "--heads", url).splitlines() if "refs/heads/" in l]
    default = head[1] if head else (names[0] if names else "main")
    return default, sorted(names, key=lambda b: (b != default, b))[:300]


def clone(url: str, token: str, owner: str) -> Path:
    """This session's shallow clone of `url` (no working tree), made once and reused."""
    url = cloner.validate_repo_url(url)
    path = root() / hashlib.sha1(f"{owner}\n{url}".encode()).hexdigest()[:16]
    if not (path / ".git").is_dir():
        _rmtree(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            _run(token, "clone", "-q", "--no-checkout", f"--depth={DEPTH}", "--", url, str(path))
        except HostedGitError:
            _rmtree(path)
            raise
        if cloner._dir_size_mb(path) > cloner.MAX_CLONE_MB:
            _rmtree(path)
            raise HostedGitError(f"the repository's recent history is larger than {cloner.MAX_CLONE_MB} MB")
    os.utime(path)
    return path


def fetch(path: Path, token: str, *refspecs: str, depth: str = f"--depth={DEPTH}") -> None:
    _run(token, "-C", str(path), "fetch", "-q", "--no-tags", depth, "origin", *refspecs)


def ensure_merge_base(path: Path, token: str, base: str, head: str, refspecs: tuple) -> None:
    """The review diffs from the branch point; deepen once when the shallow clone does not reach it."""
    for attempt in range(2):
        if review_queue._git(str(path), "merge-base", base, head).strip():
            return
        if attempt == 0:
            fetch(path, token, *refspecs, depth=f"--deepen={DEEPEN}")
    raise HostedGitError(f"{head} branched from {base} more than {DEPTH + DEEPEN} commits ago; review it locally")


def branch_ref(path: Path, token: str, branch: str) -> str:
    """Fetch one branch into the clone and return its ref."""
    if not review_queue._BRANCH.match(branch):
        raise HostedGitError(f"'{branch[:50]}' is not a branch name")
    fetch(path, token, f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    return f"origin/{branch}"


def pull_request(path: Path, token: str, slug: str, number: int) -> tuple[str, str, str]:
    """Fetch a PR's head and base into the clone. Returns (head ref, base ref, title)."""
    pr = review_queue._github(slug, f"/pulls/{int(number)}", token)
    base = pr["base"]["ref"]
    if not review_queue._BRANCH.match(base):
        raise HostedGitError(f"unexpected base branch name {base[:50]!r}")
    head = f"refs/flowify/pr/{int(number)}"
    specs = (f"+refs/pull/{int(number)}/head:{head}", f"+refs/heads/{base}:refs/remotes/origin/{base}")
    fetch(path, token, *specs)
    ensure_merge_base(path, token, f"origin/{base}", head, specs)
    return head, f"origin/{base}", pr["title"]


def sweep(older_than_s: float) -> int:
    """Remove clones untouched for `older_than_s` (the janitor calls this with the graph TTL)."""
    gone, cutoff = 0, time.time() - older_than_s
    for p in root().iterdir() if root().is_dir() else []:
        if p.is_dir() and p.stat().st_mtime < cutoff:
            _rmtree(p)
            gone += 1
    return gone
