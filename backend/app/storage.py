"""SQLite-backed graph store.

Replaces the previous flat-JSON approach with a single SQLite database at
$FLOWIFY_STORE/flowify.db, giving:

  - Atomic writes (no half-written graph files)
  - Partial reads: load_light() omits code_snippet for query/expand hot paths
  - Proper list/delete without filesystem scanning
  - WAL mode for concurrent reader + writer access

Public API (unchanged from callers' perspective, plus two additions):
  new_graph_id()            → str
  save(payload)             → None
  load(graph_id)            → GraphPayload | None        (includes code_snippet)
  load_light(graph_id)      → GraphPayload | None        (omits  code_snippet)
  list_graphs()             → list[str]
  delete(graph_id)          → bool                       (NEW)
  store_meta(gid, key, val) → None
  load_meta(gid, key)       → dict | None
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, List, Optional

from .models import (
    FunctionEdge,
    FunctionNode,
    GraphPayload,
    ModuleEdge,
    ModuleNode,
    SemanticEdge,
)

# ── Store location ─────────────────────────────────────────────────────────────
_STORE_DIR = Path(os.environ.get("FLOWIFY_STORE", "_store"))
_STORE_DIR.mkdir(parents=True, exist_ok=True)
_DB_PATH = _STORE_DIR / "flowify.db"

# ── Thread-local SQLite connection ─────────────────────────────────────────────
_local = threading.local()


def _conn() -> sqlite3.Connection:
    """Return (or open) a per-thread SQLite connection."""
    if not hasattr(_local, "db"):
        db = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")    # concurrent reads + single writer
        db.execute("PRAGMA synchronous=NORMAL")  # fsync on checkpoint, not every commit
        db.execute("PRAGMA foreign_keys=ON")
        # Cap the page cache explicitly. SQLite's default is ~2MB per connection
        # but it's negative-valued ("KiB") vs positive ("pages") and grows with
        # use — and this process has a hard 512MB ceiling on the hosted tier,
        # where page cache competes with the ingest working set for the same
        # budget. Negative = KiB, so this is a firm 8MB per connection.
        db.execute("PRAGMA cache_size=-8000")
        _init_schema(db)
        _local.db = db
    return _local.db


@contextmanager
def _tx() -> Iterator[sqlite3.Cursor]:
    """Yield a cursor inside an explicit transaction; rollback on error."""
    db = _conn()
    cur = db.cursor()
    try:
        yield cur
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close()


# ── Schema ─────────────────────────────────────────────────────────────────────

_SCHEMA = """
CREATE TABLE IF NOT EXISTS graphs (
    graph_id    TEXT PRIMARY KEY,
    repo_path   TEXT NOT NULL,
    cir_version TEXT,
    created_at  REAL DEFAULT (unixepoch()),
    owner       TEXT
);

CREATE TABLE IF NOT EXISTS nodes (
    id               TEXT NOT NULL,
    graph_id         TEXT NOT NULL,
    name             TEXT,
    file_path        TEXT,
    type             TEXT,
    kind             TEXT,
    source_language  TEXT,
    qualified_name   TEXT,
    lineno           INTEGER,
    summary          TEXT,
    semantics        TEXT,            -- JSON SemanticMetadata | NULL
    adapter_metadata TEXT,            -- JSON dict
    signature        TEXT,            -- JSON CIRSignature | NULL
    source_span      TEXT,            -- JSON CIRSourceSpan | NULL
    code_snippet     TEXT,            -- stored last; omitted in light reads
    PRIMARY KEY (id, graph_id)
);
CREATE INDEX IF NOT EXISTS idx_nodes_graph ON nodes(graph_id);

CREATE TABLE IF NOT EXISTS edges (
    rowid        INTEGER PRIMARY KEY AUTOINCREMENT,
    graph_id     TEXT NOT NULL,
    source_id    TEXT NOT NULL,
    target_id    TEXT NOT NULL,
    type         TEXT,
    relationship TEXT,
    adapter_meta TEXT             -- JSON dict
);
CREATE INDEX IF NOT EXISTS idx_edges_graph ON edges(graph_id);

CREATE TABLE IF NOT EXISTS module_nodes (
    id                  TEXT NOT NULL,
    graph_id            TEXT NOT NULL,
    name                TEXT,
    description         TEXT,
    depth_level         INTEGER,
    linked_fn_ids       TEXT,    -- JSON list[str]
    is_entry_point      INTEGER DEFAULT 0,
    entry_functions     TEXT,    -- JSON list[str]
    control_flow_groups TEXT,    -- JSON dict
    submodule_type      TEXT,
    PRIMARY KEY (id, graph_id)
);
CREATE INDEX IF NOT EXISTS idx_modnodes_graph ON module_nodes(graph_id);

CREATE TABLE IF NOT EXISTS module_edges (
    rowid            INTEGER PRIMARY KEY AUTOINCREMENT,
    graph_id         TEXT NOT NULL,
    source_module_id TEXT NOT NULL,
    target_module_id TEXT NOT NULL,
    type             TEXT DEFAULT 'FLOW'
);
CREATE INDEX IF NOT EXISTS idx_modedges_graph ON module_edges(graph_id);

CREATE TABLE IF NOT EXISTS module_to_functions (
    graph_id    TEXT NOT NULL,
    module_id   TEXT NOT NULL,
    function_id TEXT NOT NULL,
    PRIMARY KEY (graph_id, module_id, function_id)
);
CREATE INDEX IF NOT EXISTS idx_m2f_graph ON module_to_functions(graph_id);

CREATE TABLE IF NOT EXISTS semantic_edges (
    rowid       INTEGER PRIMARY KEY AUTOINCREMENT,
    graph_id    TEXT NOT NULL,
    type        TEXT,
    source_id   TEXT,
    target_id   TEXT,
    confidence  REAL,
    description TEXT,
    inferred_by TEXT
);
CREATE INDEX IF NOT EXISTS idx_semedges_graph ON semantic_edges(graph_id);

CREATE TABLE IF NOT EXISTS metadata (
    graph_id TEXT NOT NULL,
    key      TEXT NOT NULL,
    value    TEXT,            -- JSON
    PRIMARY KEY (graph_id, key)
);
"""


def _init_schema(db: sqlite3.Connection) -> None:
    db.executescript(_SCHEMA)
    _migrate(db)


def _migrate(db: sqlite3.Connection) -> None:
    """Additive, idempotent schema upgrades for DBs created before a column
    existed. CREATE TABLE IF NOT EXISTS above only helps fresh databases —
    an existing flowify.db from before session scoping needs its `owner`
    column added explicitly."""
    cols = {row["name"] for row in db.execute("PRAGMA table_info(graphs)")}
    if "owner" not in cols:
        db.execute("ALTER TABLE graphs ADD COLUMN owner TEXT")
    db.commit()


# ── Helpers ────────────────────────────────────────────────────────────────────

def _j(v) -> Optional[str]:
    """Serialize v to a JSON string (None if v is None)."""
    if v is None:
        return None
    if hasattr(v, "model_dump"):
        return json.dumps(v.model_dump())
    return json.dumps(v)


def _row_to_node(row: sqlite3.Row, include_code: bool) -> FunctionNode:
    return FunctionNode(
        id=row["id"],
        name=row["name"] or "",
        file_path=row["file_path"] or "",
        type=row["type"] or "function",
        kind=row["kind"],
        source_language=row["source_language"] or "unknown",
        qualified_name=row["qualified_name"],
        lineno=row["lineno"],
        summary=row["summary"],
        semantics=json.loads(row["semantics"]) if row["semantics"] else None,
        adapter_metadata=json.loads(row["adapter_metadata"]) if row["adapter_metadata"] else {},
        signature=json.loads(row["signature"]) if row["signature"] else None,
        source_span=json.loads(row["source_span"]) if row["source_span"] else None,
        code_snippet=row["code_snippet"] if include_code else None,
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def new_graph_id() -> str:
    return uuid.uuid4().hex[:12]


def save(payload: GraphPayload, owner: Optional[str] = None) -> None:
    """Persist a full GraphPayload atomically, replacing any previous version.

    *owner* tags the graph with a session id (server mode) so it can be
    scoped to the caller who created it. Re-saving an existing graph_id
    (e.g. on /update) without an owner preserves whatever owner it already
    had, rather than clearing it.
    """
    gid = payload.graph_id
    with _tx() as cur:
        cur.execute(
            """INSERT INTO graphs(graph_id, repo_path, cir_version, owner) VALUES (?,?,?,?)
               ON CONFLICT(graph_id) DO UPDATE SET
                 repo_path=excluded.repo_path,
                 cir_version=excluded.cir_version,
                 owner=COALESCE(excluded.owner, graphs.owner)""",
            (gid, payload.repo_path, payload.cir_version, owner),
        )

        # Clear old rows so re-ingestion is a clean replace, not an append
        for tbl in ("nodes", "edges", "module_nodes", "module_edges",
                    "module_to_functions", "semantic_edges"):
            cur.execute(f"DELETE FROM {tbl} WHERE graph_id=?", (gid,))

        # nodes
        cur.executemany(
            """INSERT INTO nodes
               (id, graph_id, name, file_path, type, kind, source_language,
                qualified_name, lineno, summary, semantics, adapter_metadata,
                signature, source_span, code_snippet)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            # Generator, not a list: executemany consumes it lazily, so the
            # serialized tuples (including the JSON blobs _j builds) never exist
            # as a second full copy of the graph alongside the model objects.
            (
                (
                    n.id, gid, n.name, n.file_path, n.type, n.kind,
                    n.source_language, n.qualified_name, n.lineno, n.summary,
                    _j(n.semantics), _j(n.adapter_metadata),
                    _j(n.signature), _j(n.source_span), n.code_snippet,
                )
                for n in payload.function_nodes
            ),
        )

        # edges
        cur.executemany(
            """INSERT INTO edges
               (graph_id, source_id, target_id, type, relationship, adapter_meta)
               VALUES (?,?,?,?,?,?)""",
            (
                (gid, e.source_id, e.target_id, e.type, e.relationship,
                 _j(e.adapter_metadata))
                for e in payload.function_edges
            ),
        )

        # module nodes
        cur.executemany(
            """INSERT INTO module_nodes
               (id, graph_id, name, description, depth_level, linked_fn_ids,
                is_entry_point, entry_functions, control_flow_groups, submodule_type)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            [
                (
                    m.id, gid, m.name, m.description, m.depth_level,
                    _j(m.linked_function_ids), int(m.is_entry_point),
                    _j(m.entry_functions), _j(m.control_flow_groups),
                    m.submodule_type,
                )
                for m in payload.module_nodes
            ],
        )

        # module edges
        cur.executemany(
            """INSERT INTO module_edges
               (graph_id, source_module_id, target_module_id, type)
               VALUES (?,?,?,?)""",
            [(gid, e.source_module_id, e.target_module_id, e.type)
             for e in payload.module_edges],
        )

        # module → functions mapping
        m2f_rows = [
            (gid, mod_id, fn_id)
            for mod_id, fn_ids in payload.module_to_functions.items()
            for fn_id in fn_ids
        ]
        if m2f_rows:
            cur.executemany(
                """INSERT OR IGNORE INTO module_to_functions
                   (graph_id, module_id, function_id) VALUES (?,?,?)""",
                m2f_rows,
            )

        # semantic edges
        if payload.semantic_edges:
            cur.executemany(
                """INSERT INTO semantic_edges
                   (graph_id, type, source_id, target_id, confidence, description, inferred_by)
                   VALUES (?,?,?,?,?,?,?)""",
                [
                    (gid, e.type, e.source_id, e.target_id,
                     e.confidence, e.description, e.inferred_by)
                    for e in payload.semantic_edges
                ],
            )


def _load_payload(graph_id: str, include_code: bool, modules_only: bool = False) -> Optional[GraphPayload]:
    db = _conn()

    hdr = db.execute(
        "SELECT repo_path, cir_version FROM graphs WHERE graph_id=?",
        (graph_id,),
    ).fetchone()
    if hdr is None:
        return None

    # nodes — omit code_snippet column in light mode.
    # Iterate the cursor rather than .fetchall(): fetchall materializes every
    # sqlite3.Row *in addition to* the model objects built from them, so peak
    # memory was holding two full copies of the graph at once.
    if modules_only:
        node_rows = []
    elif include_code:
        node_rows = db.execute(
            "SELECT * FROM nodes WHERE graph_id=?", (graph_id,)
        )
    else:
        node_rows = db.execute(
            """SELECT id, graph_id, name, file_path, type, kind, source_language,
                      qualified_name, lineno, summary, semantics, adapter_metadata,
                      signature, source_span, NULL AS code_snippet
               FROM nodes WHERE graph_id=?""",
            (graph_id,),
        )
    function_nodes = [_row_to_node(r, include_code) for r in node_rows]

    # edges
    edge_rows = [] if modules_only else db.execute(
        "SELECT * FROM edges WHERE graph_id=?", (graph_id,)
    )
    function_edges = [
        FunctionEdge(
            type=r["type"],
            relationship=r["relationship"],
            source_id=r["source_id"],
            target_id=r["target_id"],
            adapter_metadata=json.loads(r["adapter_meta"]) if r["adapter_meta"] else {},
        )
        for r in edge_rows
    ]

    # module nodes
    mod_rows = db.execute(
        "SELECT * FROM module_nodes WHERE graph_id=?", (graph_id,)
    ).fetchall()
    module_nodes = [
        ModuleNode(
            id=r["id"],
            name=r["name"] or "",
            description=r["description"] or "",
            depth_level=r["depth_level"] or 1,
            linked_function_ids=json.loads(r["linked_fn_ids"]) if r["linked_fn_ids"] else [],
            is_entry_point=bool(r["is_entry_point"]),
            entry_functions=json.loads(r["entry_functions"]) if r["entry_functions"] else [],
            control_flow_groups=json.loads(r["control_flow_groups"]) if r["control_flow_groups"] else {},
            submodule_type=r["submodule_type"],
        )
        for r in mod_rows
    ]

    # module edges
    medge_rows = db.execute(
        "SELECT * FROM module_edges WHERE graph_id=?", (graph_id,)
    ).fetchall()
    module_edges = [
        ModuleEdge(
            source_module_id=r["source_module_id"],
            target_module_id=r["target_module_id"],
            type=r["type"],
        )
        for r in medge_rows
    ]

    # module → functions
    m2f_rows = db.execute(
        "SELECT module_id, function_id FROM module_to_functions WHERE graph_id=?",
        (graph_id,),
    ).fetchall()
    module_to_functions: Dict[str, List[str]] = {}
    for r in m2f_rows:
        module_to_functions.setdefault(r["module_id"], []).append(r["function_id"])

    # semantic edges
    sem_rows = db.execute(
        "SELECT * FROM semantic_edges WHERE graph_id=?", (graph_id,)
    ).fetchall()
    semantic_edges = [
        SemanticEdge(
            type=r["type"],
            source_id=r["source_id"],
            target_id=r["target_id"],
            confidence=r["confidence"] if r["confidence"] is not None else 1.0,
            description=r["description"],
            inferred_by={None: "heuristic", "": "heuristic", "bob": "llm"}.get(r["inferred_by"], r["inferred_by"]),
        )
        for r in sem_rows
    ]

    return GraphPayload(
        graph_id=graph_id,
        repo_path=hdr["repo_path"],
        cir_version=hdr["cir_version"] or "cir.v1",
        function_nodes=function_nodes,
        function_edges=function_edges,
        module_nodes=module_nodes,
        module_edges=module_edges,
        module_to_functions=module_to_functions,
        semantic_edges=semantic_edges,
    )


def load(graph_id: str) -> Optional[GraphPayload]:
    """Load a full GraphPayload including code_snippet on every node.

    Use for any path that may re-summarize or re-save the graph
    (pipeline.update, generate_descriptions, update_node_importance).
    """
    return _load_payload(graph_id, include_code=True)


def load_light(graph_id: str) -> Optional[GraphPayload]:
    """Load a GraphPayload with code_snippet=None on all nodes.

    Significantly faster for large graphs. Safe for all read-only paths:
    query, expand, impact analysis, graph display, analytics.
    """
    return _load_payload(graph_id, include_code=False)


def load_modules(graph_id: str) -> Optional[GraphPayload]:
    """The module layer only: no function nodes or edges."""
    return _load_payload(graph_id, include_code=False, modules_only=True)


def view_rows(graph_id: str, depth: int) -> tuple:
    """Just the fields collapse_for_depth reads, as plain dicts."""
    if depth <= 1:
        return {}, []
    db, strs = _conn(), {}
    share = lambda s: strs.setdefault(s, s)
    meta = "adapter_metadata" if depth >= 3 else "NULL"
    nodes = {}
    for i, name, fp, typ, summary, md in db.execute(
        f"SELECT id, name, file_path, type, summary, {meta} FROM nodes WHERE graph_id=?", (graph_id,)
    ):
        # Same defaults as _row_to_node, for rows written by older versions.
        nodes[share(i)] = {"name": name or "", "file_path": share(fp or ""), "type": share(typ or "function"),
                           "summary": summary,
                           "adapter_metadata": json.loads(md) if md else {}}
    edges = [
        {"source_id": share(s), "target_id": share(t), "type": share(k), "relationship": share(r)}
        for s, t, k, r in db.execute(
            "SELECT source_id, target_id, type, relationship FROM edges "
            "WHERE graph_id=? AND (relationship='INVOKES' OR type='CALLS')", (graph_id,))
    ]
    return nodes, edges


def list_graphs(owner: Optional[str] = None) -> list[str]:
    """Return stored graph IDs, newest first. If *owner* is given, only
    graphs tagged with that session id are returned (server-mode scoping);
    graphs with no owner (created before scoping existed, or in local mode)
    are never returned when an owner filter is active."""
    if owner is not None:
        rows = _conn().execute(
            "SELECT graph_id FROM graphs WHERE owner=? ORDER BY created_at DESC",
            (owner,),
        )
    else:
        rows = _conn().execute("SELECT graph_id FROM graphs ORDER BY created_at DESC")
    return [r[0] for r in rows]


def get_owner(graph_id: str) -> Optional[str]:
    row = _conn().execute("SELECT owner FROM graphs WHERE graph_id=?", (graph_id,)).fetchone()
    return row["owner"] if row else None


def find_graph_by_repo_path(repo_path: str) -> Optional[str]:
    """Return the graph_id already ingested from this exact repo_path/URL,
    or None. Used to make /mcp/ingest idempotent without loading every
    stored graph into memory to compare repo_path (the old approach)."""
    row = _conn().execute(
        "SELECT graph_id FROM graphs WHERE repo_path=? ORDER BY created_at DESC LIMIT 1",
        (repo_path,),
    ).fetchone()
    return row["graph_id"] if row else None


def call_index(graph_id: str) -> dict:
    """Everything a trace needs, as plain dicts and without building the
    Pydantic payload: `calls` (source -> [(target, line, ctx, confidence, reason)] in
    the order the calls appear in the source), `callers` (target -> count) and
    `module_of` (function id -> module name)."""
    db = _conn()
    calls: dict = {}
    callers: dict = {}
    for r in db.execute(
        "SELECT source_id, target_id, adapter_meta FROM edges "
        "WHERE graph_id=? AND relationship='INVOKES' ORDER BY rowid",
        (graph_id,),
    ):
        md = json.loads(r["adapter_meta"]) if r["adapter_meta"] else {}
        calls.setdefault(r["source_id"], []).append(
            (r["target_id"], md.get("line"), md.get("ctx"), md.get("resolution_confidence"), md.get("resolution_reasoning"))
        )
        callers[r["target_id"]] = callers.get(r["target_id"], 0) + 1
    module_of = {
        r["function_id"]: r["name"]
        for r in db.execute(
            "SELECT m.function_id, n.name FROM module_to_functions m "
            "JOIN module_nodes n ON n.id = m.module_id AND n.graph_id = m.graph_id "
            "WHERE m.graph_id=?",
            (graph_id,),
        )
    }
    return {"calls": calls, "callers": callers, "module_of": module_of}


def nodes_brief(graph_id: str, ids: list) -> dict:
    """id -> the few fields a trace step shows, for just these nodes."""
    out: dict = {}
    db = _conn()
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        marks = ",".join("?" * len(chunk))
        for r in db.execute(
            f"SELECT id, name, file_path, type, kind, lineno, summary, adapter_metadata "
            f"FROM nodes WHERE graph_id=? AND id IN ({marks})",
            (graph_id, *chunk),
        ):
            md = json.loads(r["adapter_metadata"]) if r["adapter_metadata"] else {}
            out[r["id"]] = {
                "id": r["id"], "name": r["name"], "file_path": r["file_path"],
                "type": r["type"], "kind": r["kind"], "lineno": r["lineno"],
                "summary": r["summary"] or "",
                "semantic_kind": md.get("semantic_kind"),
                "unresolved_calls": md.get("unresolved_calls", []),
            }
    return out


def node_source(graph_id: str, node_id: str) -> Optional[dict]:
    """One node's source text and position, read without loading the whole graph."""
    r = _conn().execute(
        "SELECT code_snippet, lineno, source_span, summary, signature, semantics, kind "
        "FROM nodes WHERE graph_id=? AND id=?", (graph_id, node_id)).fetchone()
    if r is None:
        return None
    span = json.loads(r["source_span"]) if r["source_span"] else {}
    return {
        "code": r["code_snippet"] or "",
        "start_line": span.get("start_line") or r["lineno"],
        "end_line": span.get("end_line"),
        "summary": r["summary"] or "",
        "signature": json.loads(r["signature"]) if r["signature"] else None,
        "semantics": json.loads(r["semantics"]) if r["semantics"] else None,
        "kind": r["kind"],
    }


# ponytail: fixed cut-off. A call to a name N functions share points at any one of them
# with odds ~1/N; past this it is noise (61k "possible callers" on one vLLM PR, mostly
# `forward`). Upgrade path: rank by receiver type / imports instead of dropping.
MAX_NAME_CANDIDATES = 5


def possible_callers(graph_id: str, name: str, exclude: set, limit: int = 15) -> tuple:
    """Functions that made a call named `name` the graph could not pin to one
    target (it matched several functions), so they may well call the one being
    asked about. Returns (count, first `limit` as dicts, shared).

    Only names shared by at most MAX_NAME_CANDIDATES functions are counted. `shared`
    is the number of functions sharing the name when it is over that (else 0): the
    callers then cannot be told apart by name, which is a caveat, not a count."""
    needle = '"callee": ' + json.dumps(name)
    found = []
    shared = 0
    for r in _conn().execute(
        "SELECT id, name, file_path, adapter_metadata FROM nodes "
        "WHERE graph_id=? AND instr(adapter_metadata, ?) > 0",
        (graph_id, needle),
    ):
        if r["id"] in exclude:
            continue
        for u in json.loads(r["adapter_metadata"]).get("unresolved_calls", []):
            if u.get("callee") == name:
                if (u.get("candidates") or 0) > MAX_NAME_CANDIDATES:
                    shared = max(shared, u["candidates"])
                else:
                    found.append({"id": r["id"], "name": r["name"], "file_path": r["file_path"],
                                  "line": u.get("line"), "candidates": u.get("candidates")})
                break
    return len(found), found[:limit], shared


def search_callables(graph_id: str, query: str, limit: int = 15) -> list:
    """Functions/methods whose name contains `query`, shortest names first."""
    like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    rows = _conn().execute(
        "SELECT id, name, file_path, type FROM nodes "
        "WHERE graph_id=? AND kind IN ('function', 'callable') "
        "AND (name LIKE ? ESCAPE '\\' OR qualified_name LIKE ? ESCAPE '\\') "
        "ORDER BY length(name), name LIMIT ?",
        (graph_id, like, like, limit),
    )
    return [dict(r) for r in rows]


def set_owner(graph_id: str, owner: str) -> None:
    """Tag an already-saved graph with a session id, without the full
    delete-and-reinsert that save() does — used right after pipeline.ingest()
    returns, so a large graph isn't written to disk twice per request."""
    with _tx() as cur:
        cur.execute("UPDATE graphs SET owner=? WHERE graph_id=?", (owner, graph_id))


def repo_path(graph_id: str) -> Optional[str]:
    """The stored repo_path alone, without loading the graph."""
    r = _conn().execute("SELECT repo_path FROM graphs WHERE graph_id=?", (graph_id,)).fetchone()
    return r["repo_path"] if r else None


def set_repo_path(graph_id: str, repo_path: str) -> None:
    """Overwrite the stored repo_path — used after a git-URL ingest, where
    pipeline.ingest() is handed a throwaway temp-clone directory but the
    graph should remember the origin URL, not the deleted temp path."""
    with _tx() as cur:
        cur.execute("UPDATE graphs SET repo_path=? WHERE graph_id=?", (repo_path, graph_id))


def delete_older_than(cutoff_epoch: float) -> list[str]:
    """Delete every graph created before *cutoff_epoch*; return the deleted
    graph_ids. Used by the server-mode TTL janitor."""
    ids = [r[0] for r in _conn().execute(
        "SELECT graph_id FROM graphs WHERE created_at < ?", (cutoff_epoch,)
    )]
    for gid in ids:
        delete(gid)
    return ids


def delete(graph_id: str) -> bool:
    """Delete a graph and all its associated data. Returns True if it existed."""
    with _tx() as cur:
        cur.execute("DELETE FROM graphs WHERE graph_id=?", (graph_id,))
        existed = cur.rowcount > 0
        if existed:
            for tbl in ("nodes", "edges", "module_nodes", "module_edges",
                        "module_to_functions", "semantic_edges", "metadata"):
                cur.execute(f"DELETE FROM {tbl} WHERE graph_id=?", (graph_id,))
    return existed


def store_meta(graph_id: str, key: str, value: dict) -> None:
    with _tx() as cur:
        cur.execute(
            "INSERT OR REPLACE INTO metadata(graph_id, key, value) VALUES (?,?,?)",
            (graph_id, key, json.dumps(value)),
        )


def load_meta(graph_id: str, key: str) -> Optional[dict]:
    row = _conn().execute(
        "SELECT value FROM metadata WHERE graph_id=? AND key=?",
        (graph_id, key),
    ).fetchone()
    return json.loads(row["value"]) if row else None
