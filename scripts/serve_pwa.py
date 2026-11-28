#!/usr/bin/env python3
"""
MedAtlas OS — Offline-First Local PWA Server & SQLite FTS5 Search API
=====================================================================
Serves `app/` on 127.0.0.1 (default port 8080; explicitly rejects 45157 & 45158)
with strict PWA MIME types and exposes `GET /api/search?q=<query>&subject=<code?>&limit=<n>`
backed by `build/medatlas_raw.sqlite` (`questions_fts`).
"""

from __future__ import annotations

import argparse
import functools
import html
import http.server
import json
import os
import queue
import re
import signal
import sqlite3
import sys
import threading
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RESERVED_PORTS = frozenset({45157, 45158})

MIME_OVERRIDES = {
    ".webmanifest": "application/manifest+json",
    ".js": "application/javascript",
    ".mjs": "application/javascript",
    ".json": "application/json",
    ".gz": "application/gzip",
    ".svg": "image/svg+xml",
    ".css": "text/css",
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".mp3": "audio/mpeg",
    ".m3u8": "application/vnd.apple.mpegurl",
}

TAG_RE = re.compile(r"<(?:!doctype\b[^>]*|--[\s\S]*?--|/?[a-zA-Z][a-zA-Z0-9:-]*(?:\s+[^>]*)?/?)>", re.IGNORECASE)
SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
FTS_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")

NO_CACHE_EXACT_PATHS = frozenset({"/", "/index.html", "/sw.js", "/packs/catalog.json", "/catalog.json"})
NO_CACHE_PREFIXES = ("/js/", "/css/")


class _ReadOnlySQLitePool:
    """Thread-safe pool of persistent read-only SQLite connections keyed by resolved path + file stamp."""

    def __init__(self, max_per_db: int = 8) -> None:
        self._max_per_db = max_per_db
        self._lock = threading.Lock()
        self._pools: Dict[str, queue.LifoQueue[Tuple[sqlite3.Connection, Tuple[int, ...]]]] = {}

    @staticmethod
    def _file_stamp(db_path: Path) -> Optional[Tuple[int, ...]]:
        try:
            st = db_path.stat()
        except OSError:
            return None
        wal_path = Path(f"{db_path}-wal")
        try:
            wst = wal_path.stat()
            wal_stamp = (wst.st_mtime_ns, wst.st_size)
        except OSError:
            wal_stamp = (0, 0)
        return (st.st_ino, st.st_mtime_ns, st.st_size, wal_stamp[0], wal_stamp[1])

    def _open_ro(self, db_path: Path) -> sqlite3.Connection:
        uri = f"file:{urllib.parse.quote(str(db_path))}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0, check_same_thread=False)
        conn.execute("PRAGMA busy_timeout = 3000")
        return conn

    def acquire(self, db_path: Path) -> Optional[Tuple[sqlite3.Connection, Tuple[int, ...]]]:
        resolved = str(db_path.resolve())
        stamp = self._file_stamp(db_path)
        if stamp is None:
            return None
        with self._lock:
            pool = self._pools.get(resolved)
            if pool is None:
                pool = queue.LifoQueue(maxsize=self._max_per_db)
                self._pools[resolved] = pool

        while True:
            try:
                conn, cached_stamp = pool.get_nowait()
            except queue.Empty:
                break
            if cached_stamp == stamp:
                return conn, stamp
            try:
                conn.close()
            except sqlite3.Error:
                pass

        return self._open_ro(db_path), stamp

    def release(self, db_path: Path, conn: sqlite3.Connection, stamp: Tuple[int, ...], broken: bool = False) -> None:
        if broken:
            try:
                conn.close()
            except sqlite3.Error:
                pass
            return
        resolved = str(db_path.resolve())
        with self._lock:
            pool = self._pools.get(resolved)
        if pool is None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
            return
        try:
            pool.put_nowait((conn, stamp))
        except queue.Full:
            try:
                conn.close()
            except sqlite3.Error:
                pass

    def close_all(self) -> None:
        with self._lock:
            pools = list(self._pools.values())
            self._pools.clear()
        for pool in pools:
            while True:
                try:
                    conn, _ = pool.get_nowait()
                except queue.Empty:
                    break
                try:
                    conn.close()
                except sqlite3.Error:
                    pass


_DB_POOL = _ReadOnlySQLitePool(max_per_db=8)


def validate_port(port: int) -> int:
    if port in RESERVED_PORTS:
        raise ValueError(
            f"Refusing to bind reserved Antigravity port {port} (45157 and 45158 are forbidden)."
        )
    if port < 1 or port > 65535:
        raise ValueError(f"Port must be between 1 and 65535, got {port}.")
    return port


def make_fts_query(raw_query: str) -> str:
    tokens = FTS_TOKEN_RE.findall(raw_query or "")
    if not tokens:
        return ""
    return " ".join(f'"{tok}"*' for tok in tokens[:12])


def strip_html_tags(text: Optional[str]) -> str:
    if not text:
        return ""
    s = str(text)
    for _ in range(4):
        prev = s
        s = html.unescape(s)
        s = SCRIPT_STYLE_RE.sub(" ", s)
        s = TAG_RE.sub(" ", s)
        if s == prev:
            break
    s = html.unescape(s)
    s = ZERO_WIDTH_RE.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def trim_clean(text: Optional[str], max_len: int = 180) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    if max_len <= 1:
        return s[:max_len]
    cutoff = max_len - 1
    head = s[:cutoff]
    last_space = head.rfind(" ")
    if last_space >= max(1, int(cutoff * 0.45)):
        head = head[:last_space]
    head = head.rstrip(" ,;:-—–")
    if not head:
        head = s[:cutoff].rstrip()
    return f"{head}…"


def query_fts5_db(
    db_path: Path,
    raw_query: str,
    subject_code: Optional[str] = None,
    limit: int = 25,
) -> Dict[str, Any]:
    clean_q = (raw_query or "").strip()
    clean_subj = (subject_code or "").strip().upper() or None
    clamped_limit = max(1, min(100, int(limit)))

    if not db_path.exists() or not db_path.is_file():
        return {
            "query": clean_q,
            "subject": clean_subj,
            "db_ready": False,
            "count": 0,
            "results": [],
        }

    acquired = _DB_POOL.acquire(db_path)
    if acquired is None:
        return {
            "query": clean_q,
            "subject": clean_subj,
            "db_ready": False,
            "count": 0,
            "results": [],
        }

    conn, stamp = acquired
    broken = False
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
            ).fetchall()
        }
        if "questions_fts" not in tables or "questions" not in tables:
            return {
                "query": clean_q,
                "subject": clean_subj,
                "db_ready": False,
                "count": 0,
                "results": [],
            }

        if not clean_q:
            return {
                "query": clean_q,
                "subject": clean_subj,
                "db_ready": True,
                "count": 0,
                "results": [],
            }

        fts_expr = make_fts_query(clean_q)
        if not fts_expr:
            return {
                "query": clean_q,
                "subject": clean_subj,
                "db_ready": True,
                "count": 0,
                "results": [],
            }

        params: List[Any] = [fts_expr]
        subj_clause = ""
        if clean_subj:
            subj_clause = " AND q.subject_code = ?"
            params.append(clean_subj)
        params.append(clamped_limit)

        sql = f"""
            SELECT
                q.q_uid,
                q.subject_code,
                q.topic_hint,
                q.institute,
                q.stem_text,
                snippet(questions_fts, 4, '', '', '...', 24) AS expl_snip
            FROM questions_fts
            JOIN questions q ON q.q_uid = questions_fts.q_uid
            WHERE questions_fts MATCH ?{subj_clause}
            ORDER BY bm25(questions_fts), q.priority_weight DESC
            LIMIT ?
        """
        rows = conn.execute(sql, params).fetchall()

        results: List[Dict[str, Any]] = []
        for q_uid, subj, topic_hint, institute, stem_text, expl_snip in rows:
            stem_clean = strip_html_tags(stem_text)
            snip_raw = strip_html_tags(expl_snip) or trim_clean(stem_clean, 180)
            results.append(
                {
                    "q_uid": q_uid,
                    "subject_code": subj,
                    "topic_hint": strip_html_tags(topic_hint or ""),
                    "institute": institute or "",
                    "stem": stem_clean,
                    "snippet": trim_clean(snip_raw, 220),
                }
            )

        return {
            "query": clean_q,
            "subject": clean_subj,
            "db_ready": True,
            "count": len(results),
            "results": results,
        }
    except sqlite3.Error as exc:
        broken = True
        return {
            "query": clean_q,
            "subject": clean_subj,
            "db_ready": False,
            "error": str(exc),
            "count": 0,
            "results": [],
        }
    finally:
        _DB_POOL.release(db_path, conn, stamp, broken=broken)


def query_crosslinks_db(
    db_path: Path,
    q_uid: str = "",
    concept_id: str = "",
) -> Dict[str, Any]:
    out: Dict[str, Any] = {"ok": True, "concepts": [], "related_mcqs": []}
    if not db_path.exists() or not db_path.is_file():
        return out

    acquired = _DB_POOL.acquire(db_path)
    if acquired is None:
        return out

    conn, stamp = acquired
    broken = False
    try:
        if q_uid:
            crows = conn.execute(
                """
                SELECT cn.concept_id, cn.label, cn.total_mcqs, cn.subjects_json
                FROM concept_mcq_links cml
                JOIN concept_nodes cn ON cn.concept_id = cml.concept_id
                WHERE cml.q_uid = ?
                """,
                (q_uid,),
            ).fetchall()
            out["concepts"] = [
                {
                    "concept_id": r[0],
                    "label": strip_html_tags(r[1]),
                    "total_mcqs": r[2],
                    "subjects": json.loads(r[3]),
                }
                for r in crows
            ]
            if crows and not concept_id:
                concept_id = crows[0][0]
        if concept_id:
            mrows = conn.execute(
                """
                SELECT q.q_uid, q.subject_code, q.topic_hint, q.institute, q.stem_text
                FROM concept_mcq_links cml
                JOIN questions q ON q.q_uid = cml.q_uid
                WHERE cml.concept_id = ? AND q.q_uid != ?
                ORDER BY q.priority_weight DESC
                LIMIT 20
                """,
                (concept_id, q_uid),
            ).fetchall()
            out["related_mcqs"] = [
                {
                    "q_uid": r[0],
                    "subject_code": r[1],
                    "topic_hint": strip_html_tags(r[2] or ""),
                    "institute": r[3] or "",
                    "stem": trim_clean(strip_html_tags(r[4]), 180),
                }
                for r in mrows
            ]
    except sqlite3.Error as exc:
        broken = True
        out["ok"] = False
        out["error"] = str(exc)
    finally:
        _DB_POOL.release(db_path, conn, stamp, broken=broken)

    return out


class MedAtlasRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, directory: str, db_path: Path, **kwargs: Any) -> None:
        self.db_path = db_path
        super().__init__(*args, directory=directory, **kwargs)

    def guess_type(self, path: str) -> str:
        lower = path.lower()
        for ext, mime in MIME_OVERRIDES.items():
            if lower.endswith(ext):
                return mime
        return super().guess_type(path)

    def end_headers(self) -> None:
        req_path = urllib.parse.urlsplit(self.path).path.lower()
        if not req_path.startswith("/api/"):
            if (
                req_path in NO_CACHE_EXACT_PATHS
                or req_path.startswith(NO_CACHE_PREFIXES)
                or req_path.endswith("/sw.js")
                or req_path.endswith("/catalog.json")
            ):
                self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/api/search":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            q = qs.get("q", [""])[0]
            subj = qs.get("subject", [""])[0]
            raw_limit = qs.get("limit", ["25"])[0]
            try:
                limit = int(raw_limit)
            except ValueError:
                limit = 25
            payload = query_fts5_db(self.db_path, q, subj, limit)
            self._send_json(200, payload)
            return

        if parsed.path == "/api/crosslinks":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            q_uid = qs.get("q_uid", [""])[0].strip()
            concept_id = qs.get("concept", [""])[0].strip()
            out = query_crosslinks_db(self.db_path, q_uid=q_uid, concept_id=concept_id)
            self._send_json(200, out)
            return

        if parsed.path == "/api/health":
            db_ready = self.db_path.exists() and self.db_path.is_file()
            self._send_json(200, {"ok": True, "db_ready": db_ready})
            return

        # Serve .gz as raw application/gzip without Content-Encoding header
        if parsed.path.lower().endswith(".gz"):
            fs_path = Path(self.translate_path(self.path))
            if fs_path.is_file():
                data = fs_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/gzip")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404, "File not found")
            return

        super().do_GET()

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise stderr logging
        sys.stderr.write(f"[MedAtlas PWA] {self.address_string()} - {format % args}\n")


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="Serve MedAtlas OS PWA on 127.0.0.1 with FTS5 /api/search")
    ap.add_argument("--port", type=int, default=8080, help="Port to bind on 127.0.0.1 (default: 8080; 45157/45158 rejected)")
    ap.add_argument("--app-dir", default=str(project_root / "app"), help="Path to PWA app/ directory")
    ap.add_argument("--db", default=str(project_root / "build" / "medatlas_raw.sqlite"), help="Path to SQLite FTS5 DB")
    args = ap.parse_args()

    try:
        port = validate_port(args.port)
    except ValueError as exc:
        sys.stderr.write(f"[ERROR] {exc}\n")
        return 2

    app_dir = Path(args.app_dir).resolve()
    if not app_dir.is_dir():
        sys.stderr.write(f"[ERROR] App directory not found: {app_dir}\n")
        return 2

    db_path = Path(args.db).resolve()
    if db_path.is_file():
        # Warm up 1 read-only connection so initial /api/search avoids cold open latency
        warm = _DB_POOL.acquire(db_path)
        if warm is not None:
            conn, stamp = warm
            try:
                conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
                _DB_POOL.release(db_path, conn, stamp, broken=False)
            except sqlite3.Error:
                _DB_POOL.release(db_path, conn, stamp, broken=True)

    handler_cls = functools.partial(MedAtlasRequestHandler, directory=str(app_dir), db_path=db_path)

    http.server.ThreadingHTTPServer.allow_reuse_address = True
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler_cls)

    def _shutdown_handler(_signum: int, _frame: Any) -> None:
        sys.stderr.write("\n[MedAtlas PWA] Shutting down...\n")
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, _shutdown_handler)
    signal.signal(signal.SIGTERM, _shutdown_handler)

    sys.stderr.write(f"[MedAtlas PWA] Serving {app_dir} on http://127.0.0.1:{port} (DB={db_path})\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        _DB_POOL.close_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
