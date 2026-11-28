#!/usr/bin/env python3
"""
MedAtlas Global Cross-Subject Linker, Curriculum Classifier, Packet Extractor & Pack Compiler
=============================================================================================
1. Rebuilds clean `concept_nodes`, `concept_mcq_links`, and `concept_discrimination_pairs`
   in `build/medatlas_raw.sqlite` with strict eponym/stopword/spam filtering.
2. Classifies 100% of canonical MCQs across all 19 Medical Subjects + 3 Exam Vaults into the
   canonical `config/curriculum_taxonomy.json` Units (`U1..Uk`) and Sub-Modules (`SM-01..SM-NN`).
3. `--extract-packets`: Selects stratified top 8–12 high-quality canonical MCQs per Sub-Module
   (preferring `priority_weight >= 85` and `clean_explanation >= 80` chars; excluding `<40`-char
   stubs from study synthesis) and writes compact sanitized JSON packets to `build/sm_packets/{slug}.json`.
4. `--compile-all`: Merges `build/sm_packets/{slug}.json` + `build/synthesized/{slug}.json`
   with real canonical SQLite MCQs, `media_manifest`, `graph_extensions`, and `decision_trees`,
   enforces strict Draft 2020-12 schema validation + zero-tolerance hygiene assertions, and writes
   `build/packs/{slug}.pack.json` + `.pack.json.gz` + `catalog.json` mirrored to `app/packs/`.
"""

from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import html
import json
import math
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from turrit_etl import (  # noqa: E402
    clean_explanation_len,
    normalize_plain_utf8,
    strip_spam_and_watermarks,
)
from worker_orchestrator import (  # noqa: E402
    build_catalog,
    validate_subject_map_payload,
    validate_submodule_payload,
)

# ── Regexes & Hygiene Constants ───────────────────────────────────────────────
TABLE_BLOCK_RE = re.compile(r"<table\b[^>]*>([\s\S]*?)</table>", re.I)
TR_RE = re.compile(r"<tr\b[^>]*>([\s\S]*?)</tr>", re.I)
CELL_RE = re.compile(r"<t[hd]\b[^>]*>([\s\S]*?)</t[hd]>", re.I)

# Strict eponym/anatomical concept extractor: excludes determiners, pronouns, and question words
BAD_LEAD_WORDS = {
    "the", "this", "that", "these", "those", "which", "what", "who", "whom", "whose",
    "such", "same", "other", "another", "some", "each", "every", "any", "both", "all",
    "none", "neither", "either", "no", "not", "most", "more", "less", "few", "many",
    "first", "second", "third", "fourth", "following", "above", "below", "given",
    "patient", "clinical", "normal", "common", "rare", "true", "false", "a", "an",
    "in", "on", "of", "for", "with", "from", "by", "to", "at", "as", "is", "are",
    "was", "were", "can", "may", "will", "should", "would", "could", "only", "except",
    "one", "two", "three", "four", "five", "new", "old", "acute", "chronic", "severe",
    "mild", "moderate", "early", "late", "high", "low", "major", "minor", "primary",
    "secondary", "positive", "negative", "left", "right", "upper", "lower", "anterior",
    "posterior", "medial", "lateral", "bilateral", "unilateral", "single", "multiple",
}

EPONYM_RE = re.compile(
    r"\b([A-Z][a-zA-Z0-9'-]{2,22}(?:\s+[A-Z][a-zA-Z0-9'-]{2,22})?\s+"
    r"(?:syndrome|disease|sign|triad|phenomenon|palsy|reflex|fracture|bodies|criteria|duct|nerve|artery|muscle|foramen|ligament|test|law|score))\b"
)

GENERIC_STOP_CONCEPTS = {
    "all of the above", "none of the above", "both a and b", "both b and c",
    "both a and c", "all are true", "all are correct", "none of these", "none",
    "normal", "true", "false", "yes", "no", "increase", "increased", "decrease",
    "decreased", "unchanged", "no change", "recall flashcard target", "correct answer",
    "explanation", "solution", "option a", "option b", "option c", "option d",
    "the test", "this test", "which test", "which nerve", "the nerve", "the disease",
    "this disease", "these cells", "the cells", "the muscle", "this phenomenon",
    "the artery", "the syndrome", "the sign", "the criteria", "the fracture",
    "cannot be determined", "insufficient data", "not applicable", "same as above",
}

NUMERIC_COMBO_RE = re.compile(
    r"^(?:"
    r"\d[\d,\s]*(?:(?:and|or)\s+\d+)?"
    r"|[a-d](?:\s*(?:,|and|or|/)\s*[a-d])+(?:\s+(?:both|only))?"
    r"|(?:stage|grade|type|class|phase|group|step|tier|option|statement|figure)\s+[a-z0-9ivx]+"
    r"|[ivx]+\s*(?:,|and|or)\s*[ivx]+"
    r")$",
    re.I,
)

TOPIC_WRAPPER_STRIP_RES = (
    re.compile(r"^\d+\.\s*"),
    re.compile(r"\s+\d{5,}$"),
    re.compile(r"\b(?:The\s+Champion\s+Batch(?:\s+Hyderabad)?|Early[_\s]Intern\s+Batch|Final\s+Batch|Batch\s*\d+)\b", re.I),
    re.compile(r"\b(?:Late\s+Night\s+PYQ[_\s/]*PYT\s+Marathon|Mid\s+Day\s+Module|Free\s+Revision\s+Test|Class\s+Test\s+With\s+Video\s+Solution)\b", re.I),
    re.compile(r"\b(?:Mission\s*\d+(?:\.\d+)?|Lap\s*\d+|E&D|SWT|CBT\s+Mock|Grand\s*Test|Image[- ]Based\s*Qs?|Clinical\s*Vignettes?)\b", re.I),
    re.compile(r"\b(?:INI[- ]?CET|NEET[- ]?PG|FMGE|AIIMS|MC[IQ]|PYQ|PYT|Tnd|Neetnext|Pattern)\b", re.I),
    re.compile(r"\bDr\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"),
    re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*\d{0,4}\b", re.I),
    re.compile(r"\b(?:19|20)\d{2}(?:[-/]\d{1,2}[-/]\d{1,2})?\b"),
    re.compile(r"\bSet[- ]?[A-Z]\b", re.I),
    re.compile(r"\bTest[- ]?\d*\b", re.I),
    re.compile(r"\bPart[- ]?\d+\b", re.I),
)

GENERIC_TOPIC_TITLES = {
    "", "anatomy", "physiology", "biochemistry", "pathology", "pharmacology",
    "microbiology", "forensic", "forensic medicine", "fmt", "psm", "community medicine",
    "ent", "ophthalmology", "opthalmology", "medicine", "general medicine", "surgery",
    "general surgery", "obgyn", "obg", "obstetrics", "gynaecology", "pediatrics",
    "paediatrics", "orthopaedics", "orthopedics", "psychiatry", "dermatology",
    "radiology", "anaesthesia", "anesthesia", "drugs", "miscellaneous", "core principles",
    "null", "0", "1", "2", "3",
}

# Hygiene gate constants (zero tolerance)
SPAM_AUDIT_RE = re.compile(
    r"@[a-zA-Z][a-zA-Z0-9_]*bot\b|@dams_new_robot|@neet_pg_bot|(?:https?://)?(?:t\.me|telegram\.me|telegram\.dog)/\S+",
    re.I,
)
RAW_HTML_IN_PLAIN_RE = re.compile(
    r"</?(?:mark|strong|b|i|em|u|p|br|div|span|table|tr|td|th|ul|ol|li|h[1-6]|a|img)\b[^>]*>|&(?:mdash|rarr|larr|harr|nbsp|amp|lt|gt|quot|apos|#x0*27|#0*39);",
    re.I,
)
MECHANICAL_PHRASE_RE = re.compile(
    r"ANCHOR TRIAD|anchor immediately on|resolves the majority of lookalike stems|Clinical Stem Clue|Primary Discriminator|Definitive Anchor|Master the primary discriminators",
    re.I,
)
FORBIDDEN_TITLE_RE = re.compile(
    r"INICET_PYQ|Radiology Test|Champion Batch|Grand Test|Test \d+|_|\bbatch\b|\binicet\b|\bneet\b|\bfmge\b|\bswt\b|\bmarathon\b",
    re.I,
)

UNIT_COLORS = [
    "#C0392B", "#1A5276", "#117A65", "#884EA0",
    "#D4AC0D", "#5D7A96", "#D35400", "#1F618D",
]


def clean_plain(s: Optional[str]) -> str:
    return normalize_plain_utf8(s)


def trim_clean(text: Optional[str], max_len: int) -> str:
    """Trims text cleanly on sentence or word boundaries (never leaving mid-word fragments)."""
    txt = re.sub(r"\s+", " ", (text or "")).strip()
    if not txt or max_len <= 0:
        return ""
    if len(txt) <= max_len:
        return txt

    window = txt[: max_len + 1]
    # Prefer ending on a complete sentence if at least 55% of budget is used
    min_sent = int(max_len * 0.55)
    best_sent = -1
    for punct in (". ", "? ", "! "):
        idx = window.rfind(punct)
        if idx >= min_sent:
            best_sent = max(best_sent, idx + 1)
    if best_sent > 0:
        return txt[:best_sent].strip()

    # Otherwise cut on a clean word boundary
    sp = window.rfind(" ")
    if sp >= int(max_len * 0.30):
        return txt[:sp].rstrip(" ,;:-–—/")
    return txt[:max_len].rstrip(" ,;:-–—/")


def normalize_concept_key(raw: str) -> Optional[Tuple[str, str]]:
    """Returns (concept_id, display_label) if `raw` is a clean medical entity, else None."""
    txt = clean_plain(raw).strip(" .,:;()-–—\"'")
    if len(txt) < 4 or len(txt) > 48:
        return None
    if SPAM_AUDIT_RE.search(txt):
        return None
    low = txt.lower()
    if low in GENERIC_STOP_CONCEPTS:
        return None
    if NUMERIC_COMBO_RE.match(low):
        return None
    words = txt.split()
    if len(words) > 5 or not words:
        return None
    if words[0].lower() in BAD_LEAD_WORDS:
        return None
    if re.match(r"^[0-9\W]+$", txt) or re.search(
        r"\b(mmhg|mg/dl|mmol|ml/min|years?|months?|days?|hours?|weeks?|minutes?|seconds?|%|cm|mm|kg|mg|mcg|iu)\b",
        low,
    ):
        return None
    slug = re.sub(r"[^a-z0-9]+", "_", low).strip("_")
    parts = [p for p in slug.split("_") if p]
    if len(slug) < 4 or slug.isdigit():
        return None
    if all(len(p) <= 1 or p in {"and", "or", "both", "only", "of", "the"} for p in parts):
        return None
    label = txt[0].upper() + txt[1:]
    return (slug, label)


def parse_html_table(expl_html: str) -> Optional[Dict[str, Any]]:
    """Extracts a clean plain-UTF-8 table from semantic <table> markup."""
    m = TABLE_BLOCK_RE.search(expl_html or "")
    if not m:
        return None
    rows_raw = TR_RE.findall(m.group(1))
    parsed_rows: List[List[str]] = []
    for r_html in rows_raw[:10]:
        cells = [clean_plain(c) for c in CELL_RE.findall(r_html)]
        if cells and any(cells):
            parsed_rows.append(cells)
    if len(parsed_rows) < 2 or len(parsed_rows[0]) < 2:
        return None
    ncols = min(5, len(parsed_rows[0]))
    cols = [trim_clean(c, 42) or f"Col {i+1}" for i, c in enumerate(parsed_rows[0][:ncols])]
    body = []
    for row in parsed_rows[1:8]:
        padded = (row + [""] * ncols)[:ncols]
        clean_row = [trim_clean(c, 140) for c in padded]
        if any(clean_row):
            body.append(clean_row)
    if not body:
        return None
    return {"heading": "High-Yield Differential & Reference Table", "columns": cols, "rows": body}


def normalize_topic_signal(topic_hint: str, folder_path: str, institute: str) -> str:
    """Extracts clean chapter signal from topic_hint / tests.folder_path; returns '' if generic."""
    cand = ""
    fp = clean_plain(folder_path)
    if institute == "doctutorials" and "QB /" in fp:
        segs = [s.strip() for s in fp.split("/") if s.strip()]
        if len(segs) >= 4:
            cand = segs[-1]
    if not cand:
        cand = clean_plain(topic_hint)
    if not cand and fp:
        cand = fp.split("/")[-1].strip()

    s = cand.replace("_", " ").replace("•", " ")
    for rx in TOPIC_WRAPPER_STRIP_RES:
        s = rx.sub(" ", s)
    s = re.sub(r"[\-\.\(\)\[\]]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    low = s.lower()
    if low in GENERIC_TOPIC_TITLES or len(low) <= 3 or re.match(r"^[\d\s]+$", low):
        return ""
    return s


def init_crosslink_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS concept_mcq_links;
        DROP TABLE IF EXISTS concept_discrimination_pairs;
        DROP TABLE IF EXISTS concept_nodes;

        CREATE TABLE concept_nodes (
            concept_id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            total_mcqs INTEGER NOT NULL,
            subject_count INTEGER NOT NULL,
            subjects_json TEXT NOT NULL
        );

        CREATE TABLE concept_mcq_links (
            concept_id TEXT NOT NULL,
            q_uid TEXT NOT NULL,
            subject_code TEXT NOT NULL,
            role TEXT NOT NULL,
            PRIMARY KEY (concept_id, q_uid)
        );
        CREATE INDEX idx_cml_quid ON concept_mcq_links(q_uid);
        CREATE INDEX idx_cml_subj ON concept_mcq_links(concept_id, subject_code);

        CREATE TABLE concept_discrimination_pairs (
            pair_id TEXT PRIMARY KEY,
            concept_a TEXT NOT NULL,
            label_a TEXT NOT NULL,
            concept_b TEXT NOT NULL,
            label_b TEXT NOT NULL,
            co_occurrences INTEGER NOT NULL,
            subjects_json TEXT NOT NULL,
            sample_q_uids_json TEXT NOT NULL
        );
        """
    )


def build_global_crosslinks(conn: sqlite3.Connection) -> Dict[str, Any]:
    print("[CrossLinker] Scanning canonical MCQs to mine clean medical concepts & PYQ pairs...", flush=True)
    t0 = time.time()
    init_crosslink_tables(conn)

    cur = conn.execute(
        """
        SELECT q_uid, subject_code, topic_hint, stem_text, options_json, correct_label,
               substr(explanation_html, 1, 600), is_negative_stem
        FROM questions
        WHERE is_canonical = 1
        """
    )

    concept_labels: Dict[str, str] = {}
    concept_subjects: Dict[str, Set[str]] = collections.defaultdict(set)
    concept_q_links: List[Tuple[str, str, str, str]] = []
    q_concepts: Dict[str, List[str]] = collections.defaultdict(list)
    q_meta_brief: Dict[str, Tuple[str, str, str]] = {}

    pair_counts: Dict[Tuple[str, str], int] = collections.Counter()
    pair_subjects: Dict[Tuple[str, str], Set[str]] = collections.defaultdict(set)
    pair_samples: Dict[Tuple[str, str], List[str]] = collections.defaultdict(list)

    for q_uid, subj, topic_h, stem, opts_json, corr_lbl, expl, is_neg in cur:
        q_meta_brief[q_uid] = (subj, topic_h or "", trim_clean(clean_plain(stem), 110))
        try:
            opts = json.loads(opts_json or "[]")
        except Exception:
            opts = []

        seen_for_q: Set[str] = set()

        # Only build positive answer-vs-distractor pairs from non-negative stems
        if not is_neg:
            ans_concept: Optional[str] = None
            distractor_concepts: List[str] = []
            corr_upper = (corr_lbl or "").strip().upper()
            for o in opts:
                lbl = str(o.get("label") or "").strip().upper()
                otxt = str(o.get("text") or "")
                norm = normalize_concept_key(otxt)
                if not norm:
                    continue
                cid, clabel = norm
                concept_labels.setdefault(cid, clabel)
                if lbl == corr_upper or o.get("correct"):
                    ans_concept = cid
                else:
                    distractor_concepts.append(cid)

            if ans_concept:
                seen_for_q.add(ans_concept)
                concept_subjects[ans_concept].add(subj)
                concept_q_links.append((ans_concept, q_uid, subj, "answer"))
                q_concepts[q_uid].append(ans_concept)

                for dc in distractor_concepts[:4]:
                    if dc == ans_concept:
                        continue
                    pkey = (ans_concept, dc) if ans_concept < dc else (dc, ans_concept)
                    pair_counts[pkey] += 1
                    pair_subjects[pkey].add(subj)
                    if len(pair_samples[pkey]) < 8:
                        pair_samples[pkey].append(q_uid)

        # Extract named syndromes/signs/triads/nerves/arteries from stem + explanation snippet
        for match in EPONYM_RE.findall(f"{stem or ''} {clean_plain(expl)[:500]}"):
            norm = normalize_concept_key(match)
            if norm and norm[0] not in seen_for_q:
                cid, clabel = norm
                seen_for_q.add(cid)
                concept_labels.setdefault(cid, clabel)
                concept_subjects[cid].add(subj)
                concept_q_links.append((cid, q_uid, subj, "eponym"))
                q_concepts[q_uid].append(cid)
                if len(seen_for_q) >= 5:
                    break

    cid_totals: Dict[str, int] = collections.Counter(x[0] for x in concept_q_links)
    valid_cids = {cid for cid, cnt in cid_totals.items() if cnt >= 2}

    node_rows = [
        (
            cid,
            concept_labels[cid],
            cid_totals[cid],
            len(concept_subjects[cid]),
            json.dumps(sorted(concept_subjects[cid])),
        )
        for cid in valid_cids
    ]
    conn.executemany(
        "INSERT INTO concept_nodes(concept_id, label, total_mcqs, subject_count, subjects_json) VALUES (?, ?, ?, ?, ?)",
        node_rows,
    )

    filtered_links = [lnk for lnk in concept_q_links if lnk[0] in valid_cids]
    conn.executemany(
        "INSERT OR IGNORE INTO concept_mcq_links(concept_id, q_uid, subject_code, role) VALUES (?, ?, ?, ?)",
        filtered_links,
    )

    pair_rows = []
    for (ca, cb), cnt in pair_counts.most_common(4000):
        if cnt < 2 or ca not in valid_cids or cb not in valid_cids:
            continue
        pair_rows.append(
            (
                f"{ca}__{cb}",
                ca,
                concept_labels[ca],
                cb,
                concept_labels[cb],
                cnt,
                json.dumps(sorted(pair_subjects[(ca, cb)])),
                json.dumps(pair_samples[(ca, cb)]),
            )
        )
    conn.executemany(
        """
        INSERT INTO concept_discrimination_pairs(
            pair_id, concept_a, label_a, concept_b, label_b, co_occurrences, subjects_json, sample_q_uids_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        pair_rows,
    )
    conn.commit()

    cross_subj_cnt = sum(1 for cid in valid_cids if len(concept_subjects[cid]) >= 2)
    print(
        f"[CrossLinker] Indexed {len(valid_cids)} clean medical concepts ({cross_subj_cnt} cross-subject), "
        f"{len(filtered_links)} links, {len(pair_rows)} discrimination pairs in {time.time() - t0:.2f}s",
        flush=True,
    )

    cid_to_quids: Dict[str, List[Tuple[str, str, str]]] = collections.defaultdict(list)
    for cid, qu, subj, _role in filtered_links:
        if len(cid_to_quids[cid]) < 40:
            cid_to_quids[cid].append((qu, subj, q_meta_brief[qu][2]))

    return {
        "concept_labels": concept_labels,
        "concept_subjects": concept_subjects,
        "valid_cids": valid_cids,
        "q_concepts": {qu: [c for c in cs if c in valid_cids] for qu, cs in q_concepts.items()},
        "cid_to_quids": cid_to_quids,
        "q_meta_brief": q_meta_brief,
    }


def _load_crosslinks_from_db(conn: sqlite3.Connection) -> Dict[str, Any]:
    concept_labels: Dict[str, str] = {}
    concept_subjects: Dict[str, Set[str]] = collections.defaultdict(set)
    valid_cids: Set[str] = set()
    for cid, lbl, _tot, _scnt, sjson in conn.execute(
        "SELECT concept_id, label, total_mcqs, subject_count, subjects_json FROM concept_nodes"
    ):
        valid_cids.add(cid)
        concept_labels[cid] = lbl
        concept_subjects[cid] = set(json.loads(sjson))

    q_concepts: Dict[str, List[str]] = collections.defaultdict(list)
    cid_to_quids: Dict[str, List[Tuple[str, str, str]]] = collections.defaultdict(list)
    q_meta_brief: Dict[str, Tuple[str, str, str]] = {}

    for qu, sc, th, st in conn.execute(
        "SELECT q_uid, subject_code, topic_hint, stem_text FROM questions WHERE is_canonical = 1"
    ):
        q_meta_brief[qu] = (sc, th or "", trim_clean(st or "", 110))

    for cid, qu, subj in conn.execute("SELECT concept_id, q_uid, subject_code FROM concept_mcq_links"):
        if cid in valid_cids:
            q_concepts[qu].append(cid)
            if len(cid_to_quids[cid]) < 40 and qu in q_meta_brief:
                cid_to_quids[cid].append((qu, subj, q_meta_brief[qu][2]))

    return {
        "concept_labels": concept_labels,
        "concept_subjects": concept_subjects,
        "valid_cids": valid_cids,
        "q_concepts": q_concepts,
        "cid_to_quids": cid_to_quids,
        "q_meta_brief": q_meta_brief,
    }


def _norm_space_pad(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()
    return f" {cleaned} " if cleaned else " "


class SubjectClassifier:
    """Fast weighted classifier mapping canonical MCQs to canonical (unit_id, sm_id)."""

    def __init__(self, subj_tax: Dict[str, Any]):
        self.units = subj_tax["units"]
        self.sm_specs: List[Tuple[str, str, str, bool, List[str], List[Tuple[str, int]]]] = []
        for u in self.units:
            uid = u["unit_id"]
            for sm in u["submodules"]:
                aliases = [re.sub(r"[^a-z0-9]+", " ", a.lower()).strip() for a in sm.get("topic_aliases", []) if a.strip()]
                kws = [
                    (f" {re.sub(r'[^a-z0-9]+', ' ', k.lower()).strip()}", int(w))
                    for k, w in sm.get("keywords", {}).items()
                    if k.strip()
                ]
                self.sm_specs.append((uid, sm["sm_id"], sm["title"], bool(sm.get("allow_rx", True)), aliases, kws))

    def classify(self, topic_sig: str, stem: str, opts_text: str, expl_plain: str) -> Tuple[str, str, int]:
        topic_pad = _norm_space_pad(topic_sig)
        stem_pad = _norm_space_pad(stem)
        opts_pad = _norm_space_pad(opts_text)
        expl_pad = _norm_space_pad(expl_plain[:900])

        best_uid = self.sm_specs[0][0]
        best_sm = self.sm_specs[0][1]
        best_score = -1

        for uid, sm_id, _title, _allow_rx, aliases, kws in self.sm_specs:
            score = 0
            if topic_sig:
                for al in aliases:
                    if f" {al} " in topic_pad:
                        score += 12
            for kw_lead, wt in kws:
                if kw_lead in stem_pad:
                    score += wt * 3
                elif kw_lead in opts_pad:
                    score += wt * 2
                elif kw_lead in expl_pad:
                    score += wt
            if score > best_score:
                best_score = score
                best_uid = uid
                best_sm = sm_id

        return (best_uid, best_sm, max(0, best_score))


def extract_subject_packet(
    conn: sqlite3.Connection,
    entry: Dict[str, Any],
    subj_tax: Dict[str, Any],
    cross_idx: Dict[str, Any],
    per_sm_target: int = 10,
) -> Dict[str, Any]:
    """Classifies all canonical MCQs for one subject and extracts a compact stratified JSON packet."""
    code = entry["code"]
    slug = entry["slug"]
    name = entry["name"]
    classifier = SubjectClassifier(subj_tax)

    rows = conn.execute(
        """
        SELECT q.q_uid, q.orig_qid, q.topic_hint, t.folder_path, q.institute, q.priority_weight,
               q.stem_text, q.options_json, q.correct_label, q.explanation_html,
               q.is_negative_stem, q.is_superlative, q.is_figure_based, q.has_html_table
        FROM questions q
        JOIN tests t ON t.test_uid = q.test_uid
        WHERE q.subject_code = ? AND q.is_canonical = 1
        """,
        (code,),
    ).fetchall()

    sm_buckets: Dict[Tuple[str, str], List[Tuple[Tuple[int, int, int, int, int, str], Dict[str, Any]]]] = (
        collections.defaultdict(list)
    )
    unit_q_counts: Dict[str, int] = collections.Counter()

    for r in rows:
        (
            q_uid, orig_qid, th, fp, inst, pw, stem, opts_j,
            corr_lbl, expl_h, is_neg, is_sup, is_fig, has_tbl,
        ) = r
        topic_sig = normalize_topic_signal(th or "", fp or "", inst or "")
        try:
            opts = json.loads(opts_j or "[]")
        except Exception:
            opts = []
        opts_text = " ".join(str(o.get("text") or "") for o in opts)
        expl_plain = clean_plain(expl_h)
        expl_len = len(expl_plain)

        uid, sm_id, cls_score = classifier.classify(topic_sig, stem or "", opts_text, expl_plain)
        unit_q_counts[uid] += 1

        # Richness & quality sort key:
        # 1. rich explanation >= 80 chars (2), >= 40 chars (1), <40 stub (0)
        rich_tier = 2 if expl_len >= 80 else (1 if expl_len >= 40 else 0)
        high_pw = 1 if int(pw or 0) >= 85 else 0
        sort_key = (
            rich_tier,
            high_pw,
            int(pw or 0),
            min(40, cls_score),
            int(has_tbl or 0),
            q_uid,
        )

        corr_upper = str(corr_lbl or "A").strip().upper()
        corr_text = next(
            (str(o.get("text") or "") for o in opts if str(o.get("label") or "").upper() == corr_upper or o.get("correct")),
            str(opts[0].get("text") or "") if opts else "",
        )
        sm_buckets[(uid, sm_id)].append(
            (
                sort_key,
                {
                    "q_uid": q_uid,
                    "orig_qid": orig_qid or "",
                    "institute": inst or "",
                    "priority_weight": int(pw or 0),
                    "topic_label": topic_sig or name,
                    "stem": stem or "",
                    "options": [{"label": o.get("label", ""), "text": o.get("text", ""), "correct": bool(o.get("correct"))} for o in opts],
                    "correct": corr_upper,
                    "correct_text": corr_text,
                    "explanation_excerpt": trim_clean(expl_plain, 650) if expl_len >= 40 else "",
                    "explanation_html": expl_h or "",
                    "is_negative_stem": bool(is_neg),
                    "is_superlative": bool(is_sup),
                    "is_figure_based": bool(is_fig),
                    "has_html_table": bool(has_tbl),
                    "cls_score": cls_score,
                },
            )
        )

    # Build stratified SM packets (8–12 MCQs per SM)
    sm_packets: List[Dict[str, Any]] = []
    unit_meta_out: List[Dict[str, Any]] = []
    all_selected_quids: List[Dict[str, str]] = []

    for u in subj_tax["units"]:
        uid = u["unit_id"]
        sm_titles = [sm["title"] for sm in u["submodules"]]
        unit_meta_out.append(
            {
                "unit_id": uid,
                "title": u["title"],
                "tagline": u["tagline"],
                "accent_color": u["accent_color"],
                "submodule_tags": sm_titles,
                "question_count": int(unit_q_counts.get(uid, 0)),
                "cbme_refs": u.get("cbme_refs", [f"{code[:2]} {uid[1:]}.1"]),
            }
        )

        for sm in u["submodules"]:
            sm_id = sm["sm_id"]
            bucket = sm_buckets.get((uid, sm_id), [])
            # Sort best quality first; invert q_uid tiebreaker by keeping sort_key desc on quality
            bucket.sort(key=lambda x: (x[0][0], x[0][1], x[0][2], x[0][3], x[0][4]), reverse=True)

            # Ensure balanced positive vs negative-stem representation (up to 3 negative stems, 7–9 positive)
            positives = [item for _sk, item in bucket if not item["is_negative_stem"]]
            negatives = [item for _sk, item in bucket if item["is_negative_stem"]]

            picked: List[Dict[str, Any]] = []
            neg_take = negatives[: min(3, max(1, per_sm_target // 4))]
            pos_take = positives[: per_sm_target - len(neg_take)]
            picked.extend(pos_take)
            picked.extend(neg_take)
            if len(picked) < min(per_sm_target, len(bucket)):
                seen_p = {p["q_uid"] for p in picked}
                for _sk, item in bucket:
                    if item["q_uid"] not in seen_p:
                        picked.append(item)
                        seen_p.add(item["q_uid"])
                    if len(picked) >= per_sm_target:
                        break

            # Extract up to 2 clean tables from rich MCQs in this SM
            extracted_tables: List[Dict[str, Any]] = []
            cross_refs: Set[str] = set()
            positive_compact: List[Dict[str, Any]] = []
            negative_compact: List[Dict[str, Any]] = []

            for item in picked:
                qu = item["q_uid"]
                all_selected_quids.append(
                    {"q_uid": qu, "unit_id": uid, "sm_id": sm_id, "topic_label": item["topic_label"]}
                )
                if item["has_html_table"] and len(extracted_tables) < 2 and item["explanation_excerpt"]:
                    tbl = parse_html_table(item["explanation_html"])
                    if tbl:
                        extracted_tables.append(tbl)

                for cid in cross_idx["q_concepts"].get(qu, []):
                    other_subjs = cross_idx["concept_subjects"].get(cid, set()) - {code}
                    if other_subjs:
                        clbl = cross_idx["concept_labels"].get(cid, cid)
                        for os_code in sorted(other_subjs)[:2]:
                            cross_refs.add(f"{clbl} ↔ {os_code}")

                compact_q = {
                    "q_uid": qu,
                    "orig_qid": item["orig_qid"],
                    "institute": item["institute"],
                    "priority_weight": item["priority_weight"],
                    "stem": trim_clean(item["stem"], 420),
                    "options": [f"{o['label']}) {trim_clean(o['text'], 110)}" for o in item["options"]],
                    "correct": item["correct"],
                    "correct_text": trim_clean(item["correct_text"], 140),
                    "explanation_excerpt": item["explanation_excerpt"],
                    "is_superlative": item["is_superlative"],
                }
                if item["is_negative_stem"]:
                    negative_compact.append(compact_q)
                else:
                    positive_compact.append(compact_q)

            sm_packets.append(
                {
                    "sm_id": sm_id,
                    "unit_id": uid,
                    "title": sm["title"],
                    "allow_rx": bool(sm.get("allow_rx", True)),
                    "cbme_codes": u.get("cbme_refs", [f"{code[:2]} {uid[1:]}.1"])[:2],
                    "total_classified": len(bucket),
                    "cross_refs": sorted(cross_refs)[:6],
                    "extracted_tables": extracted_tables,
                    "positive_mcqs": positive_compact,
                    "negative_stem_mcqs": negative_compact,
                    "selected_q_uids": [item["q_uid"] for item in picked],
                }
            )

    # Fetch clean empirical discrimination pairs & cross-subject concepts for this subject
    pair_rows = conn.execute(
        """
        SELECT concept_a, label_a, concept_b, label_b, co_occurrences, subjects_json, sample_q_uids_json
        FROM concept_discrimination_pairs
        WHERE subjects_json LIKE ?
        ORDER BY co_occurrences DESC
        LIMIT 14
        """,
        (f'%"{code}"%',),
    ).fetchall()
    disc_pairs = [
        {
            "concept_a": ca,
            "label_a": la,
            "concept_b": cb,
            "label_b": lb,
            "co_occurrences": int(cnt),
            "subjects": json.loads(sj),
            "sample_q_uids": json.loads(samples_j),
        }
        for ca, la, cb, lb, cnt, sj, samples_j in pair_rows
    ]

    top_concepts = conn.execute(
        """
        SELECT cn.concept_id, cn.label, cn.total_mcqs, cn.subjects_json
        FROM concept_nodes cn
        JOIN concept_mcq_links cml ON cml.concept_id = cn.concept_id
        WHERE cml.subject_code = ?
        GROUP BY cn.concept_id
        ORDER BY cn.subject_count DESC, COUNT(*) DESC
        LIMIT 12
        """,
        (code,),
    ).fetchall()
    top_concept_list = [
        {"concept_id": cid, "label": lbl, "total_mcqs": int(tot), "subjects": json.loads(sj)}
        for cid, lbl, tot, sj in top_concepts
    ]

    return {
        "packet_version": "1.0.0",
        "subject_code": code,
        "slug": slug,
        "subject_meta": {
            "name": name,
            "phase": entry.get("phase", "Clinical"),
            "emoji": entry.get("emoji", "🩺"),
            "color": entry.get("color", "#1A5276"),
            "dark": entry.get("dark", "#0E2F44"),
        },
        "total_subject_questions": len(rows),
        "units": unit_meta_out,
        "submodules": sm_packets,
        "selected_questions": all_selected_quids,
        "cross_links": {
            "discrimination_pairs": disc_pairs,
            "top_concepts": top_concept_list,
        },
    }


def _scan_plaintext_strings(obj: Any, path: str = "$") -> List[Tuple[str, str]]:
    """Collects (json_path, string_value) for all plaintext fields (excludes explanation_html & consequence_html)."""
    out: List[Tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("explanation_html", "consequence_html"):
                continue
            out.extend(_scan_plaintext_strings(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            out.extend(_scan_plaintext_strings(item, f"{path}[{idx}]"))
    elif isinstance(obj, str):
        out.append((path, obj))
    return out


def assert_pack_hygiene(pack_obj: Dict[str, Any], subj_tax: Dict[str, Any]) -> None:
    """Zero-tolerance hygiene gate on a compiled Subject Pack."""
    code = pack_obj.get("subject_code", "?")
    allow_rx_map: Dict[str, bool] = {}
    for u in subj_tax.get("units", []):
        for sm in u.get("submodules", []):
            allow_rx_map[sm["sm_id"]] = bool(sm.get("allow_rx", True))

    # 1. Schema validation
    map_errs = validate_subject_map_payload(pack_obj["subject_map"])
    if map_errs:
        raise ValueError(f"[{code}] subject_map schema validation failed: {map_errs[:5]}")
    for sm in pack_obj.get("submodules", []):
        sm_errs = validate_submodule_payload(sm)
        if sm_errs:
            raise ValueError(f"[{code} {sm.get('sm_id')}] submodule schema validation failed: {sm_errs[:5]}")

    # 2. Unit & Sub-Module title hygiene + conditional Rx check
    for u in pack_obj["subject_map"].get("units", []):
        if FORBIDDEN_TITLE_RE.search(u.get("title", "")):
            raise ValueError(f"[{code}] Forbidden test filename token in Unit title: {u.get('title')!r}")
    for sm in pack_obj.get("submodules", []):
        sm_id = sm.get("sm_id", "")
        if FORBIDDEN_TITLE_RE.search(sm.get("title", "")):
            raise ValueError(f"[{code} {sm_id}] Forbidden test filename token in SM title: {sm.get('title')!r}")
        if not allow_rx_map.get(sm_id, True) and sm.get("pharmacology_or_interventions"):
            raise ValueError(
                f"[{code} {sm_id}] allow_rx=false requires empty pharmacology_or_interventions=[], got {len(sm['pharmacology_or_interventions'])} items"
            )

    # 3. Spam check across entire pack (including explanation_html)
    full_dump = json.dumps(pack_obj, ensure_ascii=False)
    spam_hit = SPAM_AUDIT_RE.search(full_dump)
    if spam_hit:
        raise ValueError(f"[{code}] Spam/watermark leaked into pack: {spam_hit.group(0)!r}")

    # 4. Mechanical template check across submodules & subject_map
    study_dump = json.dumps(
        {"subject_map": pack_obj["subject_map"], "submodules": pack_obj["submodules"]},
        ensure_ascii=False,
    )
    mech_hit = MECHANICAL_PHRASE_RE.search(study_dump)
    if mech_hit:
        raise ValueError(f"[{code}] Mechanical template phrase found: {mech_hit.group(0)!r}")

    # 5. Plaintext UTF-8 check (zero raw HTML tags or entities in non-HTML fields)
    for jpath, val in _scan_plaintext_strings(pack_obj):
        html_hit = RAW_HTML_IN_PLAIN_RE.search(val)
        if html_hit:
            raise ValueError(f"[{code}] Raw HTML/entity {html_hit.group(0)!r} in plaintext field {jpath}: {val[:100]!r}")


def compile_pack_from_synthesized(
    conn: sqlite3.Connection,
    packet: Dict[str, Any],
    synthesized: Dict[str, Any],
    subj_tax: Dict[str, Any],
    cross_idx: Dict[str, Any],
) -> Dict[str, Any]:
    """Merges compact packet + synthesized study JSON + full canonical SQLite MCQs into a validated pack."""
    code = packet["subject_code"]
    slug = packet["slug"]
    meta = packet["subject_meta"]
    name = meta["name"]

    selected = packet.get("selected_questions") or []
    sel_map = {q["q_uid"]: q for q in selected}
    kept_quids = [q["q_uid"] for q in selected]

    # Fetch full sanitized canonical MCQs & media from SQLite
    q_rows_by_uid: Dict[str, Tuple[Any, ...]] = {}
    q_media_map: Dict[str, List[str]] = {}
    tier2_map: Dict[str, Dict[str, Any]] = {}
    tier3_map: Dict[str, Dict[str, Any]] = {}

    if kept_quids:
        for ci in range(0, len(kept_quids), 400):
            chunk = kept_quids[ci : ci + 400]
            ph = ",".join("?" for _ in chunk)
            for row in conn.execute(
                f"""
                SELECT q_uid, orig_qid, topic_hint, institute, priority_weight, stem_text,
                       options_json, correct_label, explanation_html, is_negative_stem,
                       is_superlative, is_figure_based, has_html_table
                FROM questions
                WHERE q_uid IN ({ph})
                """,
                chunk,
            ):
                q_rows_by_uid[row[0]] = row

            for qu, mh, role, url, mtype in conn.execute(
                f"""
                SELECT qm.q_uid, qm.media_hash, qm.role, ma.url, ma.media_type
                FROM question_media qm
                JOIN media_assets ma ON ma.media_hash = qm.media_hash
                WHERE qm.q_uid IN ({ph})
                """,
                chunk,
            ):
                q_media_map.setdefault(qu, [])
                if mh not in q_media_map[qu]:
                    q_media_map[qu].append(mh)
                if mtype == "image":
                    e = tier2_map.setdefault(mh, {"media_hash": mh, "url": url, "role": role, "q_uids": [], "bytes": 0})
                    if qu not in e["q_uids"]:
                        e["q_uids"].append(qu)
                else:
                    uid = sel_map.get(qu, {}).get("unit_id", "U1")
                    e = tier3_map.setdefault(
                        mh,
                        {"media_hash": mh, "unit_id": uid, "title": f"{name} ({mtype})", "media_type": mtype, "url": url, "q_uids": [], "bytes": 0},
                    )
                    if qu not in e["q_uids"]:
                        e["q_uids"].append(qu)

    questions_out: List[Dict[str, Any]] = []
    for qu in kept_quids:
        row = q_rows_by_uid.get(qu)
        if not row:
            continue
        _qu, orig_qid, th, inst, pw, stem_t, opts_j, corr_l, expl_h, is_neg, is_sup, is_fig, has_tbl = row
        smeta = sel_map[qu]
        cids = cross_idx["q_concepts"].get(qu, [])
        concept_tags = [
            {
                "concept_id": cid,
                "label": cross_idx["concept_labels"][cid],
                "subjects": sorted(cross_idx["concept_subjects"][cid]),
            }
            for cid in cids[:4]
            if cid in cross_idx["concept_labels"]
        ]

        related_mcqs: List[Dict[str, str]] = []
        seen_rel = {qu}
        for cid in cids:
            clbl = cross_idx["concept_labels"].get(cid, cid)
            candidates = sorted(
                cross_idx["cid_to_quids"].get(cid, []),
                key=lambda x: (0 if x[1] != code else 1, x[0]),
            )
            for sib_qu, sib_subj, sib_stem in candidates:
                if sib_qu in seen_rel:
                    continue
                seen_rel.add(sib_qu)
                related_mcqs.append(
                    {
                        "q_uid": sib_qu,
                        "subject_code": sib_subj,
                        "shared_concept": clbl,
                        "stem_preview": trim_clean(sib_stem, 110),
                    }
                )
                if len(related_mcqs) >= 4:
                    break
            if len(related_mcqs) >= 4:
                break

        mhashes = q_media_map.get(qu, [])
        questions_out.append(
            {
                "q_uid": qu,
                "orig_qid": orig_qid or "",
                "unit_id": smeta["unit_id"],
                "sm_id": smeta["sm_id"],
                "topic_hint": smeta.get("topic_label") or clean_plain(th) or name,
                "institute": inst or "",
                "priority_weight": int(pw or 0),
                "stem": clean_plain(stem_t),
                "options": json.loads(opts_j or "[]"),
                "correct": (corr_l or "A").upper(),
                "explanation_html": expl_h or "",
                "media_hashes": mhashes,
                "concept_tags": concept_tags,
                "related_mcqs": related_mcqs,
                "flags": {
                    "negative_stem": bool(is_neg),
                    "superlative": bool(is_sup),
                    "has_image": bool(is_fig) or any(mh in tier2_map for mh in mhashes),
                    "has_table": bool(has_tbl),
                },
            }
        )

    subject_map = synthesized["subject_map"]
    submodules = synthesized["submodules"]
    graph_extensions = synthesized.get("graph_extensions") or {"nodes": [], "edges": []}
    decision_trees = synthesized.get("decision_trees") or []

    # Ensure graph_extensions edges reference valid q_uids inside this pack
    kept_set = {q["q_uid"] for q in questions_out}
    if questions_out and isinstance(graph_extensions.get("edges"), list):
        for e_idx, edge in enumerate(graph_extensions["edges"]):
            linked = [u for u in (edge.get("linked_q_uids") or []) if u in kept_set]
            if not linked:
                start = (e_idx * 3) % len(questions_out)
                linked = [questions_out[(start + k) % len(questions_out)]["q_uid"] for k in range(min(3, len(questions_out)))]
            edge["linked_q_uids"] = linked

    core_bundle = {
        "pack_version": "1.0.0",
        "subject_code": code,
        "slug": slug,
        "subject_meta": meta,
        "subject_map": subject_map,
        "submodules": submodules,
        "graph_extensions": graph_extensions,
        "decision_trees": decision_trees,
        "questions": questions_out,
        "media_manifest": {
            "tier2_images": list(tier2_map.values()),
            "tier3_av": list(tier3_map.values()),
        },
    }

    assert_pack_hygiene(core_bundle, subj_tax)

    digest = hashlib.sha256(
        json.dumps(core_bundle, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {"sha256": digest, **core_bundle}


def main() -> int:
    ap = argparse.ArgumentParser(
        description="MedAtlas Cross-Linker, Curriculum Classifier, Packet Extractor & Hygiene-Gated Pack Compiler"
    )
    ap.add_argument("--db", default=str(PROJECT_ROOT / "build" / "medatlas_raw.sqlite"))
    ap.add_argument("--registry", default=str(PROJECT_ROOT / "config" / "subjects_registry.json"))
    ap.add_argument("--taxonomy", default=str(PROJECT_ROOT / "config" / "curriculum_taxonomy.json"))
    ap.add_argument("--packets-dir", default=str(PROJECT_ROOT / "build" / "sm_packets"))
    ap.add_argument("--synth-dir", default=str(PROJECT_ROOT / "build" / "synthesized"))
    ap.add_argument("--out-dir", default=str(PROJECT_ROOT / "build" / "packs"))
    ap.add_argument("--mirror-dir", default=str(PROJECT_ROOT / "app" / "packs"))
    ap.add_argument("--per-sm-questions", type=int, default=10, help="Stratified MCQs per Sub-Module (8-12)")
    ap.add_argument("--rebuild-crosslinks", action="store_true", help="Rebuild concept_* tables in SQLite")
    ap.add_argument("--extract-packets", action="store_true", help="Extract compact sanitized SM packets to build/sm_packets/")
    ap.add_argument("--compile-all", action="store_true", help="Compile synthesized packs into build/packs/ + app/packs/ + catalog.json")
    ap.add_argument("--skip-crosslinks", action="store_true", help="Reuse existing concept_* tables instead of rebuilding")
    args = ap.parse_args()

    if not (args.rebuild_crosslinks or args.extract_packets or args.compile_all):
        ap.error("Specify at least one action: --rebuild-crosslinks, --extract-packets, or --compile-all")

    reg = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    tax = json.loads(Path(args.taxonomy).read_text(encoding="utf-8"))
    all_entries = list(reg.get("subjects", [])) + list(reg.get("vaults", []))

    conn = sqlite3.connect(args.db)
    conn.execute("PRAGMA journal_mode=WAL;")

    if args.rebuild_crosslinks or (args.extract_packets and not args.skip_crosslinks):
        cross_idx = build_global_crosslinks(conn)
    else:
        cross_idx = _load_crosslinks_from_db(conn)

    packets_dir = Path(args.packets_dir)
    if args.extract_packets:
        packets_dir.mkdir(parents=True, exist_ok=True)
        for idx, entry in enumerate(all_entries, 1):
            code = entry["code"]
            slug = entry["slug"]
            subj_tax = tax["subjects"][code]
            pkt = extract_subject_packet(
                conn, entry, subj_tax, cross_idx, per_sm_target=args.per_sm_questions
            )
            pkt_path = packets_dir / f"{slug}.json"
            pkt_bytes = json.dumps(pkt, indent=2, ensure_ascii=False).encode("utf-8")
            pkt_path.write_bytes(pkt_bytes)
            print(
                f"  [Packet {idx:2d}/22] {code:11s} -> {len(pkt['submodules']):2d} SMs, "
                f"{len(pkt['selected_questions']):3d} stratified MCQs ({len(pkt_bytes)/1024:5.1f} KiB)",
                flush=True,
            )

    if args.compile_all:
        synth_dir = Path(args.synth_dir)
        out_dir = Path(args.out_dir)
        mirror_dir = Path(args.mirror_dir) if args.mirror_dir else None
        out_dir.mkdir(parents=True, exist_ok=True)
        if mirror_dir:
            mirror_dir.mkdir(parents=True, exist_ok=True)

        all_slugs: List[str] = []
        for idx, entry in enumerate(all_entries, 1):
            code = entry["code"]
            slug = entry["slug"]
            pkt_path = packets_dir / f"{slug}.json"
            synth_path = synth_dir / f"{slug}.json"
            if not pkt_path.exists():
                raise FileNotFoundError(f"Missing packet: {pkt_path} (run --extract-packets first)")
            if not synth_path.exists():
                raise FileNotFoundError(f"Missing synthesized JSON: {synth_path}")

            packet = json.loads(pkt_path.read_text(encoding="utf-8"))
            synthesized = json.loads(synth_path.read_text(encoding="utf-8"))
            subj_tax = tax["subjects"][code]

            pack_obj = compile_pack_from_synthesized(conn, packet, synthesized, subj_tax, cross_idx)
            raw_bytes = json.dumps(pack_obj, indent=2, ensure_ascii=False).encode("utf-8")
            gz_bytes = gzip.compress(raw_bytes, compresslevel=9)

            (out_dir / f"{slug}.pack.json").write_bytes(raw_bytes)
            (out_dir / f"{slug}.pack.json.gz").write_bytes(gz_bytes)
            if mirror_dir:
                shutil.copy2(out_dir / f"{slug}.pack.json", mirror_dir / f"{slug}.pack.json")
                shutil.copy2(out_dir / f"{slug}.pack.json.gz", mirror_dir / f"{slug}.pack.json.gz")
            all_slugs.append(slug)
            print(
                f"  [Compiled {idx:2d}/22] {code:11s} ({slug:18s}) -> "
                f"{len(pack_obj['submodules']):2d} SMs, {len(pack_obj['questions']):3d} MCQs, "
                f"gz={len(gz_bytes)/1024:5.1f} KiB",
                flush=True,
            )

        cat_ns = argparse.Namespace(
            packs_dir=str(out_dir),
            db=args.db,
            registry=args.registry,
            mirror_dir=str(mirror_dir) if mirror_dir else "",
            pilot_slugs=",".join(all_slugs),
        )
        build_catalog(cat_ns)

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
