/* MedAtlas OS — Light Dual-Track Study View (#view-study: Full Visual <-> Rapid Revision) */

import { MedAtlasStorage, escapeHtml, sanitizeRichHtml, trimClean } from './storage.js';
import { renderDecisionTree } from './decision_tree.js';

function collectAllSubmodules(pack) {
  const list = [];
  const seen = new Set();
  const pushSm = (sm) => {
    if (!sm || typeof sm !== 'object') return;
    const key = `${sm.unit_id || ''}::${sm.sm_id || ''}`;
    if (seen.has(key)) return;
    seen.add(key);
    list.push(sm);
  };
  if (Array.isArray(pack?.submodules)) {
    for (const sm of pack.submodules) pushSm(sm);
  }
  if (Array.isArray(pack?.units)) {
    for (const u of pack.units) {
      if (Array.isArray(u?.submodules)) {
        for (const sm of u.submodules) pushSm(sm);
      }
    }
  }
  return list;
}

function collectAllDecisionTrees(pack) {
  const list = [];
  if (Array.isArray(pack?.decision_trees)) {
    for (const dt of pack.decision_trees) if (dt) list.push(dt);
  }
  if (Array.isArray(pack?.units)) {
    for (const u of pack.units) {
      if (Array.isArray(u?.decision_trees)) {
        for (const dt of u.decision_trees) if (dt) list.push(dt);
      }
    }
  }
  return list;
}

function smAnchorId(sm) {
  const unitPart = String(sm.unit_id || 'u').toLowerCase().replace(/[^a-z0-9]+/g, '');
  const smPart = String(sm.sm_id || 'sm01').toLowerCase().replace(/[^a-z0-9]+/g, '');
  return `${unitPart}_${smPart}`;
}

export async function renderStudyView(containerEl, pack, opts = {}) {
  if (!containerEl) return null;

  const isRapid = Boolean(opts.rapidMode);
  containerEl.classList?.toggle('rapid-mode', isRapid);

  if (!pack || !pack.subject_map) {
    containerEl.innerHTML = `
      <main style="padding:32px 24px">
        <div class="empty-pack-card">
          <h2>No Subject Pack Loaded</h2>
          <p>Install a Tier 1 Subject Pack from the Module Pack Manager or select an installed subject to enter Full Visual or Rapid Revision mode.</p>
          <div class="empty-pack-actions">
            <button type="button" class="btn-primary" data-action="open-pack-manager">Open Module Pack Manager</button>
          </div>
        </div>
      </main>
    `;
    return null;
  }

  const smap = pack.subject_map;
  const meta = pack.subject_meta || {};
  const units = Array.isArray(smap.units) ? smap.units : [];
  const allSubmodules = collectAllSubmodules(pack);
  const allTrees = collectAllDecisionTrees(pack);
  const allQuestions = Array.isArray(pack.questions) ? pack.questions : [];
  const storage = opts.storage || MedAtlasStorage;
  const tier2Cached = await storage.hasTier2Pack(pack.slug);

  const selectedUnitId = opts.unitId && opts.unitId !== 'ALL' ? opts.unitId : 'ALL';
  const activeUnit = units.find((u) => u.unit_id === selectedUnitId) || null;

  const visibleSubmodules =
    selectedUnitId === 'ALL'
      ? allSubmodules
      : allSubmodules.filter((sm) => sm.unit_id === selectedUnitId);

  const visibleQuestions =
    selectedUnitId === 'ALL'
      ? allQuestions
      : allQuestions.filter((q) => q.unit_id === selectedUnitId);

  // Build Unit Switcher pills
  const unitPillsHtml = [
    `<button type="button" class="unit-pill-btn ${selectedUnitId === 'ALL' ? 'active' : ''}" data-unit-filter="ALL">All Units (${units.length})</button>`,
    ...units.map(
      (u) =>
        `<button type="button" class="unit-pill-btn ${selectedUnitId === u.unit_id ? 'active' : ''}" data-unit-filter="${escapeHtml(u.unit_id)}">${escapeHtml(u.unit_id)}</button>`
    )
  ].join('');

  const navLinksHtml = visibleSubmodules
    .map((sm) => {
      const anchor = smAnchorId(sm);
      return `<a href="#${escapeHtml(anchor)}" data-nav-sm="${escapeHtml(sm.sm_id)}"><span class="sm-num">${escapeHtml(sm.sm_id)}</span><span>${escapeHtml(sm.title)}</span></a>`;
    })
    .join('');

  const modeLabel = isRapid ? 'Rapid Revision (~32%)' : 'Full Visual Study';
  const heroTitle = activeUnit ? activeUnit.title : `${smap.subject_name || meta.name} — Complete Study`;
  const heroMech = activeUnit ? activeUnit.tagline : smap.subtitle || 'System-unit synthesis & canonical PYQ traps';

  // Render Sub-Modules
  const sectionsHtml = visibleSubmodules
    .map((sm) => {
      const anchor = smAnchorId(sm);
      const cbmeTags = (sm.cbme_codes || [])
        .map((c) => `<span class="tag cbme">${escapeHtml(c)}</span>`)
        .join('');

      const introHtml =
        Array.isArray(sm.intro_paragraphs) && sm.intro_paragraphs.length
          ? `<div class="sm-intro visual-only">${sm.intro_paragraphs.map((p) => `<p>${escapeHtml(p)}</p>`).join('')}</div>`
          : '';

      const core = sm.irreducible_core || {};
      const flowSteps = Array.isArray(core.summary_flow) ? core.summary_flow : [];
      const flowHtml = flowSteps.length
        ? `<div class="flow">${flowSteps
            .map((step) => {
              const tone = step.tone && step.tone !== 'default' ? ` ${escapeHtml(step.tone)}` : '';
              const sub = step.sublabel ? `<br><small>${escapeHtml(step.sublabel)}</small>` : '';
              return `<div class="flow-step${tone}">${escapeHtml(step.label)}${sub}</div>`;
            })
            .join('<div class="flow-arrow">&rarr;</div>')}</div>`
        : '';

      const tablesHtml = (core.tables || [])
        .map((tbl) => {
          const ths = (tbl.columns || []).map((c) => `<th>${escapeHtml(c)}</th>`).join('');
          const trs = (tbl.rows || [])
            .map((row) => `<tr>${row.map((cell) => `<td>${escapeHtml(cell)}</td>`).join('')}</tr>`)
            .join('');
          return `<h4>${escapeHtml(tbl.heading || '')}</h4><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table>`;
        })
        .join('');

      const kvsHtml = (core.kv_blocks || [])
        .map((kvb) => {
          const pairs = (kvb.pairs || [])
            .map((p) => `<div class="k">${escapeHtml(p.key)}</div><div>${escapeHtml(p.value)}</div>`)
            .join('');
          return `<h4>${escapeHtml(kvb.heading || '')}</h4><div class="kv">${pairs}</div>`;
        })
        .join('');

      const alertsHtml = (core.examined_alerts || [])
        .map((a) => `<div class="legacy">EXAMINED POINT &mdash; ${escapeHtml(a)}</div>`)
        .join('');

      const rxRows = sm.pharmacology_or_interventions || [];
      const rxHtml = rxRows.length
        ? `
        <div class="box rx">
          <div class="box-header">
            <span class="visual-label">&#128138; Interventions &amp; Pharmacology</span>
            <span class="rapid-label">&#128138; Rx</span>
          </div>
          <div class="box-body">
            <table>
              <thead><tr><th>Agent / Intervention</th><th>Clinical Role</th><th>Caution / Contraindication</th></tr></thead>
              <tbody>
                ${rxRows
                  .map(
                    (r) =>
                      `<tr><td><strong>${escapeHtml(r.agent_or_procedure)}</strong></td><td>${escapeHtml(r.role)}</td><td>${escapeHtml(r.caution_or_contraindication)}</td></tr>`
                  )
                  .join('')}
              </tbody>
            </table>
          </div>
        </div>`
        : '';

      const bridgeHtml =
        Array.isArray(sm.clinical_bridge) && sm.clinical_bridge.length
          ? `
        <div class="box bridge visual-only">
          <div class="box-header">&#127973; The Clinical Bridge</div>
          <div class="box-body"><ul>${sm.clinical_bridge.map((b) => `<li>${escapeHtml(b)}</li>`).join('')}</ul></div>
        </div>`
          : '';

      const trapsHtml =
        Array.isArray(sm.pyq_traps) && sm.pyq_traps.length
          ? `
        <div class="box pyq">
          <div class="box-header">
            <span class="visual-label">&#9888; The PYQ Trap</span>
            <span class="rapid-label">&#9888; Traps</span>
          </div>
          <div class="box-body">
            ${sm.pyq_traps
              .map(
                (t) =>
                  `<p><strong>${escapeHtml(t.trap_title)}</strong>${t.is_negative_stem ? ' <span class="tag cert">NEGATIVE STEM</span>' : ''} &mdash; ${escapeHtml(t.discriminator_rule)}</p>`
              )
              .join('')}
          </div>
        </div>`
          : '';

      const foodHtml =
        Array.isArray(sm.food_for_thought) && sm.food_for_thought.length
          ? `
        <div class="box food visual-only">
          <div class="box-header">&#128161; First-Principles Insight</div>
          <div class="box-body">${sm.food_for_thought.map((f) => `<p>${escapeHtml(f)}</p>`).join('')}</div>
        </div>`
          : '';

      const pearlHtml = sm.clinical_pearl
        ? `
        <div class="box pearl">
          <div class="box-header">
            <span class="visual-label">&#128142; Clinical Pearl</span>
            <span class="rapid-label">&#128142; Pearl</span>
          </div>
          <div class="box-body"><p>${escapeHtml(sm.clinical_pearl)}</p></div>
        </div>`
        : '';

      const mn = sm.mnemonic || {};
      const mnPairs = (mn.mappings || [])
        .map((m) => `<div class="k">${escapeHtml(m.token)}</div><div>${escapeHtml(m.meaning)}</div>`)
        .join('');
      const mnemonicHtml = mn.phrase
        ? `
        <div class="box mnemonic">
          <div class="box-header">
            <span class="visual-label">&#129504; Mnemonic</span>
            <span class="rapid-label">&#129504; Mnemonic</span>
          </div>
          <div class="box-body">
            <p><strong>&ldquo;${escapeHtml(mn.phrase)}&rdquo;</strong></p>
            ${mn.imagery ? `<p>${escapeHtml(mn.imagery)}</p>` : ''}
            ${mnPairs ? `<div class="kv">${mnPairs}</div>` : ''}
          </div>
        </div>`
        : '';

      const sc = sm.clinical_scenario;
      const scenHtml = sc?.title
        ? `
        <div class="scenario visual-only">
          <div class="scenario-badge">&#127973; Clinical Scenario &mdash; ${escapeHtml(sm.sm_id)}</div>
          <h3>${escapeHtml(sc.title)}</h3>
          ${(sc.vignette_paragraphs || []).map((p) => `<p>${escapeHtml(p)}</p>`).join('')}
          <div class="answer">
            <p><strong>${escapeHtml(sc.resolution_headline || '')}</strong></p>
            ${(sc.resolution_paragraphs || []).map((p) => `<p>${escapeHtml(p)}</p>`).join('')}
          </div>
        </div>`
        : '';

      const xrefHtml =
        Array.isArray(sm.cross_references) && sm.cross_references.length
          ? `<div class="xref visual-only">CROSS-REFERENCE &rarr; ${sm.cross_references.map((x) => escapeHtml(x)).join(' &middot; ')}</div>`
          : '';

      const matchingTrees = allTrees.filter(
        (dt) =>
          (dt.sm_id === sm.sm_id && (!dt.unit_id || dt.unit_id === sm.unit_id)) ||
          (!dt.sm_id && dt.unit_id === sm.unit_id)
      );
      const dtSlotsHtml = matchingTrees
        .map(
          (dt, idx) =>
            `<div class="decision-tree-box visual-only" data-dt-mount="${escapeHtml(dt.tree_id || `${anchor}_dt_${idx}`)}"></div>`
        )
        .join('');

      return `
        <section class="sm-section" id="${escapeHtml(anchor)}" data-unit-id="${escapeHtml(sm.unit_id || '')}" data-sm-id="${escapeHtml(sm.sm_id || '')}">
          <div class="sm-header">
            <div class="sm-num-big">${escapeHtml(sm.unit_id || '')} &middot; ${escapeHtml(sm.sm_id)}</div>
            <div class="sm-title">${escapeHtml(sm.title)}</div>
            <div>${cbmeTags}</div>
          </div>
          <div class="sm-essence">${escapeHtml(sm.essence || '')}</div>
          ${introHtml}
          <div class="box core">
            <div class="box-header">
              <span class="visual-label">&#128300; The Irreducible Core</span>
              <span class="rapid-label">&#128300; Core</span>
            </div>
            <div class="box-body">${flowHtml}${tablesHtml}${kvsHtml}${alertsHtml}</div>
          </div>
          ${dtSlotsHtml}
          ${rxHtml}
          ${bridgeHtml}
          ${trapsHtml}
          ${foodHtml}
          ${pearlHtml}
          ${mnemonicHtml}
          ${scenHtml}
          ${xrefHtml}
        </section>
      `;
    })
    .join('');

  // Revoke any previously allocated Tier 2 object URLs for this container
  if (Array.isArray(containerEl.__tier2ObjectUrls)) {
    for (const u of containerEl.__tier2ObjectUrls) {
      try {
        globalThis.URL?.revokeObjectURL?.(u);
      } catch (_e) {
        // Ignore
      }
    }
  }
  const createdObjectUrls = [];
  containerEl.__tier2ObjectUrls = createdObjectUrls;

  // Render #selftest quiz bank
  const tier2AssetMap = new Map();
  if (tier2Cached) {
    for (const q of visibleQuestions) {
      for (const h of q.media_hashes || []) {
        const asset = await storage.getTier2Asset(h);
        if (asset) tier2AssetMap.set(h, asset);
      }
    }
  }

  const resolveTier2Src = (asset) => {
    if (!asset) return '';
    if (typeof Blob !== 'undefined' && asset instanceof Blob && !asset.url) {
      if (typeof globalThis.URL?.createObjectURL === 'function') {
        const u = globalThis.URL.createObjectURL(asset);
        createdObjectUrls.push(u);
        return u;
      }
      return '';
    }
    if (
      (asset instanceof Uint8Array || asset instanceof ArrayBuffer || ArrayBuffer.isView(asset)) &&
      typeof Blob !== 'undefined' &&
      typeof globalThis.URL?.createObjectURL === 'function'
    ) {
      const u = globalThis.URL.createObjectURL(new Blob([asset], { type: 'image/webp' }));
      createdObjectUrls.push(u);
      return u;
    }
    if (asset.blob && !asset.url && typeof Blob !== 'undefined' && typeof globalThis.URL?.createObjectURL === 'function') {
      const b = asset.blob instanceof Blob ? asset.blob : new Blob([asset.blob], { type: asset.mimeType || 'image/webp' });
      const u = globalThis.URL.createObjectURL(b);
      createdObjectUrls.push(u);
      return u;
    }
    if (typeof asset.url === 'string' && asset.url) {
      if (asset.cached === false && globalThis.navigator?.onLine === false) {
        return '';
      }
      return asset.url;
    }
    return '';
  };

  const qCardsHtml = visibleQuestions
    .map((q, idx) => {
      const uid = q.q_uid || q.qid || `q_${idx + 1}`;
      const correct = String(q.correct || 'a').toLowerCase();
      const hasImage = Boolean(q.flags?.has_image || (Array.isArray(q.media_hashes) && q.media_hashes.length > 0));
      const tags = [
        `<span class="tag cbme">${escapeHtml(q.sm_id || q.unit_id || pack.subject_code)}</span>`,
        q.topic_hint ? `<span class="tag">${escapeHtml(q.topic_hint)}</span>` : '',
        q.institute ? `<span class="tag">${escapeHtml(String(q.institute).toUpperCase())}</span>` : '',
        q.flags?.negative_stem
          ? '<span class="tag cert">NEGATIVE STEM</span>'
          : '',
        q.flags?.superlative
          ? '<span class="tag" style="background:#FEF9E7;border-color:#D4AC0D;color:#7D6608">SUPERLATIVE</span>'
          : ''
      ]
        .filter(Boolean)
        .join('');

      let figureHtml = '';
      if (hasImage && tier2Cached && q.media_hashes?.length) {
        const asset = tier2AssetMap.get(q.media_hashes[0]);
        const src = resolveTier2Src(asset);
        if (src) {
          figureHtml = `<div class="q-figure"><img src="${escapeHtml(src)}" alt="Clinical question figure" loading="lazy"></div>`;
        }
      }
      const noImgClass = hasImage && (!tier2Cached || !figureHtml) ? ' noimg' : '';

      const optsLi = (q.options || [])
        .map(
          (o) =>
            `<li data-l="${escapeHtml(String(o.label || '').toLowerCase())}"><span class="lt">${escapeHtml(String(o.label || '').toLowerCase())})</span>${escapeHtml(o.text || '')}</li>`
        )
        .join('');

      const conceptPillsHtml = (q.concept_tags || [])
        .map((ct) => {
          const bridges = Array.isArray(ct.subjects) && ct.subjects.length > 1 ? ` · ${ct.subjects.join('↔')}` : '';
          return `<span class="tag cbme" title="Cross-linked concept">${escapeHtml(ct.label)}${escapeHtml(bridges)}</span>`;
        })
        .join('');

      const relatedHtml = Array.isArray(q.related_mcqs) && q.related_mcqs.length
        ? `<div class="xref" style="margin-top:12px"><strong>CROSS-LINKED MCQs &rarr;</strong> ${q.related_mcqs
            .map(
              (rm) =>
                `<button type="button" class="tag" style="cursor:pointer" data-action="jump-cross-mcq" data-subject-code="${escapeHtml(rm.subject_code)}" data-q-uid="${escapeHtml(rm.q_uid)}" title="${escapeHtml(rm.stem_preview || '')}">[${escapeHtml(rm.subject_code)}] ${escapeHtml(rm.shared_concept)}: ${escapeHtml(trimClean(rm.stem_preview || '', 52))}</button>`
            )
            .join(' ')}</div>`
        : '';

      return `
        <div class="q${noImgClass}" data-key="${escapeHtml(correct)}" data-q-uid="${escapeHtml(uid)}">
          <div class="q-top"><div class="q-n">Q${idx + 1}</div><div class="q-stem">${escapeHtml(q.stem || q.stem_text || '')}</div></div>
          <div class="q-tags">${tags}${conceptPillsHtml}</div>
          ${figureHtml}
          <ul class="q-opts">${optsLi}</ul>
          <div class="q-ans">
            <b>Answer: ${escapeHtml(correct.toUpperCase())}</b>
            <div class="expl">${sanitizeRichHtml(q.explanation_html || '')}</div>
            ${relatedHtml}
          </div>
        </div>
      `;
    })
    .join('');

  const selfTestHtml = visibleQuestions.length
    ? `
      <section class="sm-section visual-only" id="selftest" style="border-bottom:none">
        <div class="quiz-wrap">
          <div class="quiz-head">
            <h2>&#128221; Self-Test Bank &mdash; ${visibleQuestions.length} Canonical Questions</h2>
            <p>Watermark-sanitized Marrow Tier-1 weighted MCQs. Answering updates FSRS v5 retention &amp; Trap Radar.</p>
          </div>
          <div class="quiz-bar">
            <button type="button" id="qreveal">Reveal all answers</button>
            <button type="button" id="qhide">Hide answers</button>
            <button type="button" id="qreset">Reset</button>
            <span class="quiz-score" id="qscore">Not started</span>
          </div>
          ${qCardsHtml}
        </div>
      </section>
    `
    : '';

  containerEl.innerHTML = `
    <aside id="sidebar">
      <div class="subject-title">
        <span id="studyModeLabel">${escapeHtml(meta.name || smap.subject_name)} &middot; ${escapeHtml(modeLabel)}</span>
        <strong>${escapeHtml(activeUnit ? `${activeUnit.unit_id} — ${activeUnit.title}` : 'All System Units')}</strong>
      </div>
      <div class="unit-switcher">${unitPillsHtml}</div>
      <nav>
        <div class="navsec">Sub-Modules</div>
        ${navLinksHtml}
        ${visibleQuestions.length ? '<div class="navsec visual-only">Assessment</div><a href="#selftest" class="visual-only"><span class="sm-num">TEST</span><span>Self-Test Bank</span></a>' : ''}
      </nav>
    </aside>
    <main id="studyContent">
      <div class="hero">
        <div class="badge" id="heroModeBadge">${escapeHtml(selectedUnitId === 'ALL' ? `${units.length} System Units` : selectedUnitId)} &nbsp;&middot;&nbsp; ${escapeHtml(modeLabel)}</div>
        <div class="hero-emoji">${escapeHtml(meta.emoji || '📘')}</div>
        <h1 id="heroTitle">${escapeHtml(heroTitle)}${isRapid ? ' — Rapid Revision' : ''}</h1>
        <div class="mech">"${escapeHtml(heroMech)}"</div>
        <p>${escapeHtml(smap.subtitle || '')}</p>
        <div class="meta">
          <span id="densityMeta">${isRapid ? '~32% Exam-Sprint Density' : '100% Full Narrative + Scenarios'}</span>
          <span>${visibleSubmodules.length} Sub-Modules</span>
          <span>${visibleQuestions.length} Canonical Qs</span>
          <span>${tier2Cached ? 'Tier 2 Images Cached' : 'Tier 1 Offline (.q.noimg fallback)'}</span>
        </div>
      </div>
      <div class="wrap">
        ${sectionsHtml}
        ${selfTestHtml}
      </div>
    </main>
    <a href="#" class="toplink" title="Back to top">&uarr;</a>
  `;

  // Mount interactive Decision Trees
  const treeMap = new Map(allTrees.map((dt, idx) => [dt.tree_id || `dt_${idx}`, dt]));
  const dtContainers = containerEl.querySelectorAll?.('[data-dt-mount]') || [];
  for (const box of dtContainers) {
    const id = box.dataset?.dtMount || box.getAttribute?.('data-dt-mount');
    const tree = treeMap.get(id) || allTrees.find((t) => id && id.includes(t.sm_id || ''));
    if (tree) {
      renderDecisionTree(box, tree);
    }
  }

  // Unit switcher events
  const unitBtns = containerEl.querySelectorAll?.('[data-unit-filter]') || [];
  for (const btn of unitBtns) {
    btn.addEventListener('click', () => {
      const uid = btn.dataset?.unitFilter || btn.getAttribute?.('data-unit-filter');
      if (typeof opts.onChangeUnit === 'function') {
        opts.onChangeUnit(uid);
      }
    });
  }

  // IntersectionObserver scrollspy
  if (typeof globalThis.IntersectionObserver === 'function') {
    const sections = containerEl.querySelectorAll?.('.sm-section') || [];
    const links = containerEl.querySelectorAll?.('#sidebar nav a') || [];
    if (sections.length && links.length) {
      const obs = new globalThis.IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (entry.isIntersecting) {
              for (const l of links) l.classList?.remove('active');
              const activeLink = containerEl.querySelector?.(`#sidebar nav a[href="#${entry.target.id}"]`);
              activeLink?.classList?.add('active');
            }
          }
        },
        { threshold: 0.2, rootMargin: '-10% 0px -60% 0px' }
      );
      for (const s of sections) obs.observe(s);
    }
  }

  // Self-Test Quiz Engine (Reveal, Hide, Reset, single-attempt lock, live #qscore, FSRS + Trap update)
  const qByUid = new Map(visibleQuestions.map((q) => [String(q.q_uid || q.qid || ''), q]));
  const quizState = { n: 0, ok: 0 };
  const qScoreEl = containerEl.querySelector?.('#qscore');

  function updateScore() {
    if (!qScoreEl) return;
    if (quizState.n === 0) {
      qScoreEl.textContent = 'Not started';
    } else {
      const pct = Math.round((quizState.ok / quizState.n) * 100);
      qScoreEl.textContent = `Answered ${quizState.n} · Correct ${quizState.ok} · ${pct}%`;
    }
  }

  const qCards = containerEl.querySelectorAll?.('#selftest .q') || [];
  const cardLocks = new WeakMap();

  for (const qEl of qCards) {
    cardLocks.set(qEl, false);
    const key = qEl.dataset?.key || qEl.getAttribute?.('data-key');
    const qUid = qEl.dataset?.qUid || qEl.getAttribute?.('data-q-uid');
    const qObj = qByUid.get(qUid);
    const optsLi = qEl.querySelectorAll?.('.q-opts li') || [];

    for (const li of optsLi) {
      li.addEventListener('click', () => {
        if (cardLocks.get(qEl)) return;
        cardLocks.set(qEl, true);
        quizState.n += 1;
        const pick = li.dataset?.l || li.getAttribute?.('data-l');
        const isCorrect = pick === key;
        if (isCorrect) quizState.ok += 1;

        for (const x of optsLi) {
          const lbl = x.dataset?.l || x.getAttribute?.('data-l');
          if (lbl === key) x.classList?.add('correct');
          else if (x === li) x.classList?.add('wrong');
        }
        qEl.querySelector?.('.q-ans')?.classList?.add('show');
        updateScore();

        if (typeof opts.onAnswerMCQ === 'function' && qObj) {
          opts.onAnswerMCQ(qObj, pick, isCorrect);
        }
      });
    }
  }

  containerEl.querySelector?.('#qreveal')?.addEventListener('click', () => {
    for (const qEl of qCards) {
      const key = qEl.dataset?.key || qEl.getAttribute?.('data-key');
      for (const x of qEl.querySelectorAll?.('.q-opts li') || []) {
        const lbl = x.dataset?.l || x.getAttribute?.('data-l');
        if (lbl === key) x.classList?.add('correct');
      }
      qEl.querySelector?.('.q-ans')?.classList?.add('show');
    }
  });

  containerEl.querySelector?.('#qhide')?.addEventListener('click', () => {
    for (const qEl of qCards) {
      qEl.querySelector?.('.q-ans')?.classList?.remove('show');
      for (const x of qEl.querySelectorAll?.('.q-opts li') || []) {
        x.classList?.remove('correct', 'wrong');
      }
    }
  });

  containerEl.querySelector?.('#qreset')?.addEventListener('click', () => {
    quizState.n = 0;
    quizState.ok = 0;
    for (const qEl of qCards) {
      cardLocks.set(qEl, false);
      qEl.querySelector?.('.q-ans')?.classList?.remove('show');
      for (const x of qEl.querySelectorAll?.('.q-opts li') || []) {
        x.classList?.remove('correct', 'wrong');
      }
    }
    updateScore();
  });

  updateScore();

  // Scroll to requested target anchor or question if provided
  if (opts.scrollTarget) {
    const targetEl = containerEl.querySelector?.(opts.scrollTarget);
    targetEl?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  }

  return {
    submodulesCount: visibleSubmodules.length,
    questionsCount: visibleQuestions.length,
    rapidMode: isRapid
  };
}

export default renderStudyView;
