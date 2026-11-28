/* MedAtlas OS — Interactive SVG Concept Constellation & PYQ Discrimination Graph */

import { escapeHtml, sanitizeRichHtml, trimClean } from './storage.js';

function collectSubmodules(pack) {
  const out = [];
  if (Array.isArray(pack?.submodules)) {
    for (const sm of pack.submodules) if (sm) out.push(sm);
  }
  if (Array.isArray(pack?.units)) {
    for (const u of pack.units) {
      if (Array.isArray(u?.submodules)) {
        for (const sm of u.submodules) if (sm) out.push(sm);
      }
    }
  }
  return out;
}

function inferEdgeKind(edge) {
  if (edge.kind && ['high', 'contra', 'lookalike'].includes(edge.kind)) {
    return edge.kind;
  }
  const text = `${edge.badge || ''} ${edge.concept_pair || ''} ${edge.rule || ''} ${edge.why_link_matters || ''}`.toLowerCase();
  if (/contra|fatal|never|avoid|precipitat|toxic|crisis|lethal|danger/.test(text)) {
    return 'contra';
  }
  return 'high';
}

function normalizeGraphData(pack) {
  const smap = pack?.subject_map || {};
  const ext = pack?.graph_extensions || {};
  const mapNodes = Array.isArray(smap.graph_nodes) ? smap.graph_nodes : [];
  const extNodes = Array.isArray(ext.nodes) ? ext.nodes : [];
  const extNodeById = new Map(extNodes.map((n) => [String(n.id), n]));
  const mapNodeById = new Map(mapNodes.map((n) => [String(n.id), n]));

  const mergedIds = Array.from(new Set([...mapNodes.map((n) => String(n.id)), ...extNodes.map((n) => String(n.id))]));
  const cx = 380;
  const cy = 230;
  const count = mergedIds.length || 1;

  const nodes = mergedIds.map((id, idx) => {
    const mn = mapNodeById.get(id) || {};
    const en = extNodeById.get(id) || {};
    const angle = (idx / count) * Math.PI * 2 - Math.PI / 2;
    const rx = count <= 4 ? 175 : 225;
    const ry = count <= 4 ? 120 : 145;
    const x = Number.isFinite(Number(en.x)) ? Number(en.x) : Math.round(cx + Math.cos(angle) * rx);
    const y = Number.isFinite(Number(en.y)) ? Number(en.y) : Math.round(cy + Math.sin(angle) * ry);
    const weight = Number(mn.weight) || Number(en.pyq_hits) || 10;
    const radius = Number.isFinite(Number(en.radius)) ? Number(en.radius) : Math.max(30, Math.min(48, 28 + Math.round(weight / 4)));
    return {
      id,
      label: mn.label || en.label || id,
      unit_id: mn.unit_id || en.unit_id || '',
      color: mn.color || en.color || '#1A5276',
      x,
      y,
      radius,
      pyq_hits: Number(en.pyq_hits) || weight,
      sm_refs: Array.isArray(en.sm_refs) ? en.sm_refs : []
    };
  });

  const nodeById = new Map(nodes.map((n) => [n.id, n]));
  const mapEdges = Array.isArray(smap.graph_edges) ? smap.graph_edges : [];
  const extEdges = Array.isArray(ext.edges) ? ext.edges : [];
  const submodules = collectSubmodules(pack);
  const questions = Array.isArray(pack?.questions) ? pack.questions : [];
  const discRows = Array.isArray(smap.cross_unit_discriminations) ? smap.cross_unit_discriminations : [];

  // Build quick index of submodule discrimination edges
  const smDiscList = [];
  for (const sm of submodules) {
    for (const de of sm.discrimination_edges || []) {
      smDiscList.push({ ...de, unit_id: sm.unit_id, sm_id: sm.sm_id });
    }
  }

  const combined = new Map();

  for (let i = 0; i < mapEdges.length; i++) {
    const me = mapEdges[i];
    const key = `${me.source}__${me.target}`;
    combined.set(key, {
      edge_id: me.edge_id || `edge_${i}_${me.source}_${me.target}`,
      source: String(me.source),
      target: String(me.target),
      concept_pair: me.concept_pair || `${me.source} vs ${me.target}`,
      why_link_matters: me.why_link_matters || '',
      pyq_count: Number(me.pyq_count) || 5,
      badge: me.badge || '',
      rule: me.rule || '',
      kind: me.kind || '',
      differential_table: me.differential_table || null,
      linked_q_uids: Array.isArray(me.linked_q_uids) ? me.linked_q_uids : []
    });
  }

  for (let i = 0; i < extEdges.length; i++) {
    const ee = extEdges[i];
    const key = `${ee.source}__${ee.target}`;
    const revKey = `${ee.target}__${ee.source}`;
    const existing = combined.get(key) || combined.get(revKey);
    if (existing) {
      combined.set(existing === combined.get(key) ? key : revKey, {
        ...existing,
        ...ee,
        edge_id: ee.edge_id || existing.edge_id,
        concept_pair: ee.concept_pair || existing.concept_pair,
        why_link_matters: ee.why_link_matters || existing.why_link_matters,
        pyq_count: Number(ee.pyq_count) || existing.pyq_count
      });
    } else {
      combined.set(key, {
        edge_id: ee.edge_id || `ext_edge_${i}`,
        source: String(ee.source),
        target: String(ee.target),
        concept_pair: ee.concept_pair || ee.badge || `${ee.source} vs ${ee.target}`,
        why_link_matters: ee.why_link_matters || ee.rule || '',
        pyq_count: Number(ee.pyq_count) || 10,
        badge: ee.badge || '',
        rule: ee.rule || '',
        kind: ee.kind || '',
        differential_table: ee.differential_table || null,
        linked_q_uids: Array.isArray(ee.linked_q_uids) ? ee.linked_q_uids : []
      });
    }
  }

  const edges = [];
  for (const edge of combined.values()) {
    const srcNode = nodeById.get(edge.source);
    const tgtNode = nodeById.get(edge.target);
    if (!srcNode || !tgtNode) continue;

    const kind = inferEdgeKind(edge);
    let diffTable = edge.differential_table;
    if (!diffTable || !Array.isArray(diffTable.rows) || !diffTable.rows.length) {
      // Synthesize differential table from cross_unit_discriminations or submodule edges
      const matchingDisc = discRows.find(
        (d) =>
          (d.unit_a === srcNode.unit_id && d.unit_b === tgtNode.unit_id) ||
          (d.unit_b === srcNode.unit_id && d.unit_a === tgtNode.unit_id)
      );
      if (matchingDisc) {
        diffTable = {
          columns: ['Feature', srcNode.label, tgtNode.label],
          rows: [
            ['System Unit', matchingDisc.unit_a, matchingDisc.unit_b],
            ['Core Discrimination', matchingDisc.concept, matchingDisc.why_link_matters]
          ]
        };
      } else {
        diffTable = {
          columns: ['Dimension', srcNode.label, tgtNode.label],
          rows: [
            ['Unit Scope', srcNode.unit_id || 'U1', tgtNode.unit_id || 'U2'],
            ['Exam Link', edge.concept_pair, edge.rule || edge.why_link_matters]
          ]
        };
      }
    }

    let linkedUids = Array.isArray(edge.linked_q_uids) ? [...edge.linked_q_uids] : [];
    if (!linkedUids.length) {
      const smMatch = smDiscList.find(
        (de) =>
          (de.unit_id === srcNode.unit_id || de.unit_id === tgtNode.unit_id) &&
          Array.isArray(de.qids) &&
          de.qids.length
      );
      if (smMatch) linkedUids = [...smMatch.qids];
    }
    if (!linkedUids.length && questions.length) {
      const unitMatched = questions
        .filter((q) => q.unit_id === srcNode.unit_id || q.unit_id === tgtNode.unit_id)
        .slice(0, 3)
        .map((q) => q.q_uid || q.qid)
        .filter(Boolean);
      linkedUids = unitMatched;
    }

    edges.push({
      ...edge,
      kind,
      srcNode,
      tgtNode,
      differential_table: diffTable,
      linked_q_uids: linkedUids
    });
  }

  return {
    hubTitle: smap.subject_code || pack?.subject_code || 'ATLAS',
    totalPyqs: smap.stats?.questions || questions.length || 0,
    subjectColor: pack?.subject_meta?.color || '#A04000',
    nodes,
    edges
  };
}

function edgeColor(kind, srcColor) {
  if (kind === 'contra') return '#C0392B';
  if (kind === 'lookalike') return '#884EA0';
  return srcColor || '#117A65';
}

export function renderConstellationGraph(svgEl, inspectorEl, pack, opts = {}) {
  if (!svgEl || !pack) return null;

  const data = normalizeGraphData(pack);
  const questions = Array.isArray(pack.questions) ? pack.questions : [];
  const qByUid = new Map();
  for (const q of questions) {
    const uid = q.q_uid || q.qid;
    if (uid) qByUid.set(String(uid), q);
  }

  const state = {
    filter: 'all',
    selectedEdgeId: data.edges[0]?.edge_id || null,
    scale: 1,
    tx: 0,
    ty: 0
  };

  svgEl.setAttribute('viewBox', '0 0 760 460');

  const stage = svgEl.closest?.('.graph-stage');
  const toolbarEl = opts.toolbarEl || stage?.querySelector?.('.graph-toolbar') || null;

  function applyTransform() {
    const vp = svgEl.querySelector?.('[data-viewport]');
    if (vp) {
      vp.setAttribute('transform', `translate(${state.tx.toFixed(1)}, ${state.ty.toFixed(1)}) scale(${state.scale.toFixed(2)})`);
    }
  }

  function applyFilter(filterKind) {
    state.filter = filterKind || 'all';
    const highThreshold = Number(opts.highYieldThreshold) || 10;
    const lines = svgEl.querySelectorAll?.('.edge-hit') || [];
    for (const line of lines) {
      const kind = line.dataset?.kind || line.getAttribute?.('data-kind') || 'high';
      const pyq = Number(line.dataset?.pyq || line.getAttribute?.('data-pyq') || 0);
      const visible =
        state.filter === 'all' ||
        (state.filter === 'high' && (kind === 'high' || pyq >= highThreshold)) ||
        (state.filter === 'contra' && kind === 'contra');
      if (line.style) {
        line.style.opacity = visible ? '0.9' : '0.12';
      }
      line.setAttribute?.('data-filtered-out', visible ? '0' : '1');
    }
    if (toolbarEl) {
      const fBtns = toolbarEl.querySelectorAll?.('[data-filter]') || [];
      for (const b of fBtns) {
        b.classList?.toggle('active', b.dataset?.filter === state.filter);
      }
    }
  }

  function resolveEdgeQuestions(edge) {
    const resolved = [];
    const seen = new Set();
    for (const uid of edge.linked_q_uids || []) {
      const q = qByUid.get(String(uid));
      if (q && !seen.has(uid)) {
        seen.add(uid);
        resolved.push(q);
      }
    }
    if (!resolved.length && questions.length) {
      const uA = edge.srcNode?.unit_id;
      const uB = edge.tgtNode?.unit_id;
      for (const q of questions) {
        if (q.unit_id === uA || q.unit_id === uB) {
          resolved.push(q);
          if (resolved.length >= 3) break;
        }
      }
    }
    return resolved;
  }

  function renderMiniDrill(drillContainer, edge) {
    const matched = resolveEdgeQuestions(edge);
    if (!matched.length) {
      drillContainer.innerHTML = `<div class="mini-q"><div class="mini-q-stem">No linked MCQs cached in this pack for this edge yet.</div></div>`;
      return;
    }

    const cardsHtml = matched
      .map((q, idx) => {
        const uid = q.q_uid || q.qid || `drill_${idx}`;
        const correct = String(q.correct || 'a').toLowerCase();
        const optsHtml = (q.options || [])
          .map(
            (o) =>
              `<li data-label="${escapeHtml(String(o.label || '').toLowerCase())}"><strong>${escapeHtml(String(o.label || '').toLowerCase())})</strong> ${escapeHtml(o.text || '')}</li>`
          )
          .join('');
        return `
          <div class="mini-q" data-q-uid="${escapeHtml(uid)}" data-correct="${escapeHtml(correct)}">
            <div class="mini-q-stem">Q${idx + 1}. ${escapeHtml(q.stem || q.stem_text || '')}</div>
            <ul class="mini-q-opts">${optsHtml}</ul>
            <div class="mini-q-expl" hidden>
              <strong>Answer: ${escapeHtml(correct.toUpperCase())}</strong>
              <div>${sanitizeRichHtml(q.explanation_html || '')}</div>
            </div>
          </div>
        `;
      })
      .join('');

    drillContainer.innerHTML = `
      <div class="mini-drill-box">
        <div style="font-family:var(--mono);font-size:11px;color:#76d7c4;margin-bottom:8px">
          LINKED MCQ MINI-DRILL &middot; ${matched.length} ITEM${matched.length === 1 ? '' : 'S'}
        </div>
        ${cardsHtml}
      </div>
    `;

    const qCards = drillContainer.querySelectorAll?.('.mini-q') || [];
    for (const card of qCards) {
      let locked = false;
      const uid = card.dataset?.qUid || card.getAttribute?.('data-q-uid');
      const qObj = qByUid.get(uid) || matched.find((m) => (m.q_uid || m.qid) === uid);
      const correct = card.dataset?.correct || card.getAttribute?.('data-correct');
      const items = card.querySelectorAll?.('.mini-q-opts li') || [];
      for (const li of items) {
        li.addEventListener('click', () => {
          if (locked) return;
          locked = true;
          const pick = li.dataset?.label || li.getAttribute?.('data-label');
          const isCorrect = pick === correct;
          for (const x of items) {
            const lbl = x.dataset?.label || x.getAttribute?.('data-label');
            if (lbl === correct) x.classList?.add('correct');
            else if (x === li) x.classList?.add('wrong');
          }
          const explEl = card.querySelector?.('.mini-q-expl');
          if (explEl) explEl.hidden = false;
          if (typeof opts.onAnswerMCQ === 'function' && qObj) {
            opts.onAnswerMCQ(qObj, pick, isCorrect);
          }
        });
      }
    }
  }

  function selectEdge(edgeId) {
    const edge = data.edges.find((e) => e.edge_id === edgeId) || data.edges[0];
    if (!edge) return;
    state.selectedEdgeId = edge.edge_id;

    const lines = svgEl.querySelectorAll?.('.edge-hit') || [];
    for (const line of lines) {
      const id = line.dataset?.edgeId || line.getAttribute?.('data-edge-id');
      line.classList?.toggle('selected', id === edge.edge_id);
    }

    if (!inspectorEl) return;

    const kindLabel = edge.kind === 'contra' ? 'FATAL CONTRAINDICATION' : 'HIGH-YIELD DISCRIMINATION';
    const badgeText = edge.badge || `${kindLabel} · ${edge.pyq_count} PYQ HITS`;
    const ruleText = edge.rule || edge.why_link_matters || 'Discriminate mechanisms before selecting first-line therapy.';

    const tbl = edge.differential_table;
    let tableHtml = '';
    if (tbl && Array.isArray(tbl.columns) && Array.isArray(tbl.rows) && tbl.rows.length) {
      const ths = tbl.columns.map((c) => `<th>${escapeHtml(c)}</th>`).join('');
      const trs = tbl.rows
        .map((r) => `<tr>${r.map((cell) => `<td>${escapeHtml(cell)}</td>`).join('')}</tr>`)
        .join('');
      tableHtml = `<table class="diff-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table>`;
    }

    const linkedCount = resolveEdgeQuestions(edge).length;

    inspectorEl.innerHTML = `
      <div class="ei-badge" id="eiBadge">${escapeHtml(badgeText)}</div>
      <h3 id="eiTitle">${escapeHtml(edge.concept_pair)}</h3>
      <p class="ei-body" id="eiBody">${escapeHtml(edge.why_link_matters)}</p>
      <div class="ei-rule" id="eiRule">${escapeHtml(ruleText)}</div>
      ${tableHtml}
      <button type="button" class="mini-drill-btn" data-action="launch-mini-drill" data-edge-id="${escapeHtml(edge.edge_id)}">
        &#9889; Launch Linked MCQ Mini-Drill (${linkedCount} Q${linkedCount === 1 ? '' : 's'})
      </button>
      <div id="edgeMiniDrill"></div>
    `;

    const drillBtn = inspectorEl.querySelector?.('[data-action="launch-mini-drill"]');
    const drillBox = inspectorEl.querySelector?.('#edgeMiniDrill');
    if (drillBtn && drillBox) {
      drillBtn.addEventListener('click', () => renderMiniDrill(drillBox, edge));
    }
  }

  // Render SVG graph
  const spokesHtml = data.nodes
    .map(
      (n) =>
        `<line x1="380" y1="230" x2="${n.x}" y2="${n.y}" stroke="#2b2b44" stroke-width="1.3" stroke-dasharray="3 3" />`
    )
    .join('');

  const edgesHtml = data.edges
    .map((e) => {
      const col = edgeColor(e.kind, e.srcNode.color);
      const selCls = e.edge_id === state.selectedEdgeId ? 'edge-hit selected' : 'edge-hit';
      return `<line class="${selCls}" data-edge-id="${escapeHtml(e.edge_id)}" data-edge="${escapeHtml(e.edge_id)}" data-kind="${escapeHtml(e.kind)}" data-pyq="${e.pyq_count}" x1="${e.srcNode.x}" y1="${e.srcNode.y}" x2="${e.tgtNode.x}" y2="${e.tgtNode.y}" stroke="${escapeHtml(col)}" stroke-width="2.8" opacity="0.9" tabindex="0" role="button" aria-label="${escapeHtml(e.concept_pair)}" />`;
    })
    .join('');

  const nodesHtml = data.nodes
    .map(
      (n) => `
      <g class="node-hit" data-node-id="${escapeHtml(n.id)}" tabindex="0" role="button" aria-label="${escapeHtml(n.label)}">
        <circle cx="${n.x}" cy="${n.y}" r="${n.radius}" fill="#14141f" stroke="${escapeHtml(n.color)}" stroke-width="2.5" />
        <text x="${n.x}" y="${n.y - 3}" text-anchor="middle" fill="#ffffff" font-family="ui-monospace, monospace" font-size="11" font-weight="700">${escapeHtml(n.unit_id || n.id)}</text>
        <text x="${n.x}" y="${n.y + 13}" text-anchor="middle" fill="#cfd7e2" font-family="sans-serif" font-size="10">${escapeHtml(trimClean(n.label, 18))}</text>
      </g>`
    )
    .join('');

  svgEl.innerHTML = `
    <defs>
      <radialGradient id="medatlasHubGrad">
        <stop offset="0%" stop-color="${escapeHtml(data.subjectColor)}" stop-opacity="0.45"/>
        <stop offset="100%" stop-color="#14141f"/>
      </radialGradient>
    </defs>
    <g data-viewport="1" transform="translate(0, 0) scale(1)">
      ${spokesHtml}
      ${edgesHtml}
      <circle cx="380" cy="230" r="54" fill="url(#medatlasHubGrad)" stroke="${escapeHtml(data.subjectColor)}" stroke-width="2"/>
      <text x="380" y="226" text-anchor="middle" fill="#ffffff" font-family="Georgia, serif" font-size="16" font-weight="700">${escapeHtml(data.hubTitle)}</text>
      <text x="380" y="245" text-anchor="middle" fill="#9aa5b4" font-family="ui-monospace, monospace" font-size="10">${data.totalPyqs} PYQs</text>
      ${nodesHtml}
    </g>
  `;

  // Bind edge clicks & keyboard
  const edgeEls = svgEl.querySelectorAll?.('.edge-hit') || [];
  for (const el of edgeEls) {
    const id = el.dataset?.edgeId || el.getAttribute?.('data-edge-id');
    el.addEventListener('click', (ev) => {
      ev.stopPropagation?.();
      selectEdge(id);
    });
    el.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        selectEdge(id);
      }
    });
  }

  // Bind node clicks -> select first connected edge
  const nodeEls = svgEl.querySelectorAll?.('.node-hit') || [];
  for (const el of nodeEls) {
    const nodeId = el.dataset?.nodeId || el.getAttribute?.('data-node-id');
    el.addEventListener('click', (ev) => {
      ev.stopPropagation?.();
      const connected = data.edges.find((e) => e.source === nodeId || e.target === nodeId);
      if (connected) selectEdge(connected.edge_id);
    });
  }

  // Bind zoom & filter toolbar
  if (toolbarEl && !toolbarEl.__graphBound) {
    toolbarEl.__graphBound = true;
    toolbarEl.addEventListener('click', (ev) => {
      const fBtn = ev.target?.closest?.('[data-filter]') || (ev.target?.dataset?.filter ? ev.target : null);
      if (fBtn) {
        svgEl.__graphController?.applyFilter(fBtn.dataset.filter);
        return;
      }
      const zBtn = ev.target?.closest?.('[data-zoom]') || (ev.target?.dataset?.zoom ? ev.target : null);
      if (zBtn) {
        const z = zBtn.dataset.zoom;
        svgEl.__graphController?.zoomAction(z);
      }
    });
  }

  function zoomAction(action) {
    if (action === 'in') state.scale = Math.min(2.6, state.scale + 0.2);
    else if (action === 'out') state.scale = Math.max(0.6, state.scale - 0.2);
    else if (action === 'reset') {
      state.scale = 1;
      state.tx = 0;
      state.ty = 0;
    }
    applyTransform();
  }

  // Wheel zoom & pointer drag pan
  if (!svgEl.__panZoomBound) {
    svgEl.__panZoomBound = true;
    let dragging = false;
    let startX = 0;
    let startY = 0;
    let originTx = 0;
    let originTy = 0;

    svgEl.addEventListener('wheel', (ev) => {
      ev.preventDefault?.();
      const delta = ev.deltaY > 0 ? -0.1 : 0.1;
      state.scale = Math.max(0.6, Math.min(2.6, state.scale + delta));
      applyTransform();
    }, { passive: false });

    svgEl.addEventListener('pointerdown', (ev) => {
      if (ev.target?.classList?.contains('edge-hit') || ev.target?.closest?.('.node-hit')) return;
      dragging = true;
      startX = ev.clientX || 0;
      startY = ev.clientY || 0;
      originTx = state.tx;
      originTy = state.ty;
    });

    svgEl.addEventListener('pointermove', (ev) => {
      if (!dragging) return;
      state.tx = originTx + ((ev.clientX || 0) - startX);
      state.ty = originTy + ((ev.clientY || 0) - startY);
      applyTransform();
    });

    const endDrag = () => {
      dragging = false;
    };
    svgEl.addEventListener('pointerup', endDrag);
    svgEl.addEventListener('pointerleave', endDrag);
  }

  const controller = {
    selectEdge,
    applyFilter,
    zoomAction,
    getState: () => ({ ...state, edgeCount: data.edges.length, nodeCount: data.nodes.length })
  };
  svgEl.__graphController = controller;

  if (data.edges.length > 0) {
    selectEdge(data.edges[0].edge_id);
  } else if (inspectorEl) {
    inspectorEl.innerHTML = `<div class="ei-badge">NO EDGES</div><h3>Constellation Graph Empty</h3><p class="ei-body">No discrimination edges are compiled in this subject pack yet.</p>`;
  }

  return controller;
}

export default renderConstellationGraph;
