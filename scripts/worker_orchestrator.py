#!/usr/bin/env python3
"""
MedAtlas Multi-Model Worker Orchestrator & Offline Pack Compiler (worker_orchestrator.py)
=========================================================================================
Orchestrates bulk heavy-lifting across non-frontier worker models:
  - Tier 1 (`flash-3.8`): Topic clustering, CBME code tagging, Negative-Stem/Trap audit, HTML table repair
  - Tier 2 (`gpt-oss-120b`): Full Sub-Module (`SM-XX`) synthesis into strict JSON (`submodule_output.schema.json`)
  - Tier 3 (`gemini-neon-hydrogen`): Subject Unified Map, SVG Constellation Graph, Discrimination Matrix & Case Chains

Also includes a zero-LLM deterministic compiler (`compile-pack`, `build-catalog`, `compile-sample`) that
validates outputs with a pure-stdlib JSON Schema Draft 2020-12 validator and compiles:
  1. Offline-installable `{slug}.pack.json` + `{slug}.pack.json.gz` + `catalog.json`
  2. Standalone `*_Visual.html` (100% editorial depth, `.visual-only` & `.q.noimg` markers)
  3. Standalone `*_RAPID.html` (~32% exam-sprint revision density — strips `.visual-only` blocks)
  4. Standalone `*_Unified_Map.html` (Dark `#0a0a14` command map + cross-unit discriminations)
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import os
import re
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = PROJECT_ROOT / "schemas"
CONFIG_DIR = PROJECT_ROOT / "config"
PROMPTS_DIR = PROJECT_ROOT / "prompts"

FENCE_RE = re.compile(r"^\s*```(?:json)?\s*([\s\S]*?)\s*```\s*$", re.I)

TIER1_PROCESSED_ITEMS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["processed_items"],
    "properties": {
        "processed_items": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "q_uid",
                    "unit_slug",
                    "submodule_cluster",
                    "cbme_codes",
                    "bloom_level",
                    "trap_type",
                    "discrimination_pair",
                    "repaired_explanation_html",
                ],
                "properties": {
                    "q_uid": {"type": "string", "minLength": 1},
                    "unit_slug": {"type": "string", "minLength": 1},
                    "submodule_cluster": {"type": "string", "minLength": 1},
                    "cbme_codes": {"type": "array", "items": {"type": "string"}},
                    "bloom_level": {
                        "type": "string",
                        "enum": [
                            "Recall",
                            "Discrimination",
                            "Clinical_Application",
                            "Cascade_Integration",
                        ],
                    },
                    "trap_type": {
                        "type": "string",
                        "enum": [
                            "NONE",
                            "NEGATIVE_STEM",
                            "SUPERLATIVE_RANKING",
                            "LOOKALIKE_SYNDROME",
                            "SEQUENCE_ORDERING",
                        ],
                    },
                    "discrimination_pair": {
                        "type": "object",
                        "required": ["concept_a", "concept_b", "one_line_rule"],
                        "properties": {
                            "concept_a": {"type": "string"},
                            "concept_b": {"type": "string"},
                            "one_line_rule": {"type": "string"},
                        },
                    },
                    "repaired_explanation_html": {"type": ["string", "null"]},
                },
            },
        }
    },
}


# ── Pure-Stdlib JSON Schema Draft 2020-12 Validator ───────────────────────────

def _check_type(val: Any, expected: Any) -> bool:
    types = expected if isinstance(expected, list) else [expected]
    for t in types:
        if t == "object" and isinstance(val, dict):
            return True
        if t == "array" and isinstance(val, list):
            return True
        if t == "string" and isinstance(val, str):
            return True
        if t == "integer" and isinstance(val, int) and not isinstance(val, bool):
            return True
        if t == "number" and isinstance(val, (int, float)) and not isinstance(val, bool):
            return True
        if t == "boolean" and isinstance(val, bool):
            return True
        if t == "null" and val is None:
            return True
    return False


def validate_json_schema(instance: Any, schema: Dict[str, Any], path: str = "$") -> List[str]:
    """Pure-stdlib recursive JSON Schema Draft 2020-12 validator."""
    errors: List[str] = []

    if "type" in schema and not _check_type(instance, schema["type"]):
        errors.append(f"{path}: expected type {schema['type']}, got {type(instance).__name__}")
        return errors

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value {instance!r} not in enum {schema['enum']}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < int(schema["minLength"]):
            errors.append(f"{path}: string length {len(instance)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > int(schema["maxLength"]):
            errors.append(f"{path}: string length {len(instance)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: string {instance!r} does not match pattern {schema['pattern']!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")

    if isinstance(instance, dict):
        for req_key in schema.get("required", []):
            if req_key not in instance:
                errors.append(f"{path}: missing required key '{req_key}'")
        props = schema.get("properties", {})
        for k, subschema in props.items():
            if k in instance:
                errors.extend(validate_json_schema(instance[k], subschema, f"{path}.{k}"))
        if schema.get("additionalProperties") is False:
            extra = set(instance.keys()) - set(props.keys())
            if extra:
                errors.append(f"{path}: unexpected additional properties {sorted(extra)}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < int(schema["minItems"]):
            errors.append(f"{path}: array length {len(instance)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > int(schema["maxItems"]):
            errors.append(f"{path}: array length {len(instance)} > maxItems {schema['maxItems']}")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, elem in enumerate(instance):
                errors.extend(validate_json_schema(elem, item_schema, f"{path}[{idx}]"))

    return errors


_SCHEMA_CACHE: Dict[str, Dict[str, Any]] = {}


def _load_schema(name: str) -> Dict[str, Any]:
    if name not in _SCHEMA_CACHE:
        _SCHEMA_CACHE[name] = json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))
    return _SCHEMA_CACHE[name]


def validate_submodule_payload(data: Any) -> List[str]:
    return validate_json_schema(data, _load_schema("submodule_output.schema.json"))


def validate_subject_map_payload(data: Any) -> List[str]:
    return validate_json_schema(data, _load_schema("subject_map_output.schema.json"))


def validate_tier1_payload(data: Any) -> List[str]:
    return validate_json_schema(data, TIER1_PROCESSED_ITEMS_SCHEMA)


def validate_payload_for_tier(tier: str, data: Any) -> List[str]:
    if tier == "flash-3.8":
        return validate_tier1_payload(data)
    if tier == "gpt-oss-120b":
        return validate_submodule_payload(data)
    if tier == "gemini-neon-hydrogen":
        return validate_subject_map_payload(data)
    return []


# ── Endpoint Normalization, Fence Stripping & Retry/Repair Client ─────────────

def normalize_chat_endpoint(endpoint: str) -> str:
    url = (endpoint or "").strip().rstrip("/")
    if not url:
        return "http://127.0.0.1:8000/v1/chat/completions"
    if url.endswith("/chat/completions"):
        return url
    if url.endswith("/v1"):
        return f"{url}/chat/completions"
    return f"{url}/v1/chat/completions"


def strip_markdown_fences(content: str) -> str:
    txt = (content or "").strip()
    m = FENCE_RE.match(txt)
    if m:
        return m.group(1).strip()
    # Fallback: strip leading/trailing fence lines if extra prose leaked
    if "```" in txt:
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.I | re.M)
        txt = re.sub(r"\s*```\s*$", "", txt, flags=re.M).strip()
    if not txt.startswith("{") and "{" in txt and "}" in txt:
        txt = txt[txt.find("{") : txt.rfind("}") + 1]
    return txt


def call_openai_compatible_worker(
    endpoint: str,
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_payload: str,
    temperature: float = 0.2,
    timeout_sec: int = 180,
    max_retries: int = 3,
    retry_delay: float = 1.5,
    extra_messages: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """OpenAI-compatible chat/completions caller with backoff retries and fence stripping."""
    target_url = normalize_chat_endpoint(endpoint)
    messages: List[Dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_payload},
    ]
    if extra_messages:
        messages.extend(extra_messages)

    body = json.dumps(
        {
            "model": model_name,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": messages,
        }
    ).encode("utf-8")

    last_exc: Optional[Exception] = None
    for attempt in range(max(1, max_retries)):
        req = urllib.request.Request(
            target_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            content = raw["choices"][0]["message"]["content"]
            return json.loads(strip_markdown_fences(content))
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt + 1 >= max_retries:
                raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError) as exc:
            last_exc = exc
            if attempt + 1 >= max_retries:
                raise
        time.sleep(retry_delay * (2**attempt))

    if last_exc:
        raise last_exc
    raise RuntimeError("Unexpected worker invocation state")


# ── Deterministic HTML Compilers (Visual, RAPID, Unified Map) ─────────────────

def render_unit_module_html(
    unit_meta: Dict[str, Any],
    submodules: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
    css_text: str,
    rapid_mode: bool = False,
) -> str:
    """Deterministically compiles validated Sub-Module JSON into Visual.html or RAPID.html."""
    accent = unit_meta.get("color", "#1A5276")
    dark = unit_meta.get("dark", "#0E2F44")
    subj_name = html.escape(unit_meta.get("subject_name", "Medical Atlas"))
    unit_title = html.escape(unit_meta.get("unit_title", "System Module"))
    mode_badge = "RAPID REVISION" if rapid_mode else "FULL VISUAL MODULE"
    title_suffix = " — Rapid Revision" if rapid_mode else ""

    nav_links = []
    sections_html = []

    for sm in submodules:
        sm_id = html.escape(sm["sm_id"])
        anchor = sm_id.lower().replace("-", "")
        sm_title = html.escape(sm["title"])
        nav_links.append(
            f'<a href="#{anchor}"><span class="sm-num">{sm_id}</span><span>{sm_title}</span></a>'
        )

        # Flow chain
        flow_items = []
        for step in sm["irreducible_core"].get("summary_flow", []):
            tone = step.get("tone", "default")
            cls = "flow-step" if tone == "default" else f"flow-step {html.escape(tone)}"
            sub = f"<br><small>{html.escape(step['sublabel'])}</small>" if step.get("sublabel") else ""
            flow_items.append(f'<div class="{cls}">{html.escape(step["label"])}{sub}</div>')
        flow_html = (
            '<div class="flow">' + '<div class="flow-arrow">&rarr;</div>'.join(flow_items) + "</div>"
            if flow_items
            else ""
        )

        # Tables
        tables_html = []
        for tbl in sm["irreducible_core"].get("tables", []):
            ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in tbl.get("columns", []))
            trs = []
            for row in tbl.get("rows", []):
                tds = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row)
                trs.append(f"<tr>{tds}</tr>")
            tables_html.append(
                f'<h4>{html.escape(str(tbl.get("heading", "")))}</h4>'
                f'<table><thead><tr>{ths}</tr></thead><tbody>{"".join(trs)}</tbody></table>'
            )

        # KV blocks
        kvs_html = []
        for kvb in sm["irreducible_core"].get("kv_blocks", []):
            pairs = "".join(
                f'<div class="k">{html.escape(str(p["key"]))}</div><div>{html.escape(str(p["value"]))}</div>'
                for p in kvb.get("pairs", [])
            )
            kvs_html.append(f'<h4>{html.escape(str(kvb.get("heading", "")))}</h4><div class="kv">{pairs}</div>')

        alerts_html = "".join(
            f'<div class="legacy">EXAMINED POINT &mdash; {html.escape(str(a))}</div>'
            for a in sm["irreducible_core"].get("examined_alerts", [])
        )

        intro_html = ""
        if not rapid_mode and sm.get("intro_paragraphs"):
            ps = "".join(f"<p>{html.escape(str(p))}</p>" for p in sm["intro_paragraphs"])
            intro_html = f'<div class="sm-intro visual-only">{ps}</div>'

        bridge_html = ""
        if not rapid_mode and sm.get("clinical_bridge"):
            lis = "".join(f"<li>{html.escape(str(b))}</li>" for b in sm["clinical_bridge"])
            bridge_html = (
                '<div class="box bridge visual-only"><div class="box-header">&#127973; The Clinical Bridge</div>'
                f'<div class="box-body"><ul>{lis}</ul></div></div>'
            )

        rx_rows = sm.get("pharmacology_or_interventions", [])
        rx_html = ""
        if rx_rows:
            rtrs = "".join(
                f'<tr><td><strong>{html.escape(str(r["agent_or_procedure"]))}</strong></td>'
                f'<td>{html.escape(str(r["role"]))}</td><td>{html.escape(str(r["caution_or_contraindication"]))}</td></tr>'
                for r in rx_rows
            )
            rx_html = (
                '<div class="box rx"><div class="box-header">&#128138; Interventions &amp; Pharmacology</div>'
                '<div class="box-body"><table><thead><tr><th>Agent / Intervention</th><th>Clinical Role</th>'
                f'<th>Caution / Contraindication</th></tr></thead><tbody>{rtrs}</tbody></table></div></div>'
            )

        traps_p = "".join(
            f'<p><strong>{html.escape(str(t["trap_title"]))}</strong> &mdash; {html.escape(str(t["discriminator_rule"]))}</p>'
            for t in sm.get("pyq_traps", [])
        )
        traps_html = (
            f'<div class="box pyq"><div class="box-header">&#9888; {"Traps" if rapid_mode else "The PYQ Trap"}</div>'
            f'<div class="box-body">{traps_p}</div></div>'
            if traps_p
            else ""
        )

        food_html = ""
        if not rapid_mode and sm.get("food_for_thought"):
            fps = "".join(f"<p>{html.escape(str(fp))}</p>" for fp in sm["food_for_thought"])
            food_html = (
                '<div class="box food visual-only"><div class="box-header">&#128161; First-Principles Insight</div>'
                f'<div class="box-body">{fps}</div></div>'
            )

        pearl_html = (
            '<div class="box pearl"><div class="box-header">&#128142; Clinical Pearl</div>'
            f'<div class="box-body"><p>{html.escape(str(sm.get("clinical_pearl", "")))}</p></div></div>'
        )

        mn = sm.get("mnemonic", {})
        mn_kv = "".join(
            f'<div class="k">{html.escape(str(m["token"]))}</div><div>{html.escape(str(m["meaning"]))}</div>'
            for m in mn.get("mappings", [])
        )
        mnemonic_html = (
            '<div class="box mnemonic"><div class="box-header">&#129504; Mnemonic</div>'
            f'<div class="box-body"><p><strong>&ldquo;{html.escape(str(mn.get("phrase", "")))}&rdquo;</strong></p>'
            f'<p>{html.escape(str(mn.get("imagery", "")))}</p><div class="kv">{mn_kv}</div></div></div>'
        )

        scen_html = ""
        if not rapid_mode and sm.get("clinical_scenario"):
            sc = sm["clinical_scenario"]
            vps = "".join(f"<p>{html.escape(str(vp))}</p>" for vp in sc.get("vignette_paragraphs", []))
            rps = "".join(f"<p>{html.escape(str(rp))}</p>" for rp in sc.get("resolution_paragraphs", []))
            scen_html = (
                f'<div class="scenario visual-only"><div class="scenario-badge">&#127973; Clinical Scenario &mdash; {sm_id}</div>'
                f'<h3>{html.escape(str(sc.get("title", "")))}</h3>{vps}'
                f'<div class="answer"><p><strong>{html.escape(str(sc.get("resolution_headline", "")))}</strong></p>{rps}</div></div>'
            )

        xref_html = ""
        if not rapid_mode and sm.get("cross_references"):
            xref_items = " &middot; ".join(html.escape(str(x)) for x in sm["cross_references"])
            xref_html = f'<div class="xref visual-only">CROSS-REFERENCE &rarr; {xref_items}</div>'

        sections_html.append(
            f'<section class="sm-section" id="{anchor}">'
            f'<div class="sm-header"><div class="sm-num-big">{sm_id}</div><div class="sm-title">{sm_title}</div></div>'
            f'<div class="sm-essence">{html.escape(sm.get("essence", ""))}</div>'
            f"{intro_html}"
            f'<div class="box core"><div class="box-header">&#128300; {"Core" if rapid_mode else "The Irreducible Core"}</div>'
            f'<div class="box-body">{flow_html}{"".join(tables_html)}{"".join(kvs_html)}{alerts_html}</div></div>'
            f"{rx_html}{bridge_html}{traps_html}{food_html}{pearl_html}{mnemonic_html}{scen_html}{xref_html}"
            f"</section>"
        )

    # Self-test bank (Visual mode)
    quiz_section = ""
    if not rapid_mode and questions:
        nav_links.append('<div class="navsec">Assessment</div><a href="#selftest"><span class="sm-num">TEST</span><span>Self-Test Bank</span></a>')
        q_cards = []
        for idx, q in enumerate(questions, 1):
            key = (q.get("correct") or "a").lower()
            opts_li = "".join(
                f'<li data-l="{o["label"].lower()}"><span class="lt">{o["label"].lower()})</span>{html.escape(o["text"])}</li>'
                for o in q.get("options", [])
            )
            flags = q.get("flags") or {}
            tags = [f'<span class="tag">{html.escape(q.get("topic_hint", subj_name))}</span>']
            if flags.get("negative_stem"):
                tags.append('<span class="tag" style="background:#FDEDEC;border-color:#922B21;color:#922B21">DISCRIMINATION</span>')
            if flags.get("superlative"):
                tags.append('<span class="tag" style="background:#FEF9E7;border-color:#D4AC0D;color:#7D6608">HIGH-YIELD</span>')
            has_img = bool(flags.get("has_image") or flags.get("figure_based") or q.get("media_hashes"))
            q_cls = "q noimg" if has_img else "q"
            q_cards.append(
                f'<div class="{q_cls}" data-key="{key}">'
                f'<div class="q-top"><div class="q-n">Q{idx}</div><div class="q-stem">{html.escape(q["stem"])}</div></div>'
                f'<div class="q-tags">{"".join(tags)}</div>'
                f'<ul class="q-opts">{opts_li}</ul>'
                f'<div class="q-ans"><b>Answer: {key.upper()}</b><div class="expl">{q.get("explanation_html", "")}</div></div>'
                f"</div>"
            )
        quiz_section = (
            f'<section class="sm-section visual-only" id="selftest" style="border-bottom:none">'
            f'<div class="quiz-wrap"><div class="quiz-head"><h2>&#128221; Self-Test Bank &mdash; {len(questions)} questions</h2>'
            f"<p>Curated canonical items (Marrow Tier-1 weighted, watermark-sanitized). Click an option to test recall.</p></div>"
            f'<div class="quiz-bar"><button id="qreveal">Reveal all answers</button><button id="qhide">Hide answers</button>'
            f'<button id="qreset">Reset</button><span class="quiz-score" id="qscore">Not started</span></div>'
            f'{"".join(q_cards)}</div></section>'
        )

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{subj_name} &middot; {unit_title}{title_suffix}</title>
<style>
:root {{
  --subject-color: {accent};
  --subject-dark: {dark};
}}
{css_text}
</style></head><body class="study-surface">
<aside id="sidebar">
  <div class="subject-title"><span>{subj_name} &middot; {mode_badge}</span><strong>{unit_title}{title_suffix}</strong></div>
  <nav><div class="navsec">Sub-Modules</div>{"".join(nav_links)}</nav>
</aside>
<main>
  <div class="hero">
    <div class="badge">{subj_name} &nbsp;&middot;&nbsp; {mode_badge}</div>
    <div class="hero-emoji">{unit_meta.get("emoji", "🩺")}</div>
    <h1>{unit_title}{title_suffix}</h1>
    <div class="mech">"{html.escape(unit_meta.get("tagline", "High-yield clinical mastery"))}"</div>
    <p>{html.escape(unit_meta.get("summary", ""))}</p>
    <div class="meta"><span>{mode_badge}</span><span>{len(submodules)} sub-modules</span><span>{len(questions)} canonical Qs</span><span>Offline-Ready</span></div>
  </div>
  <div class="wrap">
    {"".join(sections_html)}
    {quiz_section}
  </div>
</main>
<a href="#" class="toplink" title="Back to top">&uarr;</a>
<script>
const sections=document.querySelectorAll('.sm-section');
const links=document.querySelectorAll('#sidebar nav a');
const obs=new IntersectionObserver(e=>{{e.forEach(el=>{{if(el.isIntersecting){{
 links.forEach(l=>l.classList.remove('active'));
 const lk=document.querySelector('#sidebar nav a[href="#'+el.target.id+'"]');
 if(lk)lk.classList.add('active');}}}});}},{{threshold:.2,rootMargin:'-10% 0px -60% 0px'}});
sections.forEach(s=>obs.observe(s));
(function(){{
 var st={{n:0,ok:0}};
 function upd(){{var e=document.getElementById('qscore');if(e)e.textContent=st.n?('Answered '+st.n+'  ·  Correct '+st.ok+'  ·  '+Math.round(st.ok/st.n*100)+'%'):'Not started';}}
 document.querySelectorAll('.q').forEach(function(q){{
  var key=q.dataset.key, done=false;
  q.querySelectorAll('.q-opts li').forEach(function(li){{
   li.addEventListener('click',function(){{
    if(done)return; done=true; st.n++;
    var pick=li.dataset.l;
    if(pick===key)st.ok++;
    q.querySelectorAll('.q-opts li').forEach(function(x){{
     if(x.dataset.l===key)x.classList.add('correct');
     else if(x===li)x.classList.add('wrong');
    }});
    q.querySelector('.q-ans').classList.add('show'); upd();
   }});
  }});
 }});
 var rv=document.getElementById('qreveal');
 if(rv)rv.addEventListener('click',function(){{
  document.querySelectorAll('.q').forEach(function(q){{
   var key=q.dataset.key;
   q.querySelectorAll('.q-opts li').forEach(function(x){{if(x.dataset.l===key)x.classList.add('correct');}});
   q.querySelector('.q-ans').classList.add('show');
  }});
 }});
 var hd=document.getElementById('qhide');
 if(hd)hd.addEventListener('click',function(){{
  document.querySelectorAll('.q-ans').forEach(function(a){{a.classList.remove('show');}});
  document.querySelectorAll('.q-opts li').forEach(function(x){{x.classList.remove('correct','wrong');}});
 }});
 var rs=document.getElementById('qreset');
 if(rs)rs.addEventListener('click',function(){{location.reload();}});
 upd();
}})();
</script>
</body></html>"""


def render_unified_map_html(
    subject_map: Dict[str, Any],
    subject_meta: Dict[str, Any],
    css_text: str,
) -> str:
    """Deterministically compiles Subject Map JSON into a Dark Unified Map HTML file."""
    accent = subject_meta.get("color", "#1A5276")
    dark = subject_meta.get("dark", "#0E2F44")
    subj_name = html.escape(subject_map.get("subject_name") or subject_meta.get("name", "Subject"))
    subtitle = html.escape(subject_map.get("subtitle", ""))
    stats = subject_map.get("stats", {})

    ucards = []
    for u in subject_map.get("units", []):
        tags = "".join(f"<span>{html.escape(t)}</span>" for t in u.get("submodule_tags", []))
        cbmes = ", ".join(u.get("cbme_refs", []))
        ucards.append(
            f'<div class="ucard" style="border-top-color:{html.escape(u.get("accent_color", accent))}">'
            f'<h3>{html.escape(u["unit_id"])} &mdash; {html.escape(u["title"])}</h3>'
            f'<div class="mech">&ldquo;{html.escape(u["tagline"])}&rdquo;</div>'
            f'<div class="tags">{tags}</div>'
            f'<div class="meta"><span>{u["question_count"]} Qs</span><span>{html.escape(cbmes)}</span></div>'
            f"</div>"
        )

    disc_rows = "".join(
        f'<tr><td><strong>{html.escape(str(d["concept"]))}</strong></td>'
        f'<td><span class="pill" style="background:{accent}">{html.escape(str(d["unit_a"]))}</span></td>'
        f'<td><span class="pill" style="background:{dark}">{html.escape(str(d["unit_b"]))}</span></td>'
        f'<td>{html.escape(str(d["why_link_matters"]))}</td></tr>'
        for d in subject_map.get("cross_unit_discriminations", [])
    )

    chains = []
    for ch in subject_map.get("integration_case_chains", []):
        steps = "".join(
            f'<div class="step"><b>{html.escape(str(s["sm_ref"]))}</b>{html.escape(str(s["decision_point"]))}</div>'
            for s in ch.get("steps", [])
        )
        chains.append(
            f'<div class="chain" style="border-left-color:{html.escape(str(ch.get("accent_color", accent)))}">'
            f'<h4>{html.escape(str(ch["unit_id"]))}: {html.escape(str(ch["title"]))}</h4>'
            f'<div class="steps">{steps}</div></div>'
        )

    rx_cards = "".join(
        f'<div class="rxc"><h4>{html.escape(str(r["name"]))}</h4><p>{html.escape(str(r["mechanism_summary"]))}</p>'
        f'<div class="touch">{"".join(f"<span class=pill style=background:{accent}>{html.escape(str(ut))}</span>" for ut in r.get("units_touched", []))}</div></div>'
        for r in subject_map.get("intervention_map", [])
    )

    speed_cards = "".join(
        f'<div class="spc" style="border-top-color:{html.escape(str(sp.get("accent_color", accent)))}">'
        f'<h4>{html.escape(str(sp["unit_id"]))} &mdash; {html.escape(str(sp["title"]))}</h4>'
        f'<ol>{"".join(f"<li>{html.escape(str(a))}</li>" for a in sp.get("anchors", []))}</ol></div>'
        for sp in subject_map.get("speed_reference_cards", [])
    )

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{subj_name} &middot; Subject Unified Map</title>
<style>
:root {{
  --subject-color: {accent};
  --subject-dark: {dark};
}}
{css_text}
</style></head><body class="map-surface">
<div class="map-hero"><div class="map-wrap">
  <div class="badge" style="display:inline-block;font-family:var(--mono);font-size:11px;letter-spacing:.2em;text-transform:uppercase;background:rgba(255,255,255,.1);padding:6px 14px;border-radius:3px;margin-bottom:18px">Subject Unified Map &middot; System Units</div>
  <h1>{subj_name}</h1>
  <p style="font-size:17px;color:#c3ccd8;max-width:82ch">{subtitle}</p>
  <div class="stats">
    <div><b>{stats.get("units", 0)}</b><span>System Units</span></div>
    <div><b>{stats.get("submodules", 0)}</b><span>Sub-Modules</span></div>
    <div><b>{stats.get("questions", 0)}</b><span>Canonical Qs</span></div>
    <div><b>{stats.get("clinical_cases", 0)}</b><span>Clinical Cases</span></div>
    <div><b>{stats.get("cbme_competencies", 0)}</b><span>CBME Codes</span></div>
    <div><b>{stats.get("atomic_facts", 0)}</b><span>Atomic Facts</span></div>
  </div>
</div></div>
<section class="map-sec"><div class="map-wrap"><h2>System Units</h2><div class="grid">{"".join(ucards)}</div></div></section>
<section class="map-sec"><div class="map-wrap"><h2>Cross-Unit Discriminations</h2>
  <table><thead><tr><th>Concept</th><th>Unit A</th><th>Unit B</th><th>Why Link Matters</th></tr></thead><tbody>{disc_rows}</tbody></table>
</div></section>
<section class="map-sec"><div class="map-wrap"><h2>Integration Case Chains</h2>{"".join(chains)}</div></section>
<section class="map-sec"><div class="map-wrap"><h2>Intervention Touch Matrix</h2><div class="rx">{rx_cards}</div></div></section>
<section class="map-sec"><div class="map-wrap"><h2>30-Second Speed Reference</h2><div class="speed">{speed_cards}</div></div></section>
</body></html>"""


# ── Worker Queue Dispatcher (Concurrent, Retry/Backoff, Schema-Repair) ────────

def _ensure_worker_jobs_columns(conn: sqlite3.Connection) -> None:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(worker_jobs)").fetchall()}
    if "attempts" not in cols:
        conn.execute("ALTER TABLE worker_jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0")
    if "last_error" not in cols:
        conn.execute("ALTER TABLE worker_jobs ADD COLUMN last_error TEXT")
    conn.commit()


def _load_tier1_context(out_root: Path, subj: str, unit_slug: str) -> Dict[str, Any]:
    """Loads any completed Tier-1 (flash-3.8) output for this subject/unit to enrich Tier-2."""
    subj_dir = out_root / subj
    if not subj_dir.exists():
        return {}
    repaired: Dict[str, Dict[str, Any]] = {}
    for fp in sorted(subj_dir.glob(f"flash-3.8__{subj}__{unit_slug}__*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            for it in data.get("processed_items", []):
                if isinstance(it, dict) and it.get("q_uid"):
                    repaired[it["q_uid"]] = it
        except Exception:
            continue
    return repaired


def _build_job_user_payload(
    tier: str,
    subj: str,
    unit_slug: str,
    batch_path: Path,
    out_root: Path,
    unit_index: int,
    batch_num: int,
) -> str:
    raw_payload = batch_path.read_text(encoding="utf-8")
    if tier == "gpt-oss-120b":
        tier1_map = _load_tier1_context(out_root, subj, unit_slug)
        enriched_lines: List[str] = []
        for line in raw_payload.splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            t1 = tier1_map.get(item.get("q_uid", ""))
            if t1:
                if t1.get("repaired_explanation_html"):
                    item["explanation_html"] = t1["repaired_explanation_html"]
                if t1.get("cbme_codes"):
                    item["cbme_codes"] = t1["cbme_codes"]
                if t1.get("discrimination_pair"):
                    item["discrimination_pair"] = t1["discrimination_pair"]
            enriched_lines.append(json.dumps(item, ensure_ascii=False))
        header = {
            "job_header": {
                "subject_code": subj,
                "unit_id": f"U{max(1, unit_index)}",
                "sm_id": f"SM-{max(1, min(99, batch_num)):02d}",
                "unit_slug": unit_slug,
            }
        }
        return json.dumps(header, ensure_ascii=False) + "\n" + "\n".join(enriched_lines)

    if tier == "gemini-neon-hydrogen":
        subj_dir = out_root / subj
        sm_summaries: List[Dict[str, Any]] = []
        if subj_dir.exists():
            for fp in sorted(subj_dir.glob(f"gpt-oss-120b__{subj}__*.json")):
                try:
                    sm = json.loads(fp.read_text(encoding="utf-8"))
                    sm_summaries.append(
                        {
                            "unit_id": sm.get("unit_id"),
                            "sm_id": sm.get("sm_id"),
                            "title": sm.get("title"),
                            "essence": sm.get("essence"),
                            "cbme_codes": sm.get("cbme_codes", []),
                            "discrimination_edges": sm.get("discrimination_edges", []),
                        }
                    )
                except Exception:
                    continue
        if sm_summaries:
            return json.dumps(
                {"subject_code": subj, "submodules_summary": sm_summaries},
                ensure_ascii=False,
            ) + "\n" + raw_payload
    return raw_payload


def _execute_single_job(
    job: Tuple[str, str, str, str, str, int, int],
    endpoint: str,
    api_key: str,
    model_override: str,
    sys_prompt: str,
    out_root: Path,
    unit_index: int,
    max_retries: int,
    retry_delay: float,
    repair_attempts: int,
) -> Tuple[str, str, Optional[str], Optional[str]]:
    job_id, tier, subj, unit_slug, batch_path, _, _ = job
    out_file = out_root / subj / f"{job_id.replace('::', '__')}.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)

    # Resume check: reuse existing schema-valid output file
    if out_file.exists():
        try:
            existing_json = json.loads(out_file.read_text(encoding="utf-8"))
            if not validate_payload_for_tier(tier, existing_json):
                return (job_id, "DONE", str(out_file), None)
        except Exception:
            pass

    bnum_m = re.search(r"b(\d+)$", job_id)
    batch_num = int(bnum_m.group(1)) if bnum_m else 1
    user_payload = _build_job_user_payload(
        tier, subj, unit_slug, Path(batch_path), out_root, unit_index, batch_num
    )

    model_name = model_override or tier
    res = call_openai_compatible_worker(
        endpoint=endpoint,
        api_key=api_key,
        model_name=model_name,
        system_prompt=sys_prompt,
        user_payload=user_payload,
        max_retries=max_retries,
        retry_delay=retry_delay,
    )
    errs = validate_payload_for_tier(tier, res)

    # Schema-repair prompt loop
    repair_round = 0
    while errs and repair_round < repair_attempts:
        repair_round += 1
        repair_prompt = (
            "Your previous JSON output failed strict schema validation with these errors:\n"
            + "\n".join(f"- {e}" for e in errs[:20])
            + "\n\nFix ALL errors and return ONLY the complete valid JSON object."
        )
        res = call_openai_compatible_worker(
            endpoint=endpoint,
            api_key=api_key,
            model_name=model_name,
            system_prompt=sys_prompt,
            user_payload=user_payload,
            max_retries=max_retries,
            retry_delay=retry_delay,
            extra_messages=[
                {"role": "assistant", "content": json.dumps(res, ensure_ascii=False)},
                {"role": "user", "content": repair_prompt},
            ],
        )
        errs = validate_payload_for_tier(tier, res)

    if errs:
        raise ValueError(f"Schema validation failed after {repair_round} repair(s): {errs[:5]}")

    out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return (job_id, "DONE", str(out_file), None)


def dispatch_pending_jobs(args: argparse.Namespace) -> int:
    conn = sqlite3.connect(args.db)
    _ensure_worker_jobs_columns(conn)

    allowed_statuses = ("PENDING", "ERROR", "RUNNING") if args.retry_errors else ("PENDING",)
    placeholders = ",".join("?" for _ in allowed_statuses)
    rows = conn.execute(
        f"""
        SELECT job_id, tier, subject_code, unit_slug, batch_path, question_count, est_tokens
        FROM worker_jobs
        WHERE status IN ({placeholders}) AND (? = '' OR tier = ?)
        ORDER BY subject_code, job_id
        LIMIT ?
        """,
        (*allowed_statuses, args.tier, args.tier, args.max_jobs),
    ).fetchall()

    if not rows:
        print("[Orchestrator] No matching worker jobs found.")
        conn.close()
        return 0

    endpoint = normalize_chat_endpoint(args.endpoint)
    print(
        f"[Orchestrator] Found {len(rows)} queued worker job(s) "
        f"(dry_run={args.dry_run}, concurrency={args.concurrency}, endpoint={endpoint}):"
    )
    prompt_map = {
        "flash-3.8": PROMPTS_DIR / "tier1_flash38_triage_and_tables.md",
        "gpt-oss-120b": PROMPTS_DIR / "tier2_gpt_oss_120b_submodule_writer.md",
        "gemini-neon-hydrogen": PROMPTS_DIR / "tier3_neon_hydrogen_graph_architect.md",
    }
    sys_prompts = {k: p.read_text(encoding="utf-8") for k, p in prompt_map.items()}
    out_root = Path(args.out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    # Deterministic unit numbering per subject
    unit_idx_map: Dict[Tuple[str, str], int] = {}
    subj_unit_counts: Dict[str, int] = {}
    for _, _, subj, unit_slug, *_ in rows:
        key = (subj, unit_slug)
        if key not in unit_idx_map:
            subj_unit_counts[subj] = subj_unit_counts.get(subj, 0) + 1
            unit_idx_map[key] = subj_unit_counts[subj]

    if args.dry_run:
        for job_id, tier, subj, unit_slug, batch_path, q_cnt, est_tok in rows:
            print(f"  -> [{tier:20s}] {job_id} ({q_cnt} Qs, ~{est_tok} input tokens) <- {batch_path}")
        conn.close()
        return 0

    # Claim jobs as RUNNING before dispatching
    now_ts = time.time()
    for job_id, *_ in rows:
        conn.execute(
            "UPDATE worker_jobs SET status = 'RUNNING', attempts = attempts + 1, updated_at = ? WHERE job_id = ?",
            (now_ts, job_id),
        )
    conn.commit()

    had_error = False
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        future_map = {
            pool.submit(
                _execute_single_job,
                job,
                endpoint,
                args.api_key,
                args.model_override,
                sys_prompts[job[1]],
                out_root,
                unit_idx_map[(job[2], job[3])],
                args.max_retries,
                args.retry_delay,
                args.repair_attempts,
            ): job[0]
            for job in rows
        }
        for fut in as_completed(future_map):
            jid = future_map[fut]
            try:
                _, status, out_path, _ = fut.result()
                print(f"  [DONE] {jid} -> {out_path}")
                conn.execute(
                    "UPDATE worker_jobs SET status = ?, output_path = ?, last_error = NULL, updated_at = ? WHERE job_id = ?",
                    (status, out_path, time.time(), jid),
                )
            except Exception as exc:
                had_error = True
                err_msg = f"{type(exc).__name__}: {exc}"
                print(f"  [ERROR] {jid}: {err_msg}")
                conn.execute(
                    "UPDATE worker_jobs SET status = 'ERROR', last_error = ?, updated_at = ? WHERE job_id = ?",
                    (err_msg[:1000], time.time(), jid),
                )
            conn.commit()

    conn.close()
    return 1 if had_error else 0


# ── Subject Pack & Catalog Compiler ───────────────────────────────────────────

def _load_registry_entries(registry_path: Path) -> List[Dict[str, Any]]:
    reg = json.loads(registry_path.read_text(encoding="utf-8"))
    entries: List[Dict[str, Any]] = []
    for s in reg.get("subjects", []):
        entries.append({**s, "is_vault": False})
    for v in reg.get("vaults", []):
        entries.append({**v, "phase": v.get("phase", "Exam Vault"), "is_vault": True})
    return entries


def _assign_question_unit_sm(
    q_topic: str,
    q_stem: str,
    submodules: List[Dict[str, Any]],
    fallback_idx: int,
) -> Tuple[str, str]:
    hay = f"{q_topic} {q_stem[:160]}".lower()
    best_score = 0
    best_pair = (submodules[fallback_idx % len(submodules)]["unit_id"], submodules[fallback_idx % len(submodules)]["sm_id"])
    for sm in submodules:
        words = [w for w in re.split(r"[^a-z0-9]+", sm.get("title", "").lower()) if len(w) >= 4]
        score = sum(1 for w in words if w in hay)
        if score > best_score:
            best_score = score
            best_pair = (sm["unit_id"], sm["sm_id"])
    return best_pair


def compile_subject_pack(args: argparse.Namespace) -> int:
    entries = _load_registry_entries(Path(args.registry))
    meta = next(
        (
            e
            for e in entries
            if e["code"].upper() == args.subject.upper() or e["slug"].lower() == args.subject.lower()
        ),
        None,
    )
    if not meta:
        raise ValueError(f"Subject '{args.subject}' not found in {args.registry}")

    subj_code = meta["code"]
    slug = meta["slug"]
    payload = json.loads(Path(args.input_json).read_text(encoding="utf-8"))

    subject_map = payload["subject_map"]
    submodules = payload["submodules"]
    graph_extensions = payload.get("graph_extensions") or {"nodes": [], "edges": []}
    decision_trees = payload.get("decision_trees") or []

    map_errs = validate_subject_map_payload(subject_map)
    if map_errs:
        raise ValueError(f"subject_map schema validation failed: {map_errs[:10]}")
    if not isinstance(submodules, list) or not submodules:
        raise ValueError("submodules must be a non-empty list")
    for idx, sm in enumerate(submodules):
        sm_errs = validate_submodule_payload(sm)
        if sm_errs:
            raise ValueError(f"submodules[{idx}] ({sm.get('sm_id')}) schema validation failed: {sm_errs[:10]}")

    # Pull real canonical Turrit MCQs + media_assets from SQLite
    conn = sqlite3.connect(args.db)
    explicit_uids = payload.get("question_uids") or []
    q_limit = int(args.question_limit or payload.get("question_limit") or 120)

    if explicit_uids:
        ph = ",".join("?" for _ in explicit_uids)
        q_rows = conn.execute(
            f"""
            SELECT q_uid, orig_qid, topic_hint, institute, priority_weight, stem_text,
                   options_json, correct_label, explanation_html, is_negative_stem,
                   is_superlative, is_figure_based, has_html_table
            FROM questions
            WHERE q_uid IN ({ph})
            ORDER BY priority_weight DESC, q_uid ASC
            """,
            explicit_uids,
        ).fetchall()
    else:
        q_rows = conn.execute(
            """
            SELECT q_uid, orig_qid, topic_hint, institute, priority_weight, stem_text,
                   options_json, correct_label, explanation_html, is_negative_stem,
                   is_superlative, is_figure_based, has_html_table
            FROM questions
            WHERE subject_code = ? AND is_canonical = 1
            ORDER BY priority_weight DESC, is_figure_based ASC, q_uid ASC
            LIMIT ?
            """,
            (subj_code, q_limit),
        ).fetchall()

    q_uids = [r[0] for r in q_rows]
    q_media_map: Dict[str, List[str]] = {}
    tier2_map: Dict[str, Dict[str, Any]] = {}
    tier3_map: Dict[str, Dict[str, Any]] = {}

    if q_uids:
        chunk_sz = 400
        for ci in range(0, len(q_uids), chunk_sz):
            sub_uids = q_uids[ci : ci + chunk_sz]
            ph = ",".join("?" for _ in sub_uids)
            m_rows = conn.execute(
                f"""
                SELECT qm.q_uid, qm.media_hash, qm.role, ma.url, ma.media_type
                FROM question_media qm
                JOIN media_assets ma ON ma.media_hash = qm.media_hash
                WHERE qm.q_uid IN ({ph})
                """,
                sub_uids,
            ).fetchall()
            for qu, mh, role, url, mtype in m_rows:
                q_media_map.setdefault(qu, [])
                if mh not in q_media_map[qu]:
                    q_media_map[qu].append(mh)
                if mtype == "image":
                    entry = tier2_map.setdefault(
                        mh,
                        {"media_hash": mh, "url": url, "role": role, "q_uids": [], "bytes": 0},
                    )
                    if qu not in entry["q_uids"]:
                        entry["q_uids"].append(qu)
                else:
                    entry = tier3_map.setdefault(
                        mh,
                        {
                            "media_hash": mh,
                            "unit_id": "U1",
                            "title": f"{meta['name']} ({mtype})",
                            "media_type": mtype,
                            "url": url,
                            "q_uids": [],
                            "bytes": 0,
                        },
                    )
                    if qu not in entry["q_uids"]:
                        entry["q_uids"].append(qu)

    conn.close()

    questions_out: List[Dict[str, Any]] = []
    for idx, r in enumerate(q_rows):
        qu = r[0]
        unit_id, sm_id = _assign_question_unit_sm(r[2] or "", r[5] or "", submodules, idx)
        mhashes = q_media_map.get(qu, [])
        for mh in mhashes:
            if mh in tier3_map:
                tier3_map[mh]["unit_id"] = unit_id
        questions_out.append(
            {
                "q_uid": qu,
                "orig_qid": r[1] or "",
                "unit_id": unit_id,
                "sm_id": sm_id,
                "topic_hint": r[2] or "",
                "institute": r[3] or "",
                "priority_weight": int(r[4] or 0),
                "stem": r[5] or "",
                "options": json.loads(r[6] or "[]"),
                "correct": r[7] or "A",
                "explanation_html": r[8] or "",
                "media_hashes": mhashes,
                "flags": {
                    "negative_stem": bool(r[9]),
                    "superlative": bool(r[10]),
                    "has_image": bool(r[11]) or any(mh in tier2_map for mh in mhashes),
                    "has_table": bool(r[12]),
                },
            }
        )

    # Ensure graph_extensions edges link to real canonical q_uids in this pack
    if questions_out and isinstance(graph_extensions.get("edges"), list):
        valid_set = {q["q_uid"] for q in questions_out}
        for e_idx, edge in enumerate(graph_extensions["edges"]):
            linked = [u for u in (edge.get("linked_q_uids") or []) if u in valid_set]
            if not linked:
                start = (e_idx * 3) % len(questions_out)
                linked = [questions_out[(start + k) % len(questions_out)]["q_uid"] for k in range(min(3, len(questions_out)))]
            edge["linked_q_uids"] = linked

    subject_meta = {
        "name": meta["name"],
        "phase": meta.get("phase", "Clinical"),
        "emoji": meta.get("emoji", "🩺"),
        "color": meta.get("color", "#1A5276"),
        "dark": meta.get("dark", "#0E2F44"),
    }
    media_manifest = {
        "tier2_images": list(tier2_map.values()),
        "tier3_av": list(tier3_map.values()),
    }

    core_bundle = {
        "pack_version": "1.0.0",
        "subject_code": subj_code,
        "slug": slug,
        "subject_meta": subject_meta,
        "subject_map": subject_map,
        "submodules": submodules,
        "graph_extensions": graph_extensions,
        "decision_trees": decision_trees,
        "questions": questions_out,
        "media_manifest": media_manifest,
    }
    canonical_digest = hashlib.sha256(
        json.dumps(core_bundle, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    pack_obj = {"pack_version": "1.0.0", "subject_code": subj_code, "slug": slug, "subject_meta": subject_meta, "sha256": canonical_digest, **core_bundle}

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pack_path = out_dir / f"{slug}.pack.json"
    gz_path = out_dir / f"{slug}.pack.json.gz"

    pack_bytes = json.dumps(pack_obj, indent=2, ensure_ascii=False).encode("utf-8")
    pack_path.write_bytes(pack_bytes)
    gz_path.write_bytes(gzip.compress(pack_bytes, compresslevel=9))

    if args.render_html:
        css_text = Path(args.css).read_text(encoding="utf-8")
        unit_meta = {
            "subject_name": meta["name"],
            "unit_title": subject_map.get("subtitle") or meta["name"],
            "unit_slug": slug,
            "emoji": meta.get("emoji", "🩺"),
            "color": meta.get("color", "#1A5276"),
            "dark": meta.get("dark", "#0E2F44"),
            "tagline": subject_map.get("subtitle", ""),
            "summary": f"{len(submodules)} Sub-Modules · {len(questions_out)} Canonical MCQs",
        }
        (out_dir / f"{slug}_Visual.html").write_text(
            render_unit_module_html(unit_meta, submodules, questions_out, css_text, rapid_mode=False),
            encoding="utf-8",
        )
        (out_dir / f"{slug}_RAPID.html").write_text(
            render_unit_module_html(unit_meta, submodules, [], css_text, rapid_mode=True),
            encoding="utf-8",
        )
        (out_dir / f"{slug}_Unified_Map.html").write_text(
            render_unified_map_html(subject_map, subject_meta, css_text),
            encoding="utf-8",
        )

    if args.mirror_dir:
        mdir = Path(args.mirror_dir)
        mdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pack_path, mdir / pack_path.name)
        shutil.copy2(gz_path, mdir / gz_path.name)

    print(
        f"[PackCompiler] Compiled {slug} ({subj_code}): "
        f"{len(submodules)} submodules, {len(questions_out)} MCQs, "
        f"json={len(pack_bytes)}B, gz={gz_path.stat().st_size}B -> {pack_path}"
    )

    if args.update_catalog:
        cat_args = argparse.Namespace(
            packs_dir=str(out_dir),
            db=args.db,
            registry=args.registry,
            pilot_slugs=args.pilot_slugs,
            mirror_dir=args.mirror_dir,
        )
        build_catalog(cat_args)
    return 0


def build_catalog(args: argparse.Namespace) -> int:
    entries = _load_registry_entries(Path(args.registry))
    packs_dir = Path(args.packs_dir)
    packs_dir.mkdir(parents=True, exist_ok=True)
    pilot_set = {s.strip().lower() for s in (args.pilot_slugs or "pharmacology,anatomy,medicine").split(",") if s.strip()}

    db_q_counts: Dict[str, int] = {}
    db_img_counts: Dict[str, int] = {}
    db_av_counts: Dict[str, int] = {}
    db_path = Path(args.db)
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        for sc, cnt in conn.execute("SELECT subject_code, COUNT(*) FROM questions WHERE is_canonical = 1 GROUP BY subject_code"):
            db_q_counts[sc] = int(cnt)
        for sc, mtype, cnt in conn.execute("SELECT subject_code, media_type, COUNT(*) FROM media_assets GROUP BY subject_code, media_type"):
            if mtype == "image":
                db_img_counts[sc] = db_img_counts.get(sc, 0) + int(cnt)
            else:
                db_av_counts[sc] = db_av_counts.get(sc, 0) + int(cnt)
        conn.close()

    subjects_out: List[Dict[str, Any]] = []
    for e in entries:
        code = e["code"]
        slug = e["slug"]
        pack_path = packs_dir / f"{slug}.pack.json"
        gz_path = packs_dir / f"{slug}.pack.json.gz"

        if pack_path.exists():
            raw_bytes = pack_path.read_bytes()
            pack_sha = hashlib.sha256(raw_bytes).hexdigest()
            pack_data = json.loads(raw_bytes.decode("utf-8"))
            gz_bytes = gz_path.stat().st_size if gz_path.exists() else 0
            smap = pack_data.get("subject_map", {})
            gext = pack_data.get("graph_extensions", {})
            mman = pack_data.get("media_manifest", {})
            counts = {
                "units": len(smap.get("units", [])),
                "submodules": len(pack_data.get("submodules", [])),
                "questions": len(pack_data.get("questions", [])),
                "graph_edges": len(gext.get("edges", [])),
                "decision_trees": len(pack_data.get("decision_trees", [])),
                "tier2_images": len(mman.get("tier2_images", [])),
                "tier3_av": len(mman.get("tier3_av", [])),
            }
            pilot_ready = True if (slug.lower() in pilot_set or counts["submodules"] > 0) else False
            json_bytes = len(raw_bytes)
        else:
            pack_sha = ""
            json_bytes = 0
            gz_bytes = 0
            pilot_ready = False
            counts = {
                "units": 0,
                "submodules": 0,
                "questions": db_q_counts.get(code, 0),
                "graph_edges": 0,
                "decision_trees": 0,
                "tier2_images": db_img_counts.get(code, 0),
                "tier3_av": db_av_counts.get(code, 0),
            }

        subjects_out.append(
            {
                "subject_code": code,
                "slug": slug,
                "name": e["name"],
                "phase": e.get("phase", "Clinical"),
                "emoji": e.get("emoji", "🩺"),
                "color": e.get("color", "#1A5276"),
                "dark": e.get("dark", "#0E2F44"),
                "pilot_ready": pilot_ready,
                "pack_url": f"packs/{slug}.pack.json",
                "pack_gz_url": f"packs/{slug}.pack.json.gz",
                "json_bytes": json_bytes,
                "gz_bytes": gz_bytes,
                "sha256": pack_sha,
                "counts": counts,
            }
        )

    catalog = {
        "catalog_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "subjects": subjects_out,
    }
    cat_path = packs_dir / "catalog.json"
    cat_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.mirror_dir:
        mdir = Path(args.mirror_dir)
        mdir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cat_path, mdir / "catalog.json")

    print(f"[Catalog] Built {cat_path} ({len(subjects_out)} subjects/vaults)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="MedAtlas Worker-Model Orchestrator & Pack Compiler")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("dispatch", help="Dispatch queued worker jobs to Flash 3.8 / GPT-OSS 120B / Neon Hydrogen")
    p_run.add_argument("--db", default=str(PROJECT_ROOT / "build" / "medatlas_raw.sqlite"))
    p_run.add_argument("--tier", default="", help="Filter tier: flash-3.8 | gpt-oss-120b | gemini-neon-hydrogen")
    p_run.add_argument("--max-jobs", type=int, default=20)
    p_run.add_argument("--concurrency", type=int, default=4)
    p_run.add_argument("--max-retries", type=int, default=3)
    p_run.add_argument("--retry-delay", type=float, default=1.5)
    p_run.add_argument("--repair-attempts", type=int, default=2)
    p_run.add_argument("--retry-errors", action="store_true", help="Include ERROR/RUNNING jobs for resume/retry")
    p_run.add_argument("--endpoint", default=os.environ.get("WORKER_API_ENDPOINT", "http://127.0.0.1:8000/v1/chat/completions"))
    p_run.add_argument("--api-key", default=os.environ.get("WORKER_API_KEY", "EMPTY"))
    p_run.add_argument("--model-override", default="")
    p_run.add_argument("--out-dir", default=str(PROJECT_ROOT / "build" / "worker_outputs"))
    p_run.add_argument("--dry-run", action="store_true")

    p_comp = sub.add_parser("compile-sample", help="Compile validated Sub-Module JSON bundle into Visual.html + RAPID.html + .pack.json")
    p_comp.add_argument("--bundle-json", required=True, help="JSON file with {unit_meta, submodules, questions}")
    p_comp.add_argument("--css", default=str(PROJECT_ROOT / "ui" / "medatlas_design_system.css"))
    p_comp.add_argument("--out-dir", default=str(PROJECT_ROOT / "build" / "packs"))

    p_pack = sub.add_parser("compile-pack", help="Compile a full Subject Pack (.pack.json, .pack.json.gz) from JSON + SQLite MCQs")
    p_pack.add_argument("--subject", required=True, help="Subject code (e.g. PHAR) or slug (e.g. pharmacology)")
    p_pack.add_argument("--input-json", required=True, help="JSON with {subject_map, submodules, graph_extensions, decision_trees}")
    p_pack.add_argument("--db", default=str(PROJECT_ROOT / "build" / "medatlas_raw.sqlite"))
    p_pack.add_argument("--registry", default=str(CONFIG_DIR / "subjects_registry.json"))
    p_pack.add_argument("--css", default=str(PROJECT_ROOT / "ui" / "medatlas_design_system.css"))
    p_pack.add_argument("--out-dir", default=str(PROJECT_ROOT / "build" / "packs"))
    p_pack.add_argument("--mirror-dir", default="", help="Optional mirror output directory (e.g. app/packs)")
    p_pack.add_argument("--question-limit", type=int, default=120)
    p_pack.add_argument("--render-html", action="store_true", help="Also emit *_Visual.html, *_RAPID.html, *_Unified_Map.html")
    p_pack.add_argument("--update-catalog", action="store_true", help="Rebuild catalog.json after compiling pack")
    p_pack.add_argument("--pilot-slugs", default="pharmacology,anatomy,medicine")

    p_cat = sub.add_parser("build-catalog", help="Build catalog.json across all 19 subjects + 3 vaults")
    p_cat.add_argument("--packs-dir", default=str(PROJECT_ROOT / "build" / "packs"))
    p_cat.add_argument("--db", default=str(PROJECT_ROOT / "build" / "medatlas_raw.sqlite"))
    p_cat.add_argument("--registry", default=str(CONFIG_DIR / "subjects_registry.json"))
    p_cat.add_argument("--mirror-dir", default="", help="Optional mirror output directory (e.g. app/packs)")
    p_cat.add_argument("--pilot-slugs", default="pharmacology,anatomy,medicine")

    args = ap.parse_args()
    if args.cmd == "dispatch":
        return dispatch_pending_jobs(args)
    if args.cmd == "compile-sample":
        bundle = json.loads(Path(args.bundle_json).read_text(encoding="utf-8"))
        for idx, sm in enumerate(bundle.get("submodules", [])):
            errs = validate_submodule_payload(sm)
            if errs:
                raise ValueError(f"submodules[{idx}] schema validation failed: {errs[:10]}")
        css_text = Path(args.css).read_text(encoding="utf-8")
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        slug = bundle["unit_meta"]["unit_slug"]
        vis_html = render_unit_module_html(bundle["unit_meta"], bundle["submodules"], bundle.get("questions", []), css_text, rapid_mode=False)
        rap_html = render_unit_module_html(bundle["unit_meta"], bundle["submodules"], [], css_text, rapid_mode=True)
        (out_dir / f"{slug}_Visual.html").write_text(vis_html, encoding="utf-8")
        (out_dir / f"{slug}_RAPID.html").write_text(rap_html, encoding="utf-8")
        (out_dir / f"{slug}.pack.json").write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[Compiler] Built {slug}_Visual.html, {slug}_RAPID.html, and {slug}.pack.json in {out_dir}")
        return 0
    if args.cmd == "compile-pack":
        return compile_subject_pack(args)
    if args.cmd == "build-catalog":
        return build_catalog(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
