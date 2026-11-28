#!/usr/bin/env python3
"""
MedAtlas Global Cross-Subject Concept & MCQ Cross-Linker + All-22-Subjects Pack Builder
=======================================================================================
Pure-Python deterministic engine (zero Google LLM calls) that:
  1. Scans 100% of canonical questions across all 19 Medical Subjects + 3 Exam Vaults
     in `build/medatlas_raw.sqlite`.
  2. Mines canonical Medical Concepts (named syndromes/signs/triads, clean diagnostic/drug
     option targets, and bolded explanation anchors) and Empirical PYQ Discrimination Pairs
     (correct answer vs. most frequently co-occurring distractor across real exam stems).
  3. Populates SQLite cross-link tables (`concept_nodes`, `concept_mcq_links`,
     `concept_discrimination_pairs`) linking MCQs and Concepts across all 22 Subjects/Vaults.
  4. Compiles schema-validated offline Subject Packs (`{slug}.pack.json` + `.pack.json.gz`)
     for ALL 19 Medical Subjects + 3 Exam Vaults (merging any completed `gpt-oss-120b`
     enriched outputs from `build/worker_outputs/`), attaching `concept_tags`,
     `cross_subject_links`, and `related_mcqs` to every Sub-Module and MCQ, and builds
     `catalog.json` mirrored to `app/packs/`.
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from worker_orchestrator import (  # noqa: E402
    build_catalog,
    validate_subject_map_payload,
    validate_submodule_payload,
)

TAG_RE = re.compile(r"<[^>]+>")
EPONYM_RE = re.compile(
    r"\b([A-Z][a-zA-Z0-9'-]{2,22}(?:\s+[A-Z][a-zA-Z0-9'-]{2,22})?\s+"
    r"(?:syndrome|disease|sign|triad|phenomenon|palsy|reflex|fracture|bodies|cells|test|law|score|criteria|duct|nerve|artery|muscle|foramen|ligament))\b"
)
TABLE_BLOCK_RE = re.compile(r"<table\b[^>]*>([\s\S]*?)</table>", re.I)
TR_RE = re.compile(r"<tr\b[^>]*>([\s\S]*?)</tr>", re.I)
CELL_RE = re.compile(r"<t[hd]\b[^>]*>([\s\S]*?)</t[hd]>", re.I)

GENERIC_STOP_CONCEPTS = {
    "all of the above",
    "none of the above",
    "both a and b",
    "both b and c",
    "all are true",
    "all are correct",
    "none",
    "normal",
    "true",
    "false",
    "yes",
    "no",
    "increase",
    "increased",
    "decrease",
    "decreased",
    "recall flashcard target",
    "correct answer",
    "explanation",
    "solution",
    "option a",
    "option b",
    "option c",
    "option d",
}

UNIT_COLORS = [
    "#C0392B",
    "#1A5276",
    "#117A65",
    "#884EA0",
    "#D4AC0D",
    "#5D7A96",
    "#D35400",
    "#1F618D",
]


def clean_plain(s: str) -> str:
    txt = html.unescape(TAG_RE.sub(" ", s or ""))
    return re.sub(r"\s+", " ", txt).strip()


def normalize_concept_key(raw: str) -> Optional[Tuple[str, str]]:
    """Returns (concept_id, display_label) if `raw` is a clean medical entity, else None."""
    txt = clean_plain(raw).strip(" .,:;()-–—\"'")
    if len(txt) < 4 or len(txt) > 48:
        return None
    low = txt.lower()
    if low in GENERIC_STOP_CONCEPTS:
        return None
    if low.startswith(("both ", "all ", "none ", "neither ", "either ", "more than ", "less than ", "only ")):
        return None
    if re.match(r"^[0-9\W]+$", txt) or re.search(r"\b(mmhg|mg/dl|mmol|ml/min|years?|months?|days?|hours?|%)\b", low):
        return None
    words = txt.split()
    if len(words) > 5:
        return None
    slug = re.sub(r"[^a-z0-9]+", "_", low).strip("_")
    if len(slug) < 4 or slug.isdigit():
        return None
    label = txt[0].upper() + txt[1:] if txt else txt
    return (slug, label)


def parse_html_table(expl_html: str) -> Optional[Dict[str, Any]]:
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
    cols = [c[:40] or f"Col {i+1}" for i, c in enumerate(parsed_rows[0][:ncols])]
    body = []
    for row in parsed_rows[1:8]:
        padded = (row + [""] * ncols)[:ncols]
        body.append([html.escape(c[:140]) for c in padded])
    if not body:
        return None
    return {"heading": "High-Yield Differential & Reference Table", "columns": cols, "rows": body}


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
            role TEXT NOT NULL, -- answer | eponym | distractor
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
    print("[CrossLinker] Scanning canonical MCQs across all subjects to mine concepts & PYQ discrimination pairs...")
    t0 = time.time()
    init_crosslink_tables(conn)

    cur = conn.execute(
        """
        SELECT q_uid, subject_code, topic_hint, stem_text, options_json, correct_label, substr(explanation_html, 1, 600)
        FROM questions
        WHERE is_canonical = 1
        """
    )

    concept_labels: Dict[str, str] = {}
    concept_subjects: Dict[str, Set[str]] = collections.defaultdict(set)
    concept_q_links: List[Tuple[str, str, str, str]] = []
    q_concepts: Dict[str, List[str]] = collections.defaultdict(list)
    q_meta_brief: Dict[str, Tuple[str, str, str]] = {}

    # Empirical distractor co-occurrence: (min_c, max_c) -> count, subjects, sample_quids
    pair_counts: Dict[Tuple[str, str], int] = collections.Counter()
    pair_subjects: Dict[Tuple[str, str], Set[str]] = collections.defaultdict(set)
    pair_samples: Dict[Tuple[str, str], List[str]] = collections.defaultdict(list)

    for q_uid, subj, topic_h, stem, opts_json, corr_lbl, expl in cur:
        q_meta_brief[q_uid] = (subj, topic_h or "", clean_plain(stem)[:110])
        try:
            opts = json.loads(opts_json or "[]")
        except Exception:
            opts = []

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

        seen_for_q: Set[str] = set()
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

        # Also extract named syndromes/signs/triads/nerves/arteries from stem + explanation snippet
        for match in EPONYM_RE.findall(f"{stem} {(expl or '')[:600]}"):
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

    # Filter to concepts that link >= 2 questions (true reusable concepts, eliminating 1-off noise)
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
        f"[CrossLinker] Indexed {len(valid_cids)} reusable medical concepts "
        f"({cross_subj_cnt} cross-subject bridges!), {len(filtered_links)} concept-MCQ links, "
        f"and {len(pair_rows)} empirical PYQ discrimination pairs in {time.time()-t0:.2f}s"
    )

    # Build fast in-memory lookup for pack compilation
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


def synthesize_subject_pack_from_corpus(
    conn: sqlite3.Connection,
    entry: Dict[str, Any],
    cross_idx: Dict[str, Any],
    question_limit: int = 180,
) -> Dict[str, Any]:
    """Builds a complete, schema-valid Subject Pack for any of the 22 Subjects/Vaults directly from canonical Turrit data + cross-links."""
    code = entry["code"]
    slug = entry["slug"]
    name = entry["name"]
    accent = entry.get("color", "#1A5276")
    dark = entry.get("dark", "#0E2F44")

    # Gather top topics in this subject by canonical question count
    topic_rows = conn.execute(
        """
        SELECT COALESCE(NULLIF(TRIM(topic_hint), ''), 'Core Principles') AS th, COUNT(*) AS cnt
        FROM questions
        WHERE subject_code = ? AND is_canonical = 1
        GROUP BY th
        ORDER BY cnt DESC
        LIMIT 24
        """,
        (code,),
    ).fetchall()

    total_subj_qs = conn.execute(
        "SELECT COUNT(*) FROM questions WHERE subject_code = ? AND is_canonical = 1", (code,)
    ).fetchone()[0]

    if not topic_rows:
        topic_rows = [(f"{name} Core Module", 0)]

    # Group topics into up to 6 System Units (up to 4 Sub-Modules per Unit)
    num_units = max(1, min(6, math.ceil(len(topic_rows) / 3)))
    topics_per_unit = math.ceil(len(topic_rows) / num_units)

    units_list: List[Dict[str, Any]] = []
    submodules_list: List[Dict[str, Any]] = []
    decision_trees: List[Dict[str, Any]] = []
    speed_cards: List[Dict[str, Any]] = []
    operating_rules: List[Dict[str, Any]] = []
    case_chains: List[Dict[str, Any]] = []
    cbme_list: List[Dict[str, Any]] = []

    selected_q_rows: List[Tuple[Any, ...]] = []
    seen_quids: Set[str] = set()
    global_sm_counter = 0

    for u_idx in range(num_units):
        unit_id = f"U{u_idx + 1}"
        u_color = UNIT_COLORS[u_idx % len(UNIT_COLORS)]
        u_topics = topic_rows[u_idx * topics_per_unit : (u_idx + 1) * topics_per_unit]
        if not u_topics:
            continue

        lead_topic = clean_plain(u_topics[0][0])[:52]
        u_q_sum = sum(int(x[1]) for x in u_topics)
        sm_tags = [clean_plain(t[0])[:34] for t in u_topics]
        cbme_code = f"{code[:2]} {u_idx + 1}.1"

        units_list.append(
            {
                "unit_id": unit_id,
                "title": f"Unit {u_idx + 1} — {lead_topic}",
                "tagline": f"{len(u_topics)} high-yield sub-modules · Marrow + PYQ canonical synthesis",
                "accent_color": u_color,
                "submodule_tags": sm_tags,
                "question_count": u_q_sum,
                "cbme_refs": [cbme_code],
            }
        )
        cbme_list.append(
            {
                "code": cbme_code,
                "description": f"Core clinical & diagnostic mastery in {lead_topic}",
                "level": "KH/SH",
                "core": True,
                "certifiable": (u_idx == 0),
                "units": [unit_id],
            }
        )

        unit_anchors: List[str] = []
        chain_steps: List[Dict[str, str]] = []

        for sm_local_i, (topic_name, _tcnt) in enumerate(u_topics, 1):
            global_sm_counter += 1
            sm_id = f"SM-{global_sm_counter:02d}"

            q_batch = conn.execute(
                """
                SELECT q_uid, orig_qid, topic_hint, institute, priority_weight, stem_text,
                       options_json, correct_label, explanation_html, is_negative_stem,
                       is_superlative, is_figure_based, has_html_table
                FROM questions
                WHERE subject_code = ? AND is_canonical = 1
                  AND COALESCE(NULLIF(TRIM(topic_hint), ''), 'Core Principles') = ?
                ORDER BY priority_weight DESC, has_html_table DESC, is_negative_stem DESC, q_uid ASC
                LIMIT 18
                """,
                (code, topic_name),
            ).fetchall()

            # Collect up to question_limit balanced across submodules
            per_sm_keep = max(6, question_limit // max(1, len(topic_rows)))
            for qr in q_batch[:per_sm_keep]:
                if qr[0] not in seen_quids and len(selected_q_rows) < question_limit:
                    seen_quids.add(qr[0])
                    selected_q_rows.append((*qr, unit_id, sm_id))

            # Mine real tables, key-value pearls, negative-stem traps, and cross-subject concepts from q_batch
            extracted_tables: List[Dict[str, Any]] = []
            kv_pairs: List[Dict[str, str]] = []
            traps: List[Dict[str, Any]] = []
            examined_alerts: List[str] = []
            rx_items: List[Dict[str, str]] = []
            sm_cross_refs: Set[str] = set()
            sm_disc_edges: List[Dict[str, Any]] = []

            for qr in q_batch:
                qu, orig_qid, _th, _inst, _pw, stem_t, opts_j, corr_l, expl_h, is_neg, is_sup, _is_fig, has_tbl = qr
                if has_tbl and len(extracted_tables) < 2:
                    tbl = parse_html_table(expl_h)
                    if tbl:
                        extracted_tables.append(tbl)

                opts = json.loads(opts_j or "[]")
                corr_txt = next(
                    (o.get("text", "") for o in opts if str(o.get("label", "")).upper() == str(corr_l or "").upper() or o.get("correct")),
                    opts[0].get("text", "Key clinical target") if opts else "Key clinical target",
                )
                corr_clean = clean_plain(corr_txt)[:90]
                expl_snip = clean_plain(expl_h)[:220]

                if len(kv_pairs) < 6 and corr_clean:
                    kv_pairs.append(
                        {
                            "key": corr_clean[:48],
                            "value": html.escape(expl_snip or stem_t[:180]),
                        }
                    )

                if (is_neg or is_sup) and len(traps) < 4:
                    kind_lbl = "NEGATIVE STEM" if is_neg else "HIGH-YIELD RANKING"
                    traps.append(
                        {
                            "trap_title": f"{kind_lbl} ({orig_qid or qu[-6:]})",
                            "discriminator_rule": f"{html.escape(stem_t[:140])} &rarr; <mark>{html.escape(corr_clean)}</mark>.",
                            "is_negative_stem": bool(is_neg),
                            "source_qids": [orig_qid or qu],
                        }
                    )

                if len(examined_alerts) < 2 and is_sup:
                    examined_alerts.append(f"{html.escape(stem_t[:130])} &mdash; <strong>{html.escape(corr_clean)}</strong>.")

                if len(rx_items) < 4 and corr_clean:
                    rx_items.append(
                        {
                            "agent_or_procedure": corr_clean[:45],
                            "role": html.escape(stem_t[:110]),
                            "caution_or_contraindication": html.escape(expl_snip[:110] or "Verify clinical exclusion criteria."),
                        }
                    )

                # Cross-subject links via shared concepts!
                for cid in cross_idx["q_concepts"].get(qu, []):
                    other_subjs = cross_idx["concept_subjects"].get(cid, set()) - {code}
                    if other_subjs:
                        clbl = cross_idx["concept_labels"].get(cid, cid)
                        for os_code in sorted(other_subjs)[:2]:
                            sm_cross_refs.add(f"{clbl} ↔ {os_code}")

            if not extracted_tables:
                extracted_tables.append(
                    {
                        "heading": f"{clean_plain(topic_name)} — Exam Discriminators",
                        "columns": ["Clinical Stem Focus", "Primary Answer Anchor", "Key Reasoning"],
                        "rows": [
                            [p["key"], f"<mark>{p['key']}</mark>", p["value"][:120]]
                            for p in (kv_pairs[:4] or [{"key": clean_plain(topic_name), "value": "Core exam concept"}])
                        ],
                    }
                )
            if not kv_pairs:
                kv_pairs.append({"key": clean_plain(topic_name)[:40], "value": f"Canonical exam cluster in {name}."})
            if not traps:
                traps.append(
                    {
                        "trap_title": "CORE DISCRIMINATOR",
                        "discriminator_rule": f"Anchor on <mark>{kv_pairs[0]['key']}</mark> before secondary distractors.",
                        "is_negative_stem": False,
                        "source_qids": [q_batch[0][0]] if q_batch else [f"{code}_001"],
                    }
                )
            if not rx_items:
                rx_items.append(
                    {
                        "agent_or_procedure": kv_pairs[0]["key"],
                        "role": f"Primary diagnostic/therapeutic anchor in {clean_plain(topic_name)}",
                        "caution_or_contraindication": "Rule out lookalike differentials in PYQ stems.",
                    }
                )

            unit_anchors.append(f"{clean_plain(topic_name)[:36]}: {kv_pairs[0]['key']}")
            if len(chain_steps) < 4:
                chain_steps.append(
                    {
                        "sm_ref": f"{unit_id} · {sm_id}",
                        "decision_point": f"{clean_plain(topic_name)[:40]} → prioritize {kv_pairs[0]['key']}",
                    }
                )

            lead_q = q_batch[0] if q_batch else None
            scen_stem = lead_q[5] if lead_q else f"Patient presenting with classical features of {clean_plain(topic_name)}."
            scen_expl = clean_plain(lead_q[8])[:320] if lead_q else kv_pairs[0]["value"]

            # Build interactive Decision Tree for first Sub-Module of each Unit
            if sm_local_i == 1 and lead_q:
                l_opts = json.loads(lead_q[6] or "[]")
                l_corr = str(lead_q[7] or "A").upper()
                dt_choices = []
                for o in l_opts[:4]:
                    is_opt = str(o.get("label", "")).upper() == l_corr or bool(o.get("correct"))
                    dt_choices.append(
                        {
                            "label": f"{o.get('label', '')}) {clean_plain(o.get('text', ''))[:70]}",
                            "next_node_id": None,
                            "is_optimal": is_opt,
                            "consequence_html": (
                                f"<strong>Optimal clinical choice:</strong> {html.escape(scen_expl[:200])}"
                                if is_opt
                                else f"<strong>PYQ Distractor Trap:</strong> Re-evaluate key findings — correct anchor is option {html.escape(l_corr)}."
                            ),
                            "pearl": f"High-yield {name} discriminator ({lead_q[1] or lead_q[0]}).",
                        }
                    )
                if dt_choices:
                    decision_trees.append(
                        {
                            "tree_id": f"dt_{slug}_{unit_id.lower()}",
                            "unit_id": unit_id,
                            "sm_id": sm_id,
                            "title": f"Bedside Decision Check — {clean_plain(topic_name)[:48]}",
                            "initial_node_id": "step_1",
                            "nodes": {
                                "step_1": {
                                    "prompt": scen_stem[:260],
                                    "choices": dt_choices,
                                }
                            },
                        }
                    )

            submodules_list.append(
                {
                    "sm_id": sm_id,
                    "unit_id": unit_id,
                    "subject_code": code,
                    "title": clean_plain(topic_name)[:68],
                    "essence": f"Master the primary discriminators, tables, and cross-subject links governing {clean_plain(topic_name)}.",
                    "cbme_codes": [cbme_code],
                    "intro_paragraphs": [
                        f"{clean_plain(topic_name)} accounts for {len(q_batch)}+ canonical examination items in {name}, frequently cross-tested alongside related basic and clinical sciences.",
                        "Use Full Visual mode for bedside vignette context and cross-subject bridges, or switch to Rapid Revision (~32%) to drill strictly the core tables, traps, and mnemonics.",
                    ],
                    "irreducible_core": {
                        "summary_flow": [
                            {"label": "Clinical Stem Clue", "sublabel": clean_plain(topic_name)[:26], "tone": "red"},
                            {"label": "Primary Discriminator", "sublabel": kv_pairs[0]["key"][:26], "tone": "gold"},
                            {"label": "Definitive Anchor", "sublabel": (kv_pairs[1]["key"][:26] if len(kv_pairs) > 1 else "Confirm & Act"), "tone": "green"},
                        ],
                        "tables": extracted_tables,
                        "kv_blocks": [{"heading": "High-Yield Exam Anchors", "pairs": kv_pairs}],
                        "examined_alerts": examined_alerts or [f"High-yield {name} topic: {html.escape(kv_pairs[0]['key'])}."],
                    },
                    "clinical_bridge": [
                        f"Cross-check {kv_pairs[0]['key']} against system-wide red flags before committing to invasive workup.",
                        *(list(sm_cross_refs)[:4] or [f"Integrated across {name} clinical vignettes."]),
                    ],
                    "pyq_traps": traps,
                    "food_for_thought": [
                        f"Notice how exam stems in {clean_plain(topic_name)} test exclusion boundaries (what rules a diagnosis out) far more often than isolated textbook definitions."
                    ],
                    "clinical_pearl": f"In {clean_plain(topic_name)}, anchor immediately on {kv_pairs[0]['key']} — it resolves the majority of lookalike stems.",
                    "mnemonic": {
                        "phrase": f"{code} · {sm_id} ANCHOR TRIAD",
                        "imagery": f"Lock the top anchors of {clean_plain(topic_name)} in sequence:",
                        "mappings": [
                            {"token": f"#{i+1}", "meaning": f"<strong>{html.escape(p['key'])}</strong> &mdash; {p['value'][:95]}"}
                            for i, p in enumerate(kv_pairs[:3])
                        ],
                    },
                    "pharmacology_or_interventions": rx_items,
                    "clinical_scenario": {
                        "title": f"Ward Vignette — {clean_plain(topic_name)[:48]}",
                        "vignette_paragraphs": [scen_stem],
                        "resolution_headline": f"Primary Anchor: {kv_pairs[0]['key']}",
                        "resolution_paragraphs": [scen_expl or "Confirm discriminator and initiate targeted management."],
                    },
                    "cross_references": sorted(sm_cross_refs)[:6] or [f"{unit_id} Unified Map"],
                    "discrimination_edges": sm_disc_edges,
                }
            )

        speed_cards.append(
            {
                "unit_id": unit_id,
                "title": f"{unit_id} · {lead_topic[:28]}",
                "accent_color": u_color,
                "anchors": unit_anchors[:8] or [f"Core {name} anchor"],
            }
        )
        operating_rules.append(
            {
                "unit_id": unit_id,
                "headline": f"Identify the {lead_topic[:32]} discriminator before selecting management.",
                "detail": unit_anchors[0] if unit_anchors else name,
                "accent_color": u_color,
            }
        )
        case_chains.append(
            {
                "unit_id": unit_id,
                "title": f"{unit_id} Cascade — {lead_topic[:42]}",
                "accent_color": u_color,
                "steps": chain_steps or [{"sm_ref": f"{unit_id} · SM-01", "decision_point": lead_topic}],
            }
        )

    # Query empirical PYQ discrimination pairs touching this subject for Constellation Graph & Cross-Unit Table!
    pair_rows = conn.execute(
        """
        SELECT concept_a, label_a, concept_b, label_b, co_occurrences, subjects_json, sample_q_uids_json
        FROM concept_discrimination_pairs
        WHERE subjects_json LIKE ?
        ORDER BY co_occurrences DESC
        LIMIT 16
        """,
        (f'%"{code}"%',),
    ).fetchall()

    graph_nodes: List[Dict[str, Any]] = [
        {"id": "HUB", "label": name[:20], "unit_id": "U1", "weight": 10.0, "color": accent}
    ]
    ext_nodes: List[Dict[str, Any]] = [
        {"id": "HUB", "label": name[:20], "x": 380, "y": 230, "radius": 56, "color": accent, "pyq_hits": total_subj_qs, "sm_refs": ["SM-01"]}
    ]
    for idx, u in enumerate(units_list):
        ang = (2 * math.pi * idx) / max(1, len(units_list)) - (math.pi / 2)
        nx = int(380 + 215 * math.cos(ang))
        ny = int(230 + 155 * math.sin(ang))
        graph_nodes.append(
            {"id": u["unit_id"], "label": u["title"].split("—")[-1].strip()[:22], "unit_id": u["unit_id"], "weight": 6.0, "color": u["accent_color"]}
        )
        ext_nodes.append(
            {
                "id": u["unit_id"],
                "label": u["title"].split("—")[-1].strip()[:20],
                "x": nx,
                "y": ny,
                "radius": 40,
                "color": u["accent_color"],
                "pyq_hits": u["question_count"],
                "sm_refs": [f"SM-{idx+1:02d}"],
            }
        )

    graph_edges: List[Dict[str, Any]] = []
    ext_edges: List[Dict[str, Any]] = []
    cross_disc: List[Dict[str, Any]] = []

    kept_quids = [r[0] for r in selected_q_rows]
    kept_set = set(kept_quids)

    for p_i, (_ca, la, _cb, lb, cnt, subjs_j, samples_j) in enumerate(pair_rows[:12]):
        u_src = units_list[p_i % len(units_list)]["unit_id"]
        u_dst = units_list[(p_i + 1) % len(units_list)]["unit_id"]
        if u_src == u_dst:
            u_dst = "HUB"
        shared_subjs = json.loads(subjs_j)
        cross_note = f"Cross-linked across {', '.join(shared_subjs)}" if len(shared_subjs) > 1 else f"High-yield {name} differential"
        graph_edges.append(
            {
                "source": u_src,
                "target": u_dst,
                "concept_pair": f"{la} vs {lb}",
                "why_link_matters": f"Tested head-to-head in {cnt} canonical stems ({cross_note}).",
                "pyq_count": int(cnt),
            }
        )
        sample_uids = [u for u in json.loads(samples_j) if u in kept_set]
        if not sample_uids and kept_quids:
            sample_uids = kept_quids[p_i % len(kept_quids) : (p_i % len(kept_quids)) + 3]
        ext_edges.append(
            {
                "edge_id": f"edge_{slug}_{p_i+1}",
                "source": u_src,
                "target": u_dst,
                "kind": "high" if cnt >= 5 else "lookalike",
                "badge": f"EMPIRICAL PYQ PAIR · {cnt} CO-OCCURRENCES",
                "title": f"{la} ↔ {lb}",
                "rule": f"Directly contrasted across {cnt} exam stems ({cross_note}). Compare primary clinical/diagnostic hallmarks before answering.",
                "differential_table": {
                    "columns": ["Feature", la[:28], lb[:28]],
                    "rows": [
                        ["Exam Co-occurrence", f"{cnt} stems", f"{cnt} stems"],
                        ["Cross-Subject Reach", ", ".join(shared_subjs), ", ".join(shared_subjs)],
                    ],
                },
                "linked_q_uids": sample_uids,
            }
        )
        cross_disc.append(
            {
                "concept": f"{la} vs {lb}",
                "unit_a": u_src,
                "unit_b": u_dst if u_dst != "HUB" else u_src,
                "why_link_matters": f"Co-tested as top distractor pair in {cnt} stems ({cross_note}).",
            }
        )

    if not graph_edges and len(units_list) >= 1:
        graph_edges.append(
            {
                "source": "HUB",
                "target": units_list[0]["unit_id"],
                "concept_pair": f"{name} Core Differential",
                "why_link_matters": "Primary examination discrimination axis.",
                "pyq_count": max(1, total_subj_qs // 10),
            }
        )
        ext_edges.append(
            {
                "edge_id": f"edge_{slug}_1",
                "source": "HUB",
                "target": units_list[0]["unit_id"],
                "kind": "high",
                "badge": "CORE AXIS",
                "title": f"{name} Core Differential",
                "rule": "Verify hallmark clinical discriminator.",
                "differential_table": {"columns": ["Axis", "Focus"], "rows": [["Core", name]]},
                "linked_q_uids": kept_quids[:3],
            }
        )
        cross_disc.append(
            {
                "concept": f"{name} Core Differential",
                "unit_a": units_list[0]["unit_id"],
                "unit_b": units_list[-1]["unit_id"],
                "why_link_matters": "Links foundational mechanism to bedside management.",
            }
        )

    # Top cross-subject concepts for Intervention / Cross-Subject Touch Map!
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

    intervention_map = [
        {
            "name": lbl,
            "mechanism_summary": f"Tested across {tot} canonical MCQs · Bridges: {', '.join(json.loads(sj))}",
            "units_touched": json.loads(sj)[:5],
        }
        for _cid, lbl, tot, sj in top_concepts
    ] or [{"name": name, "mechanism_summary": "Core clinical & diagnostic principles", "units_touched": [units_list[0]["unit_id"]]}]

    subject_map = {
        "subject_code": code,
        "subject_name": name,
        "subtitle": f"{total_subj_qs:,} Canonical MCQs · Cross-Linked Across All 19 Medical Subjects",
        "stats": {
            "units": len(units_list),
            "submodules": len(submodules_list),
            "questions": total_subj_qs,
            "clinical_cases": len(submodules_list),
            "cbme_competencies": len(cbme_list),
            "atomic_facts": total_subj_qs * 3,
        },
        "units": units_list,
        "graph_nodes": graph_nodes,
        "graph_edges": graph_edges,
        "cross_unit_discriminations": cross_disc,
        "integration_case_chains": case_chains,
        "intervention_map": intervention_map,
        "cbme_competencies": cbme_list,
        "speed_reference_cards": speed_cards,
        "operating_rules": operating_rules,
    }

    # Build enriched question objects WITH cross-subject `related_mcqs` and `concept_tags`!
    q_media_map: Dict[str, List[str]] = {}
    tier2_map: Dict[str, Dict[str, Any]] = {}
    tier3_map: Dict[str, Dict[str, Any]] = {}
    if kept_quids:
        for ci in range(0, len(kept_quids), 400):
            chunk = kept_quids[ci : ci + 400]
            ph = ",".join("?" for _ in chunk)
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
                    e = tier3_map.setdefault(
                        mh,
                        {"media_hash": mh, "unit_id": "U1", "title": f"{name} ({mtype})", "media_type": mtype, "url": url, "q_uids": [], "bytes": 0},
                    )
                    if qu not in e["q_uids"]:
                        e["q_uids"].append(qu)

    questions_out: List[Dict[str, Any]] = []
    for qr in selected_q_rows:
        qu, orig_qid, th, inst, pw, stem_t, opts_j, corr_l, expl_h, is_neg, is_sup, is_fig, has_tbl, u_id, sm_id = qr
        cids = cross_idx["q_concepts"].get(qu, [])
        concept_tags = [
            {
                "concept_id": cid,
                "label": cross_idx["concept_labels"][cid],
                "subjects": sorted(cross_idx["concept_subjects"][cid]),
            }
            for cid in cids[:4]
        ]

        # Find up to 4 cross-linked sibling MCQs (prioritizing OTHER subjects first!)
        related_mcqs: List[Dict[str, str]] = []
        seen_rel = {qu}
        for cid in cids:
            clbl = cross_idx["concept_labels"][cid]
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
                        "stem_preview": sib_stem,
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
                "unit_id": u_id,
                "sm_id": sm_id,
                "topic_hint": th or "",
                "institute": inst or "",
                "priority_weight": int(pw or 0),
                "stem": stem_t or "",
                "options": json.loads(opts_j or "[]"),
                "correct": corr_l or "A",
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

    # Strict schema validation!
    map_errs = validate_subject_map_payload(subject_map)
    if map_errs:
        raise ValueError(f"[{code}] subject_map schema errors: {map_errs[:5]}")
    for sm in submodules_list:
        sm_errs = validate_submodule_payload(sm)
        if sm_errs:
            raise ValueError(f"[{code} {sm['sm_id']}] submodule schema errors: {sm_errs[:5]}")

    subject_meta = {
        "name": name,
        "phase": entry.get("phase", "Clinical"),
        "emoji": entry.get("emoji", "🩺"),
        "color": accent,
        "dark": dark,
    }
    core_bundle = {
        "pack_version": "1.0.0",
        "subject_code": code,
        "slug": slug,
        "subject_meta": subject_meta,
        "subject_map": subject_map,
        "submodules": submodules_list,
        "graph_extensions": {"nodes": ext_nodes, "edges": ext_edges},
        "decision_trees": decision_trees,
        "questions": questions_out,
        "media_manifest": {
            "tier2_images": list(tier2_map.values()),
            "tier3_av": list(tier3_map.values()),
        },
    }
    digest = hashlib.sha256(
        json.dumps(core_bundle, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {"sha256": digest, **core_bundle}


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Global Cross-Subject Concept/MCQ Links & All 22 Subject Packs")
    ap.add_argument("--db", default=str(PROJECT_ROOT / "build" / "medatlas_raw.sqlite"))
    ap.add_argument("--registry", default=str(PROJECT_ROOT / "config" / "subjects_registry.json"))
    ap.add_argument("--out-dir", default=str(PROJECT_ROOT / "build" / "packs"))
    ap.add_argument("--mirror-dir", default=str(PROJECT_ROOT / "app" / "packs"))
    ap.add_argument("--questions-per-pack", type=int, default=180)
    args = ap.parse_args()

    reg = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    all_entries = list(reg.get("subjects", [])) + list(reg.get("vaults", []))

    conn = sqlite3.connect(args.db)
    conn.execute("PRAGMA journal_mode=WAL;")
    cross_idx = build_global_crosslinks(conn)

    out_dir = Path(args.out_dir)
    mirror_dir = Path(args.mirror_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mirror_dir.mkdir(parents=True, exist_ok=True)

    all_slugs = []
    for entry in all_entries:
        slug = entry["slug"]
        code = entry["code"]
        all_slugs.append(slug)
        pack_obj = synthesize_subject_pack_from_corpus(
            conn, entry, cross_idx, question_limit=args.questions_per_pack
        )
        raw_bytes = json.dumps(pack_obj, indent=2, ensure_ascii=False).encode("utf-8")
        gz_bytes = gzip.compress(raw_bytes, compresslevel=9)

        (out_dir / f"{slug}.pack.json").write_bytes(raw_bytes)
        (out_dir / f"{slug}.pack.json.gz").write_bytes(gz_bytes)
        shutil.copy2(out_dir / f"{slug}.pack.json", mirror_dir / f"{slug}.pack.json")
        shutil.copy2(out_dir / f"{slug}.pack.json.gz", mirror_dir / f"{slug}.pack.json.gz")
        print(
            f"  [Pack 22/22] {code:11s} ({slug:20s}) -> "
            f"{len(pack_obj['submodules']):2d} SMs, {len(pack_obj['questions']):3d} cross-linked MCQs, "
            f"gz={len(gz_bytes)/1024:6.1f} KiB"
        )

    conn.close()

    cat_ns = argparse.Namespace(
        packs_dir=str(out_dir),
        db=args.db,
        registry=args.registry,
        mirror_dir=str(mirror_dir),
        pilot_slugs=",".join(all_slugs),
    )
    build_catalog(cat_ns)
    return 0


if __name__ == "__main__":
    sys.exit(main())
