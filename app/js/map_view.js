/* MedAtlas OS — Dark Unified Subject Map View (#view-map) */

import { renderConstellationGraph } from './graph.js';
import { escapeHtml } from './storage.js';

function unitColorLookup(units) {
  const map = new Map();
  const palette = ['#C0392B', '#1A5276', '#117A65', '#884EA0', '#D4AC0D', '#5D7A96', '#D35400'];
  (units || []).forEach((u, idx) => {
    map.set(u.unit_id, u.accent_color || palette[idx % palette.length]);
  });
  return map;
}

export function renderMapView(containerEl, pack, opts = {}) {
  if (!containerEl) return null;

  if (!pack || !pack.subject_map) {
    const subjName = opts.selectedCatalogEntry?.name || 'Subject Pack';
    const subjEmoji = opts.selectedCatalogEntry?.emoji || '📘';
    const hasBundle = Boolean(opts.selectedCatalogEntry?.pack_url || opts.selectedCatalogEntry?.pack_gz_url);
    const slug = opts.selectedCatalogEntry?.slug || '';

    containerEl.innerHTML = `
      <div class="map-wrap" style="padding-top:20px;padding-bottom:60px">
        <div class="empty-pack-card">
          <h2>${escapeHtml(subjEmoji)} ${escapeHtml(subjName)} — Offline Pack Not Installed</h2>
          <p>
            ${hasBundle
              ? 'This Tier 1 Subject Pack (Unified Map, Sub-Modules, Decision Trees &amp; Canonical MCQs) is ready to install for 100% offline study.'
              : 'This Subject Pack is not yet installed locally. Open the Offline Module Pack Manager to install any of the 19 standard medical subjects or 3 exam vaults for offline study.'}
          </p>
          <div class="empty-pack-actions">
            ${hasBundle
              ? `<button type="button" class="btn-primary" data-action="quick-install-tier1" data-slug="${escapeHtml(slug)}">&#11015; Install Tier 1 Pack</button>`
              : ''}
            <button type="button" class="btn-secondary" data-action="open-pack-manager">Open Module Pack Manager</button>
          </div>
          <div id="quickInstallStatus" style="margin-top:12px;font-family:var(--mono);font-size:12px;color:#76d7c4"></div>
        </div>
      </div>
    `;
    return { installed: false };
  }

  const smap = pack.subject_map;
  const meta = pack.subject_meta || {};
  const stats = smap.stats || {};
  const units = Array.isArray(smap.units) ? smap.units : [];
  const unitColors = unitColorLookup(units);
  const installedMeta = opts.installedMeta || {};

  const unitsHtml = units
    .map((u, idx) => {
      const accent = u.accent_color || unitColors.get(u.unit_id) || '#1A5276';
      const tags = (u.submodule_tags || []).map((t) => `<span>${escapeHtml(t)}</span>`).join('');
      const cbme = (u.cbme_refs || []).slice(0, 4).join(', ');
      return `
        <div class="ucard" data-unit-id="${escapeHtml(u.unit_id)}" style="border-top-color:${escapeHtml(accent)};cursor:pointer" tabindex="0" role="button">
          <h3>${escapeHtml(u.unit_id)} &mdash; ${escapeHtml(u.title)}</h3>
          <div class="mech">&ldquo;${escapeHtml(u.tagline)}&rdquo;</div>
          <div class="tags">${tags}</div>
          <div class="meta">
            <span>${Number(u.question_count) || 0} Qs${cbme ? ` &middot; CBME ${escapeHtml(cbme)}` : ''}</span>
            <span style="color:#76d7c4">${installedMeta.tier2 ? 'Tier 1+2 Offline &#10003;' : 'Tier 1 Installed &#10003;'}</span>
          </div>
        </div>
      `;
    })
    .join('');

  const crossDiscHtml = (smap.cross_unit_discriminations || [])
    .map((row, idx) => {
      const colA = unitColors.get(row.unit_a) || '#1A5276';
      const colB = unitColors.get(row.unit_b) || '#884EA0';
      return `
        <tr>
          <td>${idx + 1}</td>
          <td><strong>${escapeHtml(row.concept)}</strong></td>
          <td><span class="pill" style="background:${escapeHtml(colA)}">${escapeHtml(row.unit_a)}</span></td>
          <td style="text-align:center">&harr;</td>
          <td><span class="pill" style="background:${escapeHtml(colB)}">${escapeHtml(row.unit_b)}</span></td>
          <td>${escapeHtml(row.why_link_matters)}</td>
        </tr>
      `;
    })
    .join('');

  const chainsHtml = (smap.integration_case_chains || [])
    .map((ch) => {
      const accent = ch.accent_color || unitColors.get(ch.unit_id) || meta.color || '#A04000';
      const stepsHtml = (ch.steps || [])
        .map(
          (st) =>
            `<div class="step"><b style="color:${escapeHtml(accent)}">${escapeHtml(st.sm_ref)}</b>${escapeHtml(st.decision_point)}</div>`
        )
        .join('');
      return `
        <div class="chain" style="border-left-color:${escapeHtml(accent)}">
          <h4>${escapeHtml(ch.unit_id)} &mdash; ${escapeHtml(ch.title)}</h4>
          <div class="steps">${stepsHtml}</div>
        </div>
      `;
    })
    .join('');

  const rxHtml = (smap.intervention_map || [])
    .map((item) => {
      const touches = (item.units_touched || [])
        .map((uid) => {
          const col = unitColors.get(uid) || '#1A5276';
          return `<span class="pill" style="background:${escapeHtml(col)}">${escapeHtml(uid)}</span>`;
        })
        .join('');
      return `
        <div class="rxc">
          <h4>${escapeHtml(item.name)}</h4>
          <p>${escapeHtml(item.mechanism_summary)}</p>
          <div class="touch">${touches}</div>
        </div>
      `;
    })
    .join('');

  const cbmeHtml = (smap.cbme_competencies || [])
    .map((c) => {
      const unitPills = (c.units || [])
        .map((uid) => `<span class="pill" style="background:${escapeHtml(unitColors.get(uid) || '#1A5276')}">${escapeHtml(uid)}</span>`)
        .join(' ');
      return `
        <tr>
          <td><code>${escapeHtml(c.code)}</code></td>
          <td>${escapeHtml(c.description)}</td>
          <td>${escapeHtml(c.level)}</td>
          <td>${c.core ? '<span class="tag cbme">CORE</span>' : '<span class="tag">ELECTIVE</span>'}${c.certifiable ? ' <span class="tag cert">CERT</span>' : ''}</td>
          <td>${unitPills}</td>
        </tr>
      `;
    })
    .join('');

  const speedHtml = (smap.speed_reference_cards || [])
    .map((card) => {
      const accent = card.accent_color || unitColors.get(card.unit_id) || '#1A5276';
      const lis = (card.anchors || []).map((a) => `<li>${escapeHtml(a)}</li>`).join('');
      return `
        <div class="spc" style="border-top-color:${escapeHtml(accent)}">
          <h4>${escapeHtml(card.unit_id)} &mdash; ${escapeHtml(card.title)}</h4>
          <ol>${lis}</ol>
        </div>
      `;
    })
    .join('');

  const rulesHtml = (smap.operating_rules || [])
    .map((rule) => {
      const accent = rule.accent_color || unitColors.get(rule.unit_id) || '#D4AC0D';
      return `
        <div class="spc" style="border-top-color:${escapeHtml(accent)}">
          <h4>${escapeHtml(rule.unit_id)} &mdash; ${escapeHtml(rule.headline)}</h4>
          <p style="font-size:13px;color:#cfd7e2">${escapeHtml(rule.detail)}</p>
        </div>
      `;
    })
    .join('');

  containerEl.innerHTML = `
    <div class="map-hero">
      <div class="map-wrap">
        <div class="badge" style="display:inline-block;font-family:var(--mono);font-size:11px;letter-spacing:.2em;text-transform:uppercase;background:rgba(255,255,255,.1);padding:6px 14px;border-radius:3px;margin-bottom:18px">
          ${escapeHtml(meta.emoji || '📘')} ${escapeHtml(smap.subject_code || pack.subject_code)} &nbsp;&middot;&nbsp; Subject Unified Map &nbsp;&middot;&nbsp; System Units
        </div>
        <h1>${escapeHtml(smap.subject_name || meta.name || pack.slug)}</h1>
        <p style="font-size:17px;color:#c3ccd8;max-width:82ch">${escapeHtml(smap.subtitle || '')}</p>
        <div class="stats">
          <div><b>${Number(stats.units) || units.length}</b><span>System Units</span></div>
          <div><b>${Number(stats.submodules) || 0}</b><span>Sub-Modules</span></div>
          <div><b>${Number(stats.questions) || (pack.questions?.length || 0)}</b><span>Canonical Qs</span></div>
          <div><b>${Number(stats.clinical_cases) || 0}</b><span>Clinical Cases</span></div>
          <div><b>${Number(stats.cbme_competencies) || 0}</b><span>CBME Competencies</span></div>
          <div><b>${Number(stats.atomic_facts) || 0}</b><span>Atomic Facts</span></div>
        </div>
      </div>
    </div>

    <section class="map-sec">
      <div class="map-wrap">
        <h2>System Units</h2>
        <p class="sub">Click any System Unit card to open Full Visual Study or Rapid Revision filtered to that Unit.</p>
        <div class="grid">${unitsHtml}</div>
      </div>
    </section>

    <section class="map-sec">
      <div class="map-wrap">
        <h2>Interactive Concept Constellation &amp; PYQ Discrimination Graph</h2>
        <p class="sub">Zoom, pan, filter high-yield traps or contraindications, and click any edge to inspect the differential table and launch linked MCQs.</p>
        <div class="graph-workbench">
          <div class="graph-stage">
            <div class="graph-toolbar">
              <div class="graph-filter-group">
                <button type="button" class="active" data-filter="all">All Edges</button>
                <button type="button" data-filter="high">High-Yield Traps</button>
                <button type="button" data-filter="contra">Contraindications</button>
              </div>
              <div class="graph-zoom-group">
                <button type="button" data-zoom="in" title="Zoom In">+</button>
                <button type="button" data-zoom="out" title="Zoom Out">&minus;</button>
                <button type="button" data-zoom="reset" title="Reset View">Reset</button>
              </div>
            </div>
            <svg id="constellationSvg" viewBox="0 0 760 460"></svg>
          </div>
          <aside class="graph-inspector" id="edgeInspector"></aside>
        </div>
      </div>
    </section>

    ${crossDiscHtml ? `
    <section class="map-sec">
      <div class="map-wrap">
        <h2>Cross-Unit Discrimination Matrix</h2>
        <p class="sub">High-frequency exam pairs that cross System Unit boundaries.</p>
        <div style="overflow-x:auto">
          <table>
            <thead><tr><th>#</th><th>Concept</th><th>Unit A</th><th></th><th>Unit B</th><th>Why the Distinction Matters</th></tr></thead>
            <tbody>${crossDiscHtml}</tbody>
          </table>
        </div>
      </div>
    </section>` : ''}

    ${chainsHtml ? `
    <section class="map-sec">
      <div class="map-wrap">
        <h2>Integration Case Chains</h2>
        <p class="sub">Multi-step ward cascades connecting pathophysiology, diagnostics, and bedside pharmacology.</p>
        ${chainsHtml}
      </div>
    </section>` : ''}

    ${rxHtml ? `
    <section class="map-sec">
      <div class="map-wrap">
        <h2>Intervention Touch Matrix</h2>
        <p class="sub">First-line drugs and interventions mapped across the System Units they touch.</p>
        <div class="rx">${rxHtml}</div>
      </div>
    </section>` : ''}

    ${cbmeHtml ? `
    <section class="map-sec">
      <div class="map-wrap">
        <h2>CBME Competency Coverage</h2>
        <p class="sub">NMC competency alignment mapped across System Units.</p>
        <div style="overflow-x:auto">
          <table>
            <thead><tr><th>Code</th><th>Competency</th><th>Level</th><th>Status</th><th>Units</th></tr></thead>
            <tbody>${cbmeHtml}</tbody>
          </table>
        </div>
      </div>
    </section>` : ''}

    ${speedHtml ? `
    <section class="map-sec">
      <div class="map-wrap">
        <h2>30-Second Speed Reference</h2>
        <p class="sub">Ultra-dense pre-exam recall anchors per System Unit.</p>
        <div class="speed">${speedHtml}</div>
      </div>
    </section>` : ''}

    ${rulesHtml ? `
    <section class="map-sec" style="border-bottom:none">
      <div class="map-wrap">
        <h2>Subject Operating Rules</h2>
        <p class="sub">Non-negotiable clinical heuristics that decide bedside &amp; exam questions.</p>
        <div class="speed">${rulesHtml}</div>
      </div>
    </section>` : ''}
  `;

  // Bind Unit Card clicks -> Study view filtered to unit
  const cards = containerEl.querySelectorAll?.('.ucard[data-unit-id]') || [];
  for (const card of cards) {
    const unitId = card.dataset?.unitId || card.getAttribute?.('data-unit-id');
    const openUnit = () => {
      if (typeof opts.onSelectUnit === 'function') {
        opts.onSelectUnit(unitId);
      }
    };
    card.addEventListener('click', openUnit);
    card.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        openUnit();
      }
    });
  }

  // Mount Interactive Constellation Graph
  const svgEl = containerEl.querySelector?.('#constellationSvg');
  const inspectorEl = containerEl.querySelector?.('#edgeInspector');
  let graphController = null;
  if (svgEl && inspectorEl) {
    graphController = renderConstellationGraph(svgEl, inspectorEl, pack, {
      onAnswerMCQ: opts.onAnswerMCQ
    });
  }

  return { installed: true, graphController };
}

export default renderMapView;
