#!/usr/bin/env python3
"""
MedAtlas Zero-Token Streaming ETL & Worker Batch Generator (turrit_etl.py)
==========================================================================
Streams all 177 files (2.88 GiB) in /storage/emulated/0/Download/Turrit:
  - Archetype A (19 files): Hierarchical FOLDER_TREE + anchored `const TESTS_LIST = [`
  - Archetype B (157 files): Multi-test `<iframe srcdoc="...">` -> `questions = [{...}]`
  - Archetype C (1 file): Anki `.apkg` ZIP + SQLite (`notes` table)

Performs:
  1. Zero-width Unicode anti-scraping watermark stripping (\u200b..\u200f, \ufeff, etc.)
  2. Institute classification & Marrow-first canonical priority weighting (Marrow = 100)
  3. Cross-file exact/normalized stem SHA-256 deduplication (skips marrow_qb(1-3) dupes)
  4. Semantic HTML table detection + flattened-table corruption flagging for Flash 3.8
  5. Negative-stem / Superlative / Figure-based PYQ trap auto-tagging
  6. Deduplicated Media Asset Manifest (SHA-256 keyed images, HLS .m3u8 videos, bilingual MP3s)
  7. SQLite + FTS5 index + token-budgeted .jsonl micro-batches for small worker models
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ── Regexes & Sanitization Constants ──────────────────────────────────────────
ZW_WATERMARK_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
WHITESPACE_RE = re.compile(r"\s+")
HTML_TAG_RE = re.compile(r"<[^>]+>")
REAL_HTML_TAG_RE = re.compile(
    r"</?(?:p|br|div|span|img|a|b|i|u|s|strong|em|sub|sup|ul|ol|li|table|thead|tbody|tfoot|"
    r"tr|th|td|h[1-6]|font|small|big|mark|hr|center|blockquote|pre|code|figure|figcaption|"
    r"svg|path|caption|col|colgroup|dl|dt|dd|section|article|header|footer)\b[^>]*>",
    re.I,
)
UNCLOSED_IMG_RE = re.compile(r"<img\b[^>\n]*$", re.I)
STRAY_STYLE_ATTR_RE = re.compile(r"""(?:^|\s)style\s*=\s*"[^"]*"\s*>""", re.I)
SCRIPT_STYLE_RE = re.compile(r"<(script|style|iframe)\b[^>]*>[\s\S]*?</\1\s*>", re.I)
INLINE_EVENT_RE = re.compile(
    r"""\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""",
    re.I,
)
JS_URI_RE = re.compile(
    r"""\b(href|src)\s*=\s*(["'])\s*javascript:[^"']*\2""",
    re.I,
)
NON_STRUCT_ENTITY_RE = re.compile(
    r"&(?!(?:lt|gt|amp|quot|apos|#0*38|#x0*26|#0*60|#x0*3c|#0*62|#x0*3e)\b)[#a-zA-Z0-9]+;?",
    re.I,
)
DOUBLE_ENTITY_MAP = (
    (re.compile(r"&amp;lt;", re.I), "&lt;"),
    (re.compile(r"&amp;gt;", re.I), "&gt;"),
    (re.compile(r"&amp;quot;", re.I), "&quot;"),
    (re.compile(r"&amp;(?:#x0*27|#0*39|apos);", re.I), "'"),
    (re.compile(r"&amp;nbsp;", re.I), "&nbsp;"),
    (re.compile(r"&amp;amp;", re.I), "&amp;"),
)

# Telegram / piracy bot spam patterns (carefully preserves clinical @180, @90, @120, etc.)
SPAM_ANCHOR_RE = re.compile(
    r"<a\b[^>]*?(?:t\.me|telegram\.me|telegram\.dog)/[^>]*>[\s\S]*?</a>",
    re.I,
)
SPAM_PROMO_RE = re.compile(
    r"\b(?:join|follow|subscribe|downloaded?\s+from)\s*(?:@|t\.me)\S*",
    re.I,
)
SPAM_URL_RE = re.compile(
    r"(?:https?://)?(?:t\.me|telegram\.me|telegram\.dog)/[^\s\"'<>]+",
    re.I,
)
SPAM_BOT_HANDLE_RE = re.compile(
    r"@(?:dams_new_robot|neet_pg_bot|[a-z][a-z0-9_]*bot)\b",
    re.I,
)
EMPTY_WRAPPER_RE = re.compile(
    r"<(p|div|span)\b[^>]*>(?:\s|&nbsp;|<br\s*/?>)*</\1>",
    re.I,
)
TRAILING_EMPTY_HTML_RE = re.compile(
    r"(?:<(?:p|div|span)\b[^>]*>(?:\s|&nbsp;|<br\s*/?>)*</(?:p|div|span)>|<br\s*/?>|\s)+$",
    re.I,
)

IMG_SRC_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
ANKI_SOUND_RE = re.compile(r"\[sound:([^\]]+)\]", re.I)
VALID_MEDIA_EXT_RE = re.compile(
    r"\.(?:jpg|jpeg|png|gif|webp|svg|bmp|mp3|m4a|ogg|wav|aac|mp4|m3u8)(?:[?#].*)?$",
    re.I,
)

# Anchored regexes guarding against JS comment traps and outer div wrappers
ARCH_A_TESTS_RE = re.compile(r"^[ \t]*const\s+TESTS_LIST\s*=\s*\[", re.M)
ARCH_A_TREE_RE = re.compile(r"^[ \t]*const\s+FOLDER_TREE\s*=\s*\{", re.M)
ARCH_B_NAV_BTN_RE = re.compile(
    r"""onclick=["']showTest\(['"]([^'"]+)['"]\)["'][^>]*>(.*?)</button>""", re.S
)
ARCH_B_IFRAME_RE = re.compile(
    r"""<div\b[^>]*\bid=(["'])([^"']+)\1[^>]*>(?:(?!<div\b)[\s\S])*?<iframe\b[^>]*\bsrcdoc=(["'])(.*?)\3""",
    re.S | re.I,
)
ARCH_B_QUESTIONS_RE = re.compile(r"\bquestions\s*=\s*\[\s*\{")

NEGATIVE_STEM_RE = re.compile(
    r"\b(not|except|false|incorrect|wrong|least\s+likely|never|contraindicated|exclude)\b",
    re.I,
)
SUPERLATIVE_STEM_RE = re.compile(
    r"\b(most\s+common|most\s+likely|first-line|drug\s+of\s+choice|gold\s+standard|investigation\s+of\s+choice|best\s+next|hallmark|pathognomonic)\b",
    re.I,
)
FLATTENED_TABLE_RE = re.compile(
    r"(?:"
    r"(?i:Feature|Parameter|Characteristic|Property|Criteria|Comparison|Finding|Condition|Syndrome|Disease|Drug|Mechanism|Difference\s+between|Type\s+[1IAB]|Stage\s+[1I]|Vs\.?|Versus)\b"
    r"[^\n]{0,80}(?:\s{2,}|\t|\s+[A-Z][a-z]+\s+[A-Z][a-z]+)"
    r"|(?:\|[^|\n]{2,40}\|[^|\n]{2,40}\|)"
    r"|(?:[^\n]{2,40}\t[^\n]{2,40}\t[^\n]{2,40})"
    r")",
)

SKIP_KNOWN_EXACT_DUPES = {
    "marrow_qb(1).html",
    "marrow_qb(2).html",
    "marrow_qb(3).html",
}

ALLOWED_SUFFIXES = {".html", ".htm", ".apkg"}


def strip_spam_and_watermarks(text: Optional[str], preserve_html: bool = True) -> str:
    """Strips zero-width Unicode and Telegram/bot/channel spam while preserving clinical @180 etc."""
    if not text:
        return ""
    txt = ZW_WATERMARK_RE.sub("", str(text)).replace("\xa0", " ")
    txt = SPAM_ANCHOR_RE.sub("", txt)
    txt = SPAM_PROMO_RE.sub("", txt)
    txt = SPAM_URL_RE.sub("", txt)
    txt = SPAM_BOT_HANDLE_RE.sub("", txt)
    if preserve_html:
        for _ in range(3):
            new_txt = EMPTY_WRAPPER_RE.sub("", txt)
            if new_txt == txt:
                break
            txt = new_txt
        txt = TRAILING_EMPTY_HTML_RE.sub("", txt)
    return txt.strip()


def strip_watermarks(text: Optional[str]) -> str:
    return normalize_plain_utf8(text)


def normalize_plain_utf8(text: Optional[str]) -> str:
    """Normalizes plaintext fields into clean unescaped plain UTF-8 without HTML tags/spam."""
    if not text:
        return ""
    txt = str(text)
    for _ in range(4):
        dec = html.unescape(txt)
        if dec == txt:
            break
        txt = dec
    txt = strip_spam_and_watermarks(txt, preserve_html=False)
    txt = SCRIPT_STYLE_RE.sub(" ", txt)
    txt = REAL_HTML_TAG_RE.sub(" ", txt)
    txt = UNCLOSED_IMG_RE.sub(" ", txt)
    txt = STRAY_STYLE_ATTR_RE.sub(" ", txt)
    txt = txt.replace("\xa0", " ")
    return WHITESPACE_RE.sub(" ", txt).strip()


def sanitize_html(raw_html: Optional[str]) -> str:
    """Strips dangerous tags/handlers/spam and collapses double-escaped entities while preserving semantic HTML."""
    if not raw_html:
        return ""
    txt = str(raw_html)
    txt = SCRIPT_STYLE_RE.sub("", txt)
    for _ in range(2):
        for rx, repl in DOUBLE_ENTITY_MAP:
            txt = rx.sub(repl, txt)
    txt = NON_STRUCT_ENTITY_RE.sub(lambda m: html.unescape(m.group(0)), txt)
    txt = SCRIPT_STYLE_RE.sub("", txt)
    txt = INLINE_EVENT_RE.sub("", txt)
    txt = JS_URI_RE.sub(r'\1=\2#\2', txt)
    txt = strip_spam_and_watermarks(txt, preserve_html=True)
    return txt.strip()


def clean_explanation_len(expl_html: Optional[str]) -> int:
    return len(normalize_plain_utf8(expl_html))


def plain_stem_fingerprint(text: str) -> str:
    no_tags = normalize_plain_utf8(text).lower()
    alnum = re.sub(r"[^a-z0-9]+", " ", no_tags).strip()
    return hashlib.sha256(alnum.encode("utf-8")).hexdigest()


def classify_institute(filename: str, registry: Optional[Dict[str, Any]] = None) -> Tuple[str, int]:
    fn = filename.lower()
    weights = (registry or {}).get("institute_weights", {})

    def _w(key: str, default: int) -> int:
        return int(weights.get(key, default))

    if fn.startswith("marrow_pyq"):
        return ("marrow_pyq", _w("marrow_pyq", _w("marrow", 100)))
    if fn.startswith("marrow_"):
        return ("marrow", _w("marrow", 100))
    if "previous papers" in fn or fn.endswith("_pyq.html") or fn.endswith("_pqy.html"):
        return ("pyq_official", _w("pyq_official", 95))
    if fn.startswith("uworld"):
        return ("uworld", _w("uworld", 92))
    if fn.startswith("prep_rr_"):
        return ("prepladder_rr", _w("prepladder_rr", 88))
    if fn.startswith("prep_") or fn.startswith("prepx_"):
        return ("prepladder", _w("prepladder", 90))
    if fn.startswith("osmosis"):
        return ("osmosis", _w("osmosis", 90))
    if filename.startswith("CEREB "):
        return ("cerebellum_ed", _w("cerebellum_ed", 86))
    if filename.startswith("CEREB_") or fn.startswith("cereb_"):
        return ("cerebellum_qb", _w("cerebellum_qb", 85))
    if fn.startswith("dams") or fn.startswith("dqb "):
        return ("dams", _w("dams", 85))
    if "_e_qb" in fn or "_eqb" in fn or "_e_qbank" in fn or "_e_q_bank" in fn:
        return ("egurukul", _w("egurukul", 80))
    if fn.startswith("doctut"):
        return ("doctutorials", _w("doctutorials", 78))
    return ("other", _w("other", 70))


def _match_subject_in_text(
    text: str, registry: Dict[str, Any], key_field: str = "keywords"
) -> Optional[str]:
    norm = re.sub(r"[_\-/\\]+", " ", text.lower())
    for subj in registry.get("subjects", []):
        for kw in subj.get(key_field, []):
            if re.search(r"\b" + re.escape(kw.lower()) + r"\b", norm):
                return subj["code"]
    return None


def infer_subject(
    filename: str, folder_path: str, title: str, registry: Dict[str, Any]
) -> str:
    # Pass 1: primary subject keywords (avoids subspecialty collisions like 'hematology' -> PATH)
    for part in (filename, folder_path, title):
        if part:
            matched = _match_subject_in_text(part, registry, "keywords")
            if matched:
                return matched
    # Pass 2: secondary subspecialty keywords
    for part in (filename, folder_path, title):
        if part:
            matched = _match_subject_in_text(part, registry, "secondary_keywords")
            if matched:
                return matched
    hay = re.sub(r"[_\-/\\]+", " ", f"{filename} {folder_path} {title}".lower())
    if re.search(r"\b(uworld|osmosis|usmle)\b", hay) or "step 1" in hay or "step 2" in hay:
        return "USMLE_VAULT"
    if re.search(r"\b(pyq|inicet|ini cet|fmge|previous papers|neet pg pyq)\b", hay):
        return "PYQ_VAULT"
    return "GT_MOCK"


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS source_files (
            file_id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT UNIQUE NOT NULL,
            archetype TEXT NOT NULL,
            institute TEXT NOT NULL,
            priority_weight INTEGER NOT NULL,
            byte_size INTEGER NOT NULL,
            tests_extracted INTEGER DEFAULT 0,
            questions_extracted INTEGER DEFAULT 0,
            processed_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tests (
            test_uid TEXT PRIMARY KEY,
            file_id INTEGER NOT NULL,
            institute TEXT NOT NULL,
            subject_code TEXT NOT NULL,
            folder_path TEXT,
            title TEXT NOT NULL,
            num_questions INTEGER NOT NULL,
            FOREIGN KEY(file_id) REFERENCES source_files(file_id)
        );

        CREATE TABLE IF NOT EXISTS questions (
            q_uid TEXT PRIMARY KEY,
            stem_hash TEXT NOT NULL,
            canonical_q_uid TEXT,
            is_canonical INTEGER NOT NULL DEFAULT 1,
            test_uid TEXT NOT NULL,
            institute TEXT NOT NULL,
            priority_weight INTEGER NOT NULL,
            subject_code TEXT NOT NULL,
            topic_hint TEXT,
            orig_qid TEXT,
            stem_text TEXT NOT NULL,
            options_json TEXT NOT NULL,
            correct_label TEXT,
            explanation_html TEXT,
            has_html_table INTEGER NOT NULL DEFAULT 0,
            needs_table_repair INTEGER NOT NULL DEFAULT 0,
            is_negative_stem INTEGER NOT NULL DEFAULT 0,
            is_superlative INTEGER NOT NULL DEFAULT 0,
            is_figure_based INTEGER NOT NULL DEFAULT 0,
            has_video INTEGER NOT NULL DEFAULT 0,
            has_audio INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(test_uid) REFERENCES tests(test_uid)
        );

        CREATE INDEX IF NOT EXISTS idx_q_stem_hash ON questions(stem_hash);
        CREATE INDEX IF NOT EXISTS idx_q_subj_canon ON questions(subject_code, is_canonical);
        CREATE INDEX IF NOT EXISTS idx_q_canon_ref ON questions(canonical_q_uid);

        CREATE VIRTUAL TABLE IF NOT EXISTS questions_fts USING fts5(
            q_uid UNINDEXED,
            subject_code,
            topic_hint,
            stem_text,
            explanation_plain
        );

        CREATE TABLE IF NOT EXISTS media_assets (
            media_hash TEXT PRIMARY KEY,
            url TEXT UNIQUE NOT NULL,
            media_type TEXT NOT NULL, -- image | video_hls | audio_eng | audio_hin
            subject_code TEXT NOT NULL,
            ref_count INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS question_media (
            q_uid TEXT NOT NULL,
            media_hash TEXT NOT NULL,
            role TEXT NOT NULL, -- stem_img | expl_img | video | audio_eng | audio_hin
            PRIMARY KEY (q_uid, media_hash, role)
        );

        CREATE TABLE IF NOT EXISTS worker_jobs (
            job_id TEXT PRIMARY KEY,
            tier TEXT NOT NULL, -- flash-3.8 | gpt-oss-120b | gemini-neon-hydrogen
            subject_code TEXT NOT NULL,
            unit_slug TEXT NOT NULL,
            batch_path TEXT NOT NULL,
            question_count INTEGER NOT NULL,
            est_tokens INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING',
            output_path TEXT,
            attempts INTEGER NOT NULL DEFAULT 0,
            last_error TEXT,
            updated_at REAL NOT NULL
        );
        """
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(worker_jobs)").fetchall()}
    if "attempts" not in cols:
        conn.execute("ALTER TABLE worker_jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0")
    if "last_error" not in cols:
        conn.execute("ALTER TABLE worker_jobs ADD COLUMN last_error TEXT")
    conn.commit()
    return conn


def extract_archetype_a(filepath: Path) -> Iterable[Tuple[List[str], str, str, List[Dict[str, Any]]]]:
    """Yields (folder_path, test_id, test_title, questions_list) from Archetype A HTML."""
    txt = filepath.read_text(encoding="utf-8", errors="replace")
    m = ARCH_A_TESTS_RE.search(txt)
    if not m:
        return
    start = txt.find("[", m.start())
    if start < 0:
        return
    dec = json.JSONDecoder()
    try:
        tests_list, _ = dec.raw_decode(txt, start)
    except json.JSONDecodeError as exc:
        print(f"  [WARN] {filepath.name}: Archetype A JSON decode error at {start}: {exc}", file=sys.stderr)
        return
    finally:
        del txt

    if not isinstance(tests_list, list):
        return
    for idx, t in enumerate(tests_list):
        if not isinstance(t, dict):
            continue
        tid = strip_watermarks(str(t.get("id") or f"test_{idx+1}"))
        title = strip_watermarks(str(t.get("title") or tid))
        path_list = [strip_watermarks(str(p)) for p in (t.get("path") or [])]
        qs = t.get("questions") or []
        if isinstance(qs, list) and qs:
            yield (path_list, tid, title, qs)


def extract_archetype_b(filepath: Path) -> Iterable[Tuple[List[str], str, str, List[Dict[str, Any]]]]:
    """Yields (folder_path, test_id, test_title, questions_list) from Archetype B srcdoc HTML in O(N) time."""
    txt = filepath.read_text(encoding="utf-8", errors="replace")
    nav_titles: Dict[str, str] = {}
    nav_end = txt.find("<iframe")
    nav_slice = txt[: nav_end if nav_end > 0 else min(len(txt), 250000)]
    for btn_id, btn_label in ARCH_B_NAV_BTN_RE.findall(nav_slice):
        nav_titles[btn_id.strip()] = strip_watermarks(HTML_TAG_RE.sub("", html.unescape(btn_label)))

    dec = json.JSONDecoder()
    id_re = re.compile(r'\bid=(["\'])([^"\']+)\1', re.I)
    pos = 0
    idx_counter = 0
    n = len(txt)
    while pos < n:
        s_idx = txt.find("srcdoc=", pos)
        if s_idx < 0:
            break
        q_pos = s_idx + 7
        while q_pos < n and txt[q_pos].isspace():
            q_pos += 1
        if q_pos >= n or txt[q_pos] not in ('"', "'"):
            pos = s_idx + 7
            continue
        quote_ch = txt[q_pos]
        end_q = txt.find(quote_ch, q_pos + 1)
        if end_q < 0:
            break

        # Look slightly backward before <iframe for enclosing <div id="test...">
        ctx_back = txt[max(0, s_idx - 500) : s_idx]
        id_matches = id_re.findall(ctx_back)
        idx_counter += 1
        div_id = id_matches[-1][1].strip() if id_matches else f"test{idx_counter}"

        sub_html = html.unescape(txt[q_pos + 1 : end_q])
        pos = end_q + 1

        qm = ARCH_B_QUESTIONS_RE.search(sub_html)
        if not qm:
            continue
        arr_start = sub_html.find("[", qm.start())
        if arr_start < 0:
            continue
        try:
            qs, _ = dec.raw_decode(sub_html, arr_start)
        except json.JSONDecodeError:
            continue
        if not isinstance(qs, list) or not qs:
            continue
        title = nav_titles.get(div_id, div_id)
        yield ([filepath.stem], div_id, title, qs)


def _open_anki_sqlite(zf: zipfile.ZipFile, tmpdir: str) -> Optional[Path]:
    names = set(zf.namelist())
    for candidate in ("collection.anki21b", "collection.anki21", "collection.anki2"):
        if candidate not in names:
            continue
        zf.extract(candidate, tmpdir)
        extracted = Path(tmpdir) / candidate
        magic = extracted.read_bytes()[:16]
        if magic.startswith(b"SQLite format 3"):
            return extracted
        if candidate == "collection.anki21b" and magic[:4] == b"\x28\xb5\x2f\xfd":
            try:
                import zstandard as zstd  # type: ignore
                raw = zstd.ZstdDecompressor().decompress(extracted.read_bytes())
                out_p = Path(tmpdir) / "collection.anki21b.sqlite"
                out_p.write_bytes(raw)
                if raw[:15] == b"SQLite format 3":
                    return out_p
            except Exception:
                continue
    return None


def extract_apkg_notes(filepath: Path) -> Iterable[Tuple[List[str], str, str, List[Dict[str, Any]]]]:
    """Extracts all Anki notes from .apkg archives (MCQ Addon & generic note models)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(filepath, "r") as zf:
            anki_db = _open_anki_sqlite(zf, tmpdir)
            if not anki_db:
                return
            media_manifest: Dict[str, str] = {}
            if "media" in zf.namelist():
                try:
                    raw_media = json.loads(zf.read("media").decode("utf-8", errors="replace"))
                    if isinstance(raw_media, dict):
                        media_manifest = {str(k): str(v) for k, v in raw_media.items()}
                except Exception:
                    media_manifest = {}
            known_media_files = set(media_manifest.values())

            aconn = sqlite3.connect(str(anki_db))
            models: Dict[str, List[str]] = {}
            decks: Dict[str, str] = {}
            try:
                col_row = aconn.execute("SELECT models, decks FROM col LIMIT 1").fetchone()
                if col_row:
                    raw_models = json.loads(col_row[0] or "{}")
                    for mid, mobj in raw_models.items():
                        models[str(mid)] = [str(f.get("name", "")) for f in (mobj.get("flds") or [])]
                    raw_decks = json.loads(col_row[1] or "{}")
                    for did, dobj in raw_decks.items():
                        decks[str(did)] = str(dobj.get("name") or f"Deck_{did}")
            except Exception:
                pass

            note_deck: Dict[int, str] = {}
            try:
                for nid, did in aconn.execute("SELECT nid, MIN(did) FROM cards GROUP BY nid").fetchall():
                    note_deck[int(nid)] = str(did)
            except Exception:
                pass

            rows = aconn.execute("SELECT id, mid, tags, flds FROM notes").fetchall()
            aconn.close()

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for nid, mid, tags, flds in rows:
        parts = flds.split("\x1f")
        fnames = models.get(str(mid), [])
        fmap = {fnames[i]: parts[i] for i in range(min(len(fnames), len(parts)))} if fnames else {}

        if "Question" in fmap or "Option1" in fmap:
            front = fmap.get("Question") or (parts[0] if parts else "")
            expl = fmap.get("Explanation") or ""
            refs = fmap.get("References") or ""
            if refs:
                expl = f"{expl}<hr><small>{refs}</small>" if expl else refs

            raw_opts: List[str] = []
            for idx in range(1, 9):
                val = (fmap.get(f"Option{idx}") or "").strip()
                if val:
                    raw_opts.append(val)

            corr_idx: Optional[int] = None
            ci_str = (fmap.get("CorrectIndex") or "").strip()
            if ci_str.isdigit():
                ci_val = int(ci_str)
                if 0 <= ci_val < len(raw_opts):
                    corr_idx = ci_val
            corr_txt = strip_watermarks(fmap.get("CorrectOption") or "")
            if corr_idx is None and corr_txt:
                for oi, otxt in enumerate(raw_opts):
                    if strip_watermarks(otxt) == corr_txt:
                        corr_idx = oi
                        break

            options = [
                {
                    "label": chr(65 + oi),
                    "text": otxt,
                    "correct": (oi == corr_idx),
                }
                for oi, otxt in enumerate(raw_opts)
            ]
            if not options:
                options = [{"label": "A", "text": "Recall Flashcard Target", "correct": True}]
                corr_label = "A"
            else:
                corr_label = chr(65 + corr_idx) if corr_idx is not None else "A"

            q_imgs = [s.strip() for s in re.split(r"[,;\s]+", fmap.get("QuestionImages") or "") if s.strip()]
            e_imgs = [s.strip() for s in re.split(r"[,;\s]+", fmap.get("ExplanationImages") or "") if s.strip()]
            vid_val = (fmap.get("Video") or "").strip()
            aud_val = (fmap.get("Audio") or "").strip()
        else:
            front = parts[0] if parts else ""
            expl = parts[1] if len(parts) > 1 else ""
            options = [{"label": "A", "text": "Recall Flashcard Target", "correct": True}]
            corr_label = "A"
            q_imgs, e_imgs, vid_val, aud_val = [], [], "", ""

        # Collect [sound:...] tags and verify embedded filenames
        sounds = ANKI_SOUND_RE.findall(front) + ANKI_SOUND_RE.findall(expl)
        if aud_val:
            sounds.append(aud_val)
        front_clean = ANKI_SOUND_RE.sub("", front)
        expl_clean = ANKI_SOUND_RE.sub("", expl)

        # Prefix relative filenames present in APKG manifest or media refs cleanly
        def _norm_apkg_media(ref: str) -> str:
            r = strip_watermarks(ref)
            if not r:
                return ""
            if r.startswith(("http://", "https://", "data:", "apkg://")):
                return r
            if r in known_media_files or VALID_MEDIA_EXT_RE.search(r):
                return f"apkg://{filepath.name}/{r}"
            return ""

        norm_q_imgs = [u for u in (_norm_apkg_media(x) for x in q_imgs) if u]
        norm_e_imgs = [u for u in (_norm_apkg_media(x) for x in e_imgs) if u]
        norm_aud = _norm_apkg_media(sounds[0]) if sounds else ""
        norm_vid = _norm_apkg_media(vid_val) if vid_val else ""

        did = note_deck.get(int(nid), "1")
        grouped.setdefault(did, []).append(
            {
                "id": fmap.get("MCQ_ID") or f"ANKI_{nid}",
                "text": front_clean,
                "options": options,
                "correct_answer": corr_label,
                "explanation": expl_clean,
                "question_images": norm_q_imgs,
                "explanation_images": norm_e_imgs,
                "video": norm_vid,
                "audio": {"eng": norm_aud} if norm_aud else {},
                "extra_sounds": [u for u in (_norm_apkg_media(s) for s in sounds[1:]) if u],
                "tags": tags,
            }
        )

    for did, pseudo_qs in grouped.items():
        dname = decks.get(did, "Osmosis Anki")
        parts = [p.strip() for p in dname.split("::") if p.strip() and not p.strip().startswith("@")]
        if not parts:
            parts = ["Osmosis Anki"]
        title = parts[-1]
        folder_path = parts[:-1] or ["Osmosis Anki"]
        yield (folder_path, f"anki_deck_{did}", title, pseudo_qs)


def register_media(
    conn: sqlite3.Connection,
    q_uid: str,
    url: str,
    media_type: str,
    role: str,
    subject_code: str,
    source_name: str = "",
) -> None:
    clean_url = strip_watermarks(url)
    if not clean_url or clean_url.startswith("#") or clean_url.lower().startswith("javascript:"):
        return
    if not clean_url.startswith(("http://", "https://", "data:", "apkg://")):
        if VALID_MEDIA_EXT_RE.search(clean_url):
            clean_url = f"apkg://{source_name}/{clean_url}" if source_name.lower().endswith(".apkg") else clean_url
        else:
            return

    mhash = hashlib.sha256(clean_url.encode("utf-8")).hexdigest()
    existing_by_url = conn.execute(
        "SELECT media_hash FROM media_assets WHERE url = ?", (clean_url,)
    ).fetchone()
    if existing_by_url:
        mhash = existing_by_url[0]
        conn.execute(
            "UPDATE media_assets SET ref_count = ref_count + 1 WHERE media_hash = ?",
            (mhash,),
        )
    else:
        conn.execute(
            """
            INSERT INTO media_assets(media_hash, url, media_type, subject_code, ref_count)
            VALUES (?, ?, ?, ?, 1)
            ON CONFLICT(media_hash) DO UPDATE SET ref_count = ref_count + 1
            """,
            (mhash, clean_url, media_type, subject_code),
        )
    conn.execute(
        "INSERT OR IGNORE INTO question_media(q_uid, media_hash, role) VALUES (?, ?, ?)",
        (q_uid, mhash, role),
    )


def ingest_file(conn: sqlite3.Connection, filepath: Path, registry: Dict[str, Any]) -> Tuple[int, int]:
    bn = filepath.name
    if bn in SKIP_KNOWN_EXACT_DUPES:
        print(f"  [SKIP-DUPE] {bn} (verified identical 829-test Marrow payload)")
        return (0, 0)

    existing = conn.execute("SELECT 1 FROM source_files WHERE filename = ?", (bn,)).fetchone()
    if existing:
        print(f"  [ALREADY-INGESTED] {bn}")
        return (0, 0)

    institute, weight = classify_institute(bn, registry)
    byte_size = filepath.stat().st_size

    if filepath.suffix.lower() == ".apkg":
        archetype = "C_ANKI_APKG"
        iterator = extract_apkg_notes(filepath)
    else:
        with filepath.open("rb") as fh:
            head_sample = fh.read(96000).decode("utf-8", errors="replace")
        if "srcdoc=" in head_sample:
            archetype = "B_SRCDOC"
            iterator = extract_archetype_b(filepath)
        else:
            archetype = "A_TESTS_LIST"
            iterator = extract_archetype_a(filepath)

    cur = conn.execute(
        """
        INSERT INTO source_files(filename, archetype, institute, priority_weight, byte_size, processed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (bn, archetype, institute, weight, byte_size, time.time()),
    )
    file_id = cur.lastrowid

    t_count = 0
    q_count = 0

    for folder_path, tid, t_title, qs in iterator:
        t_count += 1
        path_str = " / ".join(folder_path)
        subj_code = infer_subject(bn, path_str, t_title, registry)
        test_uid = hashlib.sha256(f"{bn}::{tid}::{t_count}".encode("utf-8")).hexdigest()[:20]

        conn.execute(
            """
            INSERT OR REPLACE INTO tests(test_uid, file_id, institute, subject_code, folder_path, title, num_questions)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (test_uid, file_id, institute, subj_code, path_str, t_title, len(qs)),
        )

        for q_idx, q in enumerate(qs):
            if not isinstance(q, dict):
                continue
            stem_raw = q.get("raw_text") or q.get("text") or q.get("question") or ""
            stem_str = str(stem_raw)
            stem_plain = normalize_plain_utf8(stem_str)
            if not stem_plain:
                continue

            stem_hash = plain_stem_fingerprint(stem_str)
            q_uid = f"{subj_code}_{test_uid}_{q_idx+1:04d}"

            raw_opts = q.get("options") or []
            norm_opts = []
            correct_label = None
            for opt_i, opt in enumerate(raw_opts):
                if isinstance(opt, dict):
                    lbl = normalize_plain_utf8(str(opt.get("label") or chr(65 + opt_i))).upper()
                    otxt = normalize_plain_utf8(str(opt.get("text") or ""))
                    is_corr = bool(opt.get("correct"))
                else:
                    lbl = chr(65 + opt_i)
                    otxt = normalize_plain_utf8(str(opt))
                    is_corr = False
                if is_corr:
                    correct_label = lbl
                norm_opts.append({"label": lbl, "text": otxt, "correct": is_corr})

            if not correct_label and q.get("correct_answer"):
                ca = normalize_plain_utf8(str(q["correct_answer"]))
                if ca:
                    correct_label = ca[0].upper()

            expl_raw = str(q.get("explanation") or "")
            expl_html = sanitize_html(expl_raw)
            expl_lines = HTML_TAG_RE.sub("\n", expl_html)
            expl_plain = normalize_plain_utf8(expl_html)
            new_rich = len(expl_plain) >= 40

            # Canonical deduplication: prefer rich explanations (>=40 clean chars), then priority_weight
            prev = conn.execute(
                "SELECT q_uid, priority_weight, explanation_html FROM questions WHERE stem_hash = ? AND is_canonical = 1",
                (stem_hash,),
            ).fetchone()
            is_canon = 1
            canon_ref = None
            if prev:
                prev_uid, prev_w, prev_expl = prev
                prev_rich = clean_explanation_len(prev_expl) >= 40
                should_promote = (new_rich and not prev_rich) or (
                    new_rich == prev_rich and weight > prev_w
                )
                if should_promote:
                    conn.execute(
                        "UPDATE questions SET is_canonical = 0, canonical_q_uid = ? WHERE q_uid = ?",
                        (q_uid, prev_uid),
                    )
                    conn.execute(
                        "UPDATE questions SET canonical_q_uid = ? WHERE canonical_q_uid = ?",
                        (q_uid, prev_uid),
                    )
                else:
                    is_canon = 0
                    canon_ref = prev_uid

            t_title_clean = normalize_plain_utf8(t_title) or t_title

            expl_lower = expl_html.lower()
            has_tbl = 1 if "<table" in expl_lower else 0
            needs_repair = 1 if (
                (not has_tbl and bool(FLATTENED_TABLE_RE.search(expl_lines)))
                or (has_tbl and "<thead" not in expl_lower and "<th" not in expl_lower)
            ) else 0
            is_neg = 1 if NEGATIVE_STEM_RE.search(stem_plain) else 0
            is_sup = 1 if SUPERLATIVE_STEM_RE.search(stem_plain) else 0

            q_imgs = list(q.get("question_images") or []) + IMG_SRC_RE.findall(stem_str)
            e_imgs = list(q.get("explanation_images") or []) + IMG_SRC_RE.findall(expl_html)
            vid_url = strip_watermarks(str(q.get("video") or ""))
            aud = q.get("audio") if isinstance(q.get("audio"), dict) else {}
            aud_eng = strip_watermarks(str(aud.get("eng") or ""))
            aud_hin = strip_watermarks(str(aud.get("hindi") or ""))
            extra_sounds = list(q.get("extra_sounds") or []) + ANKI_SOUND_RE.findall(stem_str) + ANKI_SOUND_RE.findall(expl_raw)

            is_fig = 1 if (q_imgs or re.search(r"\b(image|figure|photograph|shown\s+below|x-ray|ct\s+scan|mri|histolog|smear)\b", stem_plain, re.I)) else 0

            conn.execute(
                """
                INSERT INTO questions(
                    q_uid, stem_hash, canonical_q_uid, is_canonical, test_uid, institute,
                    priority_weight, subject_code, topic_hint, orig_qid, stem_text,
                    options_json, correct_label, explanation_html, has_html_table,
                    needs_table_repair, is_negative_stem, is_superlative, is_figure_based,
                    has_video, has_audio
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    q_uid,
                    stem_hash,
                    canon_ref,
                    is_canon,
                    test_uid,
                    institute,
                    weight,
                    subj_code,
                    t_title_clean,
                    strip_watermarks(str(q.get("id") or "")),
                    stem_plain,
                    json.dumps(norm_opts, ensure_ascii=False),
                    correct_label,
                    expl_html,
                    has_tbl,
                    needs_repair,
                    is_neg,
                    is_sup,
                    is_fig,
                    1 if vid_url else 0,
                    1 if (aud_eng or aud_hin or extra_sounds) else 0,
                ),
            )

            if is_canon:
                conn.execute(
                    "INSERT INTO questions_fts(q_uid, subject_code, topic_hint, stem_text, explanation_plain) VALUES (?, ?, ?, ?, ?)",
                    (q_uid, subj_code, t_title_clean, stem_plain, expl_plain),
                )

            for u in q_imgs:
                register_media(conn, q_uid, str(u), "image", "stem_img", subj_code, bn)
            for u in e_imgs:
                register_media(conn, q_uid, str(u), "image", "expl_img", subj_code, bn)
            if vid_url:
                register_media(conn, q_uid, vid_url, "video_hls", "video", subj_code, bn)
            if aud_eng:
                register_media(conn, q_uid, aud_eng, "audio_eng", "audio_eng", subj_code, bn)
            if aud_hin:
                register_media(conn, q_uid, aud_hin, "audio_hin", "audio_hin", subj_code, bn)
            for snd in extra_sounds:
                register_media(conn, q_uid, str(snd), "audio_eng", "audio_eng", subj_code, bn)

            q_count += 1

    conn.execute(
        "UPDATE source_files SET tests_extracted = ?, questions_extracted = ? WHERE file_id = ?",
        (t_count, q_count, file_id),
    )
    conn.commit()
    return (t_count, q_count)


def _upsert_worker_job(
    conn: sqlite3.Connection,
    job_id: str,
    tier: str,
    subj: str,
    unit_slug: str,
    batch_file: Path,
    question_count: int,
    est_tokens: int,
    now_ts: float,
) -> None:
    """Idempotently register/refresh a worker job without overwriting DONE/ERROR/RUNNING states."""
    conn.execute(
        """
        INSERT INTO worker_jobs(
            job_id, tier, subject_code, unit_slug, batch_path,
            question_count, est_tokens, status, attempts, last_error, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING', 0, NULL, ?)
        ON CONFLICT(job_id) DO UPDATE SET
            batch_path = excluded.batch_path,
            question_count = excluded.question_count,
            est_tokens = excluded.est_tokens,
            updated_at = excluded.updated_at
        WHERE worker_jobs.status = 'PENDING'
        """,
        (job_id, tier, subj, unit_slug, str(batch_file), question_count, est_tokens, now_ts),
    )


def emit_worker_batches(
    conn: sqlite3.Connection,
    batches_dir: Path,
    batch_size: int = 15,
    max_packet_tokens: int = 16000,
) -> int:
    """Streams canonical questions per subject_code into small-model JSONL packets (<150 MB RAM)."""
    import gc

    batches_dir.mkdir(parents=True, exist_ok=True)
    max_chars = max(8000, max_packet_tokens * 4)
    jobs_created = 0
    subj_units: Dict[str, List[Dict[str, Any]]] = {}
    unit_counters: Dict[str, int] = {}
    now_ts = time.time()

    subjects = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT subject_code FROM questions WHERE is_canonical = 1 ORDER BY subject_code"
        ).fetchall()
    ]

    for subj in subjects:
        grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        cur = conn.execute(
            """
            SELECT q_uid, subject_code, topic_hint, orig_qid, stem_text, options_json,
                   correct_label, explanation_html, has_html_table, needs_table_repair,
                   is_negative_stem, is_superlative, is_figure_based, institute
            FROM questions
            WHERE is_canonical = 1 AND subject_code = ?
            ORDER BY topic_hint, priority_weight DESC
            """,
            (subj,),
        )
        for r in cur:
            unit_slug = re.sub(r"[^a-z0-9]+", "_", (r[2] or "general").lower()).strip("_")[:48] or "general"
            grouped.setdefault((subj, unit_slug), []).append(
                {
                    "q_uid": r[0],
                    "subject_code": r[1],
                    "topic_hint": r[2],
                    "orig_qid": r[3],
                    "stem": r[4],
                    "options": json.loads(r[5]),
                    "correct": r[6],
                    "explanation_html": r[7],
                    "flags": {
                        "has_table": bool(r[8]),
                        "needs_table_repair": bool(r[9]),
                        "negative_stem": bool(r[10]),
                        "superlative": bool(r[11]),
                        "figure_based": bool(r[12]),
                    },
                    "source_institute": r[13],
                }
            )

        for (_s, unit_slug), items in grouped.items():
            subj_dir = batches_dir / subj
            subj_dir.mkdir(parents=True, exist_ok=True)
            unit_counters[subj] = unit_counters.get(subj, 0) + 1
            unit_num = unit_counters[subj]
            unit_id = f"U{unit_num}"

            packets: List[List[str]] = []
            cur_lines: List[str] = []
            cur_chars = 0
            for it in items:
                line = json.dumps(it, ensure_ascii=False)
                if cur_lines and (len(cur_lines) >= batch_size or cur_chars + len(line) > max_chars):
                    packets.append(cur_lines)
                    cur_lines = []
                    cur_chars = 0
                cur_lines.append(line)
                cur_chars += len(line) + 1
            if cur_lines:
                packets.append(cur_lines)

            for batch_idx, lines in enumerate(packets, 1):
                batch_file = subj_dir / f"{unit_slug}_b{batch_idx:03d}.jsonl"
                payload_str = "\n".join(lines)
                batch_file.write_text(payload_str + "\n", encoding="utf-8")
                est_tokens = max(250, len(payload_str) // 4)

                for tier in ("gpt-oss-120b",):
                    job_id = f"{tier}::{subj}::{unit_slug}::b{batch_idx:03d}"
                    _upsert_worker_job(
                        conn, job_id, tier, subj, unit_slug, batch_file, len(lines), est_tokens, now_ts
                    )
                    jobs_created += 1

            subj_units.setdefault(subj, []).append(
                {
                    "unit_id": unit_id,
                    "unit_slug": unit_slug,
                    "topic_hint": items[0].get("topic_hint") or unit_slug,
                    "question_count": len(items),
                    "batch_count": len(packets),
                    "high_yield_samples": [
                        {
                            "q_uid": it["q_uid"],
                            "stem": it["stem"][:220],
                            "flags": it["flags"],
                        }
                        for it in items[:3]
                    ],
                }
            )
        conn.commit()
        del grouped
        gc.collect()

    # Register GPT-OSS 120B Subject Map synthesis jobs per subject (zero Google models)
    for subj, units_summary in subj_units.items():
        subj_dir = batches_dir / subj
        subj_dir.mkdir(parents=True, exist_ok=True)
        map_file = subj_dir / "_subject_map_input.jsonl"
        map_payload = "\n".join(json.dumps(u, ensure_ascii=False) for u in units_summary)
        map_file.write_text(map_payload + "\n", encoding="utf-8")
        total_q = sum(int(u["question_count"]) for u in units_summary)
        est_tok = max(400, len(map_payload) // 4)
        job_id = f"gpt-oss-120b::{subj}::subject_map::b001"
        _upsert_worker_job(
            conn,
            job_id,
            "gpt-oss-120b",
            subj,
            "subject_map",
            map_file,
            total_q,
            est_tok,
            now_ts,
        )
        jobs_created += 1

    conn.commit()
    return jobs_created


def sanitize_existing_db(conn: sqlite3.Connection, registry: Dict[str, Any]) -> Dict[str, int]:
    """In-place streaming sanitization, subject-routing fix, rich canonical promotion, and FTS5 rebuild."""
    import gc

    t0 = time.time()
    print("[SanitizeDB] Step 1/4: Checking subject_code routing collisions...", flush=True)
    rerouted_tests = 0
    rerouted_qs = 0
    test_rows = conn.execute(
        """
        SELECT t.test_uid, t.subject_code, sf.filename, t.folder_path, t.title
        FROM tests t
        JOIN source_files sf ON sf.file_id = t.file_id
        """
    ).fetchall()
    test_updates: List[Tuple[str, str]] = []
    test_remap: Dict[str, str] = {}
    for test_uid, old_subj, fn, fp, title in test_rows:
        new_subj = infer_subject(fn or "", fp or "", title or "", registry)
        if new_subj != old_subj:
            test_updates.append((new_subj, test_uid))
            test_remap[test_uid] = new_subj
    if test_updates:
        conn.executemany("UPDATE tests SET subject_code = ? WHERE test_uid = ?", test_updates)
        rerouted_tests = len(test_updates)
        conn.commit()
    print(f"  -> Found {rerouted_tests} tests to re-route (applying to questions during streaming pass)", flush=True)

    print("[SanitizeDB] Step 2/4: Streaming spam/watermark & plain UTF-8 normalization across all rows...", flush=True)
    last_rowid = 0
    rows_scanned = 0
    rows_updated = 0
    chunk_size = 10000
    while True:
        chunk = conn.execute(
            """
            SELECT rowid, test_uid, subject_code, topic_hint, stem_text, options_json, explanation_html
            FROM questions
            WHERE rowid > ?
            ORDER BY rowid
            LIMIT ?
            """,
            (last_rowid, chunk_size),
        ).fetchall()
        if not chunk:
            break
        last_rowid = chunk[-1][0]
        updates: List[Tuple[str, str, str, str, str, int]] = []
        for rid, t_uid, subj_code, th, stem, opts_j, expl_h in chunk:
            rows_scanned += 1
            new_subj = test_remap.get(t_uid, subj_code)
            if new_subj != subj_code:
                rerouted_qs += 1
            new_th = normalize_plain_utf8(th)
            new_stem = normalize_plain_utf8(stem)
            new_expl = sanitize_html(expl_h)
            try:
                opts = json.loads(opts_j or "[]")
            except Exception:
                opts = []
            norm_opts = []
            for oi, o in enumerate(opts):
                if isinstance(o, dict):
                    norm_opts.append(
                        {
                            "label": normalize_plain_utf8(str(o.get("label") or chr(65 + oi))).upper(),
                            "text": normalize_plain_utf8(str(o.get("text") or "")),
                            "correct": bool(o.get("correct")),
                        }
                    )
                else:
                    norm_opts.append(
                        {"label": chr(65 + oi), "text": normalize_plain_utf8(str(o)), "correct": False}
                    )
            new_opts_j = json.dumps(norm_opts, ensure_ascii=False)
            if (
                new_subj != subj_code
                or new_th != (th or "")
                or new_stem != (stem or "")
                or new_opts_j != (opts_j or "")
                or new_expl != (expl_h or "")
            ):
                updates.append((new_subj, new_th, new_stem, new_opts_j, new_expl, rid))
        if updates:
            conn.executemany(
                """
                UPDATE questions
                SET subject_code = ?, topic_hint = ?, stem_text = ?, options_json = ?, explanation_html = ?
                WHERE rowid = ?
                """,
                updates,
            )
            conn.commit()
            rows_updated += len(updates)
        if rows_scanned % 100000 == 0:
            print(f"  ... sanitized {rows_scanned} rows ({rows_updated} modified, {rerouted_qs} rerouted)", flush=True)
            gc.collect()
    print(f"  -> Scanned {rows_scanned} rows, updated {rows_updated} rows, rerouted {rerouted_qs} questions", flush=True)

    print("[SanitizeDB] Step 3/4: Rich Explanation Canonical Promotion (<40 clean char stubs -> >=40 char dupes)...", flush=True)
    canon_stubs: Dict[str, str] = {}
    last_rowid = 0
    while True:
        chunk = conn.execute(
            """
            SELECT rowid, q_uid, stem_hash, explanation_html
            FROM questions
            WHERE rowid > ? AND is_canonical = 1
            ORDER BY rowid
            LIMIT ?
            """,
            (last_rowid, chunk_size),
        ).fetchall()
        if not chunk:
            break
        last_rowid = chunk[-1][0]
        for _rid, q_uid, sh, expl_h in chunk:
            if clean_explanation_len(expl_h) < 40:
                canon_stubs[sh] = q_uid

    best_rich: Dict[str, Tuple[int, int, str]] = {}
    last_rowid = 0
    while True:
        chunk = conn.execute(
            """
            SELECT rowid, q_uid, stem_hash, priority_weight, explanation_html
            FROM questions
            WHERE rowid > ? AND is_canonical = 0
            ORDER BY rowid
            LIMIT ?
            """,
            (last_rowid, chunk_size),
        ).fetchall()
        if not chunk:
            break
        last_rowid = chunk[-1][0]
        for _rid, q_uid, sh, pw, expl_h in chunk:
            if sh not in canon_stubs:
                continue
            clen = clean_explanation_len(expl_h)
            if clen >= 40:
                cand = (int(pw or 0), clen, q_uid)
                prev_best = best_rich.get(sh)
                if prev_best is None or (cand[0], cand[1]) > (prev_best[0], prev_best[1]):
                    best_rich[sh] = cand

    promoted_count = len(best_rich)
    if promoted_count:
        demote_params = [(rich_uid, sh) for sh, (_pw, _clen, rich_uid) in best_rich.items()]
        promote_params = [(rich_uid,) for _sh, (_pw, _clen, rich_uid) in best_rich.items()]
        conn.executemany(
            "UPDATE questions SET is_canonical = 0, canonical_q_uid = ? WHERE stem_hash = ?",
            demote_params,
        )
        conn.executemany(
            "UPDATE questions SET is_canonical = 1, canonical_q_uid = NULL WHERE q_uid = ?",
            promote_params,
        )
        conn.commit()
    print(f"  -> Found {len(canon_stubs)} canonical stubs; promoted {promoted_count} rich duplicates!", flush=True)

    print("[SanitizeDB] Step 4/4: Rebuilding questions_fts from sanitized canonical rows...", flush=True)
    conn.execute("DELETE FROM questions_fts")
    conn.commit()
    fts_inserted = 0
    last_rowid = 0
    while True:
        chunk = conn.execute(
            """
            SELECT rowid, q_uid, subject_code, topic_hint, stem_text, explanation_html
            FROM questions
            WHERE rowid > ? AND is_canonical = 1
            ORDER BY rowid
            LIMIT ?
            """,
            (last_rowid, chunk_size),
        ).fetchall()
        if not chunk:
            break
        last_rowid = chunk[-1][0]
        fts_rows = [
            (qu, sc, th or "", st or "", normalize_plain_utf8(eh))
            for _rid, qu, sc, th, st, eh in chunk
        ]
        conn.executemany(
            "INSERT INTO questions_fts(q_uid, subject_code, topic_hint, stem_text, explanation_plain) VALUES (?, ?, ?, ?, ?)",
            fts_rows,
        )
        conn.commit()
        fts_inserted += len(fts_rows)
        if fts_inserted % 100000 == 0:
            print(f"  ... indexed {fts_inserted} FTS5 canonical rows", flush=True)

    print(
        f"[SanitizeDB] Completed in {time.time() - t0:.2f}s | FTS5={fts_inserted} rows | "
        f"Promoted={promoted_count} | ReroutedTests={rerouted_tests}",
        flush=True,
    )
    return {
        "rows_scanned": rows_scanned,
        "rows_updated": rows_updated,
        "canon_stubs_before": len(canon_stubs),
        "rich_promoted": promoted_count,
        "rerouted_tests": rerouted_tests,
        "rerouted_questions": rerouted_qs,
        "fts_rows": fts_inserted,
    }


def main() -> int:
    import gc

    ap = argparse.ArgumentParser(description="MedAtlas Streaming Turrit ETL & Worker Batcher")
    ap.add_argument(
        "--turrit-dir",
        default="/storage/emulated/0/Download/Turrit",
        help="Path to Turrit HTML/APKG archive",
    )
    ap.add_argument(
        "--registry",
        default=str(Path(__file__).resolve().parent.parent / "config" / "subjects_registry.json"),
        help="Path to subjects_registry.json",
    )
    ap.add_argument(
        "--db",
        default=str(Path(__file__).resolve().parent.parent / "build" / "medatlas_raw.sqlite"),
        help="Output SQLite + FTS5 database path",
    )
    ap.add_argument(
        "--batches-dir",
        default=str(Path(__file__).resolve().parent.parent / "build" / "batches"),
        help="Output directory for worker-model JSONL micro-batches",
    )
    ap.add_argument("--filter", default="*", help="Glob pattern inside turrit-dir (default: '*' for HTML+APKG)")
    ap.add_argument("--limit-files", type=int, default=0, help="Max files to process (0 = all matching)")
    ap.add_argument("--batch-size", type=int, default=15, help="Questions per worker JSONL packet (~12K-15K tokens)")
    ap.add_argument("--emit-batches", action="store_true", help="Emit worker JSONL batches after ingest")
    ap.add_argument("--sanitize-db", action="store_true", help="In-place streaming sanitization + rich canonical promotion + FTS5 rebuild")
    args = ap.parse_args()

    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    conn = init_db(Path(args.db))

    if args.sanitize_db:
        stats = sanitize_existing_db(conn, registry)
        print("[SanitizeDB Summary]", json.dumps(stats, indent=2))
        if args.emit_batches:
            jobs = emit_worker_batches(conn, Path(args.batches_dir), batch_size=args.batch_size)
            print(f"[Batches] Registered {jobs} small-model worker jobs in {args.batches_dir}")
        conn.close()
        return 0

    turrit_path = Path(args.turrit_dir)
    candidates = [
        fp
        for fp in sorted(turrit_path.glob(args.filter))
        if fp.is_file()
        and not fp.name.startswith(".")
        and fp.suffix.lower() in ALLOWED_SUFFIXES
    ]
    if args.limit_files > 0:
        candidates = candidates[: args.limit_files]

    print(f"[MedAtlas ETL] Scanning {len(candidates)} file(s) from {turrit_path} -> {args.db}", flush=True)

    total_t, total_q = 0, 0
    t0 = time.time()
    for fp in candidates:
        tc, qc = ingest_file(conn, fp, registry)
        total_t += tc
        total_q += qc
        if tc or qc:
            print(f"  [OK] {fp.name:48s} -> {tc:4d} tests, {qc:6d} Qs", flush=True)
            gc.collect()

    if total_q > 0:
        conn.execute(
            """
            DELETE FROM questions_fts
            WHERE rowid IN (
                SELECT f.rowid FROM questions_fts f
                JOIN questions q ON q.q_uid = f.q_uid
                WHERE q.is_canonical = 0
            )
            """
        )
        conn.commit()

    canon_q = conn.execute("SELECT COUNT(*) FROM questions WHERE is_canonical = 1").fetchone()[0]
    dup_q = conn.execute("SELECT COUNT(*) FROM questions WHERE is_canonical = 0").fetchone()[0]
    media_cnt = conn.execute("SELECT COUNT(*) FROM media_assets").fetchone()[0]
    src_cnt = conn.execute("SELECT COUNT(*) FROM source_files").fetchone()[0]

    print(
        f"[Summary] SourceFiles={src_cnt} | Extracted {total_t} tests / {total_q} Qs in {time.time()-t0:.2f}s | "
        f"DB Canonical={canon_q}, Deduped={dup_q}, Unique Media={media_cnt}"
    )
    inst_rows = conn.execute(
        "SELECT institute, COUNT(*), SUM(questions_extracted) FROM source_files GROUP BY institute ORDER BY SUM(questions_extracted) DESC"
    ).fetchall()
    for inst, fcnt, qsum in inst_rows:
        print(f"  [Institute] {inst:16s} files={fcnt:3d} questions={qsum or 0:7d}")

    if args.emit_batches:
        jobs = emit_worker_batches(conn, Path(args.batches_dir), batch_size=args.batch_size)
        print(f"[Batches] Registered {jobs} small-model worker jobs in {args.batches_dir}")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
