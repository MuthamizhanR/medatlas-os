/* MedAtlas OS — Mastery & Trap Lab View (#view-analytics: FSRS v5 Heatmap, Trap Radar & Confusion Drills) */

import { MedAtlasStorage, escapeHtml, sanitizeRichHtml } from './storage.js';
import { FSRS_V5 } from './fsrs.js';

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

function cellStyleForRetention(pct) {
  if (pct === null || pct === undefined) {
    return 'background:#26263a;color:#9aa5b4';
  }
  if (pct >= 90) return 'background:#117A65;color:#ffffff';
  if (pct >= 80) return 'background:#1E8449;color:#ffffff';
  if (pct >= 60) return 'background:#D4AC0D;color:#14141f';
  return 'background:#922B21;color:#ffffff';
}

function pctString(attempts, correct) {
  if (!attempts) return '--';
  return `${Math.round((correct / attempts) * 100)}%`;
}

function pctNumber(attempts, correct) {
  if (!attempts) return 0;
  return Math.round((correct / attempts) * 100);
}

export async function renderAnalyticsView(containerEl, opts = {}) {
  if (!containerEl) return null;

  const storage = opts.storage || MedAtlasStorage;
  const now = opts.now || Date.now();
  const [installedList, fsrsState, trapStats] = await Promise.all([
    storage.listInstalledPacks(),
    storage.getFSRSState(),
    storage.getTrapStats()
  ]);

  const packs = [];
  for (const meta of installedList) {
    const p = await storage.getPack(meta.slug);
    if (p) packs.push({ meta, pack: p });
  }
  if (!packs.length && opts.activePack) {
    packs.push({
      meta: { slug: opts.activePack.slug, subject_code: opts.activePack.subject_code, name: opts.activePack.subject_meta?.name || opts.activePack.slug },
      pack: opts.activePack
    });
  }

  // Compute FSRS card statistics
  const cardEntries = Object.values(fsrsState || {}).filter((c) => c && typeof c === 'object' && 'reps' in c);
  const reviewedCards = cardEntries.filter((c) => (Number(c.reps) || 0) > 0);
  const dueCards = reviewedCards.filter((c) => (Number(c.due) || 0) <= now);
  const avgRetention = reviewedCards.length
    ? Math.round(
        (reviewedCards.reduce((sum, c) => sum + FSRS_V5.retrievability(c, now), 0) / reviewedCards.length) * 100
      )
    : null;

  // Build dynamic SM columns (minimum SM-01..SM-09, or max SM across installed packs)
  const smSet = new Set(['SM-01', 'SM-02', 'SM-03', 'SM-04', 'SM-05', 'SM-06', 'SM-07', 'SM-08', 'SM-09']);
  const confusionPairs = [];
  const allQuestions = [];

  for (const { meta, pack } of packs) {
    const subjCode = pack.subject_code || meta.subject_code || meta.slug.toUpperCase();
    const sms = collectSubmodules(pack);
    for (const sm of sms) {
      if (sm.sm_id) smSet.add(sm.sm_id);
      for (const de of sm.discrimination_edges || []) {
        confusionPairs.push({
          id: `${subjCode}::${sm.sm_id}::${de.concept_a}::${de.concept_b}`,
          slug: meta.slug,
          subject_code: subjCode,
          unit_id: sm.unit_id,
          sm_id: sm.sm_id,
          concept_a: de.concept_a,
          concept_b: de.concept_b,
          summary: de.discriminator_summary,
          qids: Array.isArray(de.qids) ? de.qids : [],
          swaps: trapStats?.confusion_swaps?.[`${de.concept_a}__${de.concept_b}`] || 0
        });
      }
    }
    for (const q of pack.questions || []) {
      allQuestions.push({ ...q, _slug: meta.slug, _subject_code: subjCode });
    }
  }

  const smCols = Array.from(smSet).sort();

  // Compute per-(subject, sm_id) retention
  function computeCellRetention(subjCode, slug, smId, pack) {
    const matchingCardValues = [];
    // Direct sub-module card key `${subjCode}::${smId}` or question cards belonging to this SM
    const directKey = `${subjCode}::${smId}`;
    if (fsrsState?.[directKey] && fsrsState[directKey].reps > 0) {
      matchingCardValues.push(FSRS_V5.retrievability(fsrsState[directKey], now));
    }

    const smQuestions = (pack.questions || []).filter((q) => q.sm_id === smId);
    for (const q of smQuestions) {
      const uid = q.q_uid || q.qid;
      const card = fsrsState?.[uid] || fsrsState?.[`${subjCode}::${uid}`];
      if (card && card.reps > 0) {
        matchingCardValues.push(FSRS_V5.retrievability(card, now));
      }
    }

    // Fallback scan for any key tagged with subject_code & sm_id
    for (const c of reviewedCards) {
      if (c.subject_code === subjCode && c.sm_id === smId && !matchingCardValues.length) {
        matchingCardValues.push(FSRS_V5.retrievability(c, now));
      }
    }

    if (!matchingCardValues.length) return null;
    const avg = matchingCardValues.reduce((a, b) => a + b, 0) / matchingCardValues.length;
    return Math.round(avg * 100);
  }

  const heatmapHeaderHtml = `
    <div style="color:#9aa5b4;font-weight:700">SUBJECT / SM</div>
    ${smCols.map((sm) => `<div style="text-align:center;color:#9aa5b4">${escapeHtml(sm)}</div>`).join('')}
  `;

  const heatmapRowsHtml = packs.length
    ? packs
        .map(({ meta, pack }) => {
          const subjCode = pack.subject_code || meta.subject_code || meta.slug.toUpperCase();
          const subjName = pack.subject_meta?.name || meta.name || subjCode;
          const cells = smCols
            .map((smId) => {
              const smExists = collectSubmodules(pack).some((s) => s.sm_id === smId);
              const pct = computeCellRetention(subjCode, meta.slug, smId, pack);
              const style = cellStyleForRetention(pct);
              const label = pct === null ? '--' : `${pct}%`;
              const title = smExists
                ? `${subjName} ${smId}: ${pct === null ? 'Unreviewed' : `${pct}% FSRS retrievability`}`
                : `${subjName} ${smId}: Not in pack`;
              return `<button type="button" class="hm-cell" style="${style}" title="${escapeHtml(title)}" data-hm-slug="${escapeHtml(meta.slug)}" data-hm-sm="${escapeHtml(smId)}">${escapeHtml(label)}</button>`;
            })
            .join('');
          return `<div style="color:#fff;font-weight:700">${escapeHtml(subjName)}</div>${cells}`;
        })
        .join('')
    : `<div style="grid-column:1 / -1;color:#9aa5b4;padding:12px 0">Install a Subject Pack from the Module Pack Manager to populate your live FSRS v5 Mastery Heatmap.</div>`;

  // Trap Radar metrics
  const neg = trapStats?.negative_stem || { attempts: 0, correct: 0 };
  const sup = trapStats?.superlative || { attempts: 0, correct: 0 };
  const base = trapStats?.baseline || { attempts: 0, correct: 0 };

  const negAcc = pctNumber(neg.attempts, neg.correct);
  const supAcc = pctNumber(sup.attempts, sup.correct);
  const baseAcc = pctNumber(base.attempts, base.correct);

  const negCountAvail = allQuestions.filter((q) => q.flags?.negative_stem).length;
  const supCountAvail = allQuestions.filter((q) => q.flags?.superlative).length;

  const confusionCardsHtml = confusionPairs.length
    ? confusionPairs
        .slice(0, 8)
        .map(
          (cp, idx) => `
          <div class="ucard" style="border-top-color:#884EA0">
            <h3>${escapeHtml(cp.concept_a)} &harr; ${escapeHtml(cp.concept_b)}</h3>
            <div class="mech">${escapeHtml(cp.subject_code)} &middot; ${escapeHtml(cp.unit_id)} ${escapeHtml(cp.sm_id)}${cp.swaps ? ` &middot; ${cp.swaps} swaps` : ''}</div>
            <p style="font-size:13.5px;color:#cfd7e2;margin-bottom:12px">${escapeHtml(cp.summary)}</p>
            <button type="button" class="btn-primary" data-action="start-confusion-drill" data-pair-idx="${idx}">
              &#9889; Build Confusion-Pair Drill (${cp.qids.length || 'Unit'} Qs)
            </button>
          </div>
        `
        )
        .join('')
    : `
      <div class="ucard" style="border-top-color:#884EA0">
        <h3>Confusion-Pair Drill Builder</h3>
        <div class="mech">No installed discrimination pairs found yet</div>
        <p style="font-size:13.5px;color:#cfd7e2">Install a Tier 1 Subject Pack (e.g., Pharmacology, Anatomy, or General Medicine) to generate targeted discrimination drills.</p>
      </div>
    `;

  containerEl.innerHTML = `
    <section class="map-sec">
      <div class="map-wrap">
        <h2>FSRS v5 Spaced-Repetition Mastery &amp; PYQ Trap Lab</h2>
        <p class="sub">Live 19-parameter FSRS v5 retention telemetry stored locally in OPFS / IndexedDB — click any Sub-Module cell to jump into review or launch a Trap Sprint below.</p>

        <div class="analytics-cards">
          <div class="analytics-kpi"><b>${reviewedCards.length}</b><span>Cards Reviewed</span></div>
          <div class="analytics-kpi"><b>${dueCards.length}</b><span>Due For Review</span></div>
          <div class="analytics-kpi"><b>${avgRetention === null ? '--' : `${avgRetention}%`}</b><span>Avg Retrievability</span></div>
          <div class="analytics-kpi"><b>${pctString(neg.attempts, neg.correct)}</b><span>Negative-Stem Acc (${neg.attempts})</span></div>
          <div class="analytics-kpi"><b>${pctString(sup.attempts, sup.correct)}</b><span>Superlative Acc (${sup.attempts})</span></div>
          <div class="analytics-kpi"><b>${pctString(base.attempts, base.correct)}</b><span>Baseline Acc (${base.attempts})</span></div>
        </div>

        <h3 style="font-family:var(--serif);font-size:22px;color:#fff;margin-bottom:4px">Mastery Heatmap</h3>
        <div class="heatmap-scroll">
          <div class="heatmap-grid" id="heatmapGrid" style="grid-template-columns:165px repeat(${smCols.length}, minmax(48px, 1fr))">
            ${heatmapHeaderHtml}
            ${heatmapRowsHtml}
          </div>
        </div>
      </div>
    </section>

    <section class="map-sec">
      <div class="map-wrap">
        <h2>Negative-Stem &amp; Superlative Trap Radar</h2>
        <p class="sub">Detects exam-pressure errors on EXCEPT / FALSE / LEAST LIKELY and MOST COMMON / BEST / FIRST-LINE stems.</p>
        <div class="grid" id="trapRadar">
          <div class="ucard" style="border-top-color:#922B21">
            <h3>Negative-Stem Vulnerability</h3>
            <div class="mech">EXCEPT / FALSE / LEAST LIKELY &middot; ${neg.correct}/${neg.attempts} correct (${pctString(neg.attempts, neg.correct)})</div>
            <div class="trap-bar-track"><div class="trap-bar-fill" style="width:${negAcc}%;background:#C0392B"></div></div>
            <p style="font-size:13px;color:#cfd7e2;margin-bottom:12px">Baseline accuracy: ${pctString(base.attempts, base.correct)}. Available negative-stem MCQs: ${negCountAvail}.</p>
            <button type="button" class="btn-primary" data-action="launch-trap-sprint" data-trap-kind="negative_stem">
              Launch Exclusion-Criterion Sprint
            </button>
          </div>

          <div class="ucard" style="border-top-color:#D4AC0D">
            <h3>Superlative Trap Radar</h3>
            <div class="mech">MOST COMMON / BEST / INITIAL &middot; ${sup.correct}/${sup.attempts} correct (${pctString(sup.attempts, sup.correct)})</div>
            <div class="trap-bar-track"><div class="trap-bar-fill" style="width:${supAcc}%;background:#D4AC0D"></div></div>
            <p style="font-size:13px;color:#cfd7e2;margin-bottom:12px">Baseline accuracy: ${pctString(base.attempts, base.correct)}. Available superlative MCQs: ${supCountAvail}.</p>
            <button type="button" class="btn-primary" data-action="launch-trap-sprint" data-trap-kind="superlative">
              Launch Superlative Sprint
            </button>
          </div>
        </div>
      </div>
    </section>

    <section class="map-sec" style="border-bottom:none">
      <div class="map-wrap">
        <h2>Confusion-Pair Drill Builder</h2>
        <p class="sub">Targeted differential sprints built from discrimination edges across your installed Subject Packs.</p>
        <div class="grid" id="confusionDrills">${confusionCardsHtml}</div>
        <div id="analyticsDrillPanel" style="margin-top:24px"></div>
      </div>
    </section>
  `;

  // Heatmap cell clicks -> navigate to Subject + SM
  const cells = containerEl.querySelectorAll?.('.hm-cell[data-hm-slug]') || [];
  for (const cell of cells) {
    cell.addEventListener('click', () => {
      const slug = cell.dataset?.hmSlug || cell.getAttribute?.('data-hm-slug');
      const smId = cell.dataset?.hmSm || cell.getAttribute?.('data-hm-sm');
      if (typeof opts.onOpenSubmodule === 'function') {
        opts.onOpenSubmodule(slug, smId);
      }
    });
  }

  // Inline Drill Runner
  const drillPanel = containerEl.querySelector?.('#analyticsDrillPanel');
  function launchDrill(title, questionsList) {
    if (!drillPanel) return;
    if (!questionsList.length) {
      drillPanel.innerHTML = `<div class="chain"><h4>${escapeHtml(title)}</h4><p style="color:#9aa5b4;font-size:13.5px">No matching MCQs found in currently installed packs. Install more Subject Packs or answer questions in Study Mode first.</p></div>`;
      return;
    }

    const slice = questionsList.slice(0, 10);
    drillPanel.innerHTML = `
      <div class="chain" style="border-left-color:#76d7c4">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px">
          <h4 style="margin:0">${escapeHtml(title)} (${slice.length} Qs)</h4>
          <button type="button" class="dt-restart" data-action="close-drill">Close Drill</button>
        </div>
        ${slice
          .map((q, idx) => {
            const uid = q.q_uid || q.qid || `ad_${idx}`;
            const correct = String(q.correct || 'a').toLowerCase();
            return `
              <div class="mini-q" data-q-uid="${escapeHtml(uid)}" data-correct="${escapeHtml(correct)}">
                <div class="mini-q-stem">Q${idx + 1} [${escapeHtml(q._subject_code || q.sm_id || '')}]. ${escapeHtml(q.stem || q.stem_text || '')}</div>
                <ul class="mini-q-opts">
                  ${(q.options || [])
                    .map(
                      (o) =>
                        `<li data-l="${escapeHtml(String(o.label || '').toLowerCase())}"><strong>${escapeHtml(String(o.label || '').toLowerCase())})</strong> ${escapeHtml(o.text || '')}</li>`
                    )
                    .join('')}
                </ul>
                <div class="mini-q-expl" hidden>
                  <strong>Answer: ${escapeHtml(correct.toUpperCase())}</strong>
                  <div>${sanitizeRichHtml(q.explanation_html || '')}</div>
                  <div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap">
                    <span style="font-family:var(--mono);font-size:11px;color:#9aa5b4">Rate recall (FSRS v5):</span>
                    <button type="button" class="dt-restart" data-fsrs-rate="1">1 · Again</button>
                    <button type="button" class="dt-restart" data-fsrs-rate="2">2 · Hard</button>
                    <button type="button" class="dt-restart" data-fsrs-rate="3">3 · Good</button>
                    <button type="button" class="dt-restart" data-fsrs-rate="4">4 · Easy</button>
                  </div>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>
    `;

    drillPanel.querySelector?.('[data-action="close-drill"]')?.addEventListener('click', () => {
      drillPanel.innerHTML = '';
    });

    const cards = drillPanel.querySelectorAll?.('.mini-q') || [];
    for (const card of cards) {
      let answered = false;
      const uid = card.dataset?.qUid || card.getAttribute?.('data-q-uid');
      const correct = card.dataset?.correct || card.getAttribute?.('data-correct');
      const qObj = slice.find((q) => String(q.q_uid || q.qid || '') === uid);
      const optsLi = card.querySelectorAll?.('.mini-q-opts li') || [];
      for (const li of optsLi) {
        li.addEventListener('click', async () => {
          if (answered) return;
          answered = true;
          const pick = li.dataset?.l || li.getAttribute?.('data-l');
          const isCorrect = pick === correct;
          for (const x of optsLi) {
            const lbl = x.dataset?.l || x.getAttribute?.('data-l');
            if (lbl === correct) x.classList?.add('correct');
            else if (x === li) x.classList?.add('wrong');
          }
          const expl = card.querySelector?.('.mini-q-expl');
          if (expl) expl.hidden = false;
          if (typeof opts.onAnswerMCQ === 'function' && qObj) {
            await opts.onAnswerMCQ(qObj, pick, isCorrect);
          }
        });
      }

      const rateBtns = card.querySelectorAll?.('[data-fsrs-rate]') || [];
      for (const rb of rateBtns) {
        rb.addEventListener('click', async () => {
          const rating = Number(rb.dataset?.fsrsRate || rb.getAttribute?.('data-fsrs-rate') || 3);
          if (typeof opts.onRateFSRS === 'function' && qObj) {
            await opts.onRateFSRS(qObj, rating);
            rb.style.borderColor = '#76d7c4';
            rb.style.color = '#76d7c4';
          }
        });
      }
    }
  }

  // Bind Trap Sprint buttons
  const sprintBtns = containerEl.querySelectorAll?.('[data-action="launch-trap-sprint"]') || [];
  for (const btn of sprintBtns) {
    btn.addEventListener('click', () => {
      const kind = btn.dataset?.trapKind || btn.getAttribute?.('data-trap-kind');
      const matched = allQuestions.filter((q) => Boolean(q.flags?.[kind]));
      const fallback = matched.length ? matched : allQuestions.slice(0, 10);
      const label =
        kind === 'negative_stem'
          ? 'Exclusion-Criterion Sprint (Negative Stems)'
          : 'Superlative Discrimination Sprint';
      launchDrill(label, fallback);
    });
  }

  // Bind Confusion-Pair Drill buttons
  const cpBtns = containerEl.querySelectorAll?.('[data-action="start-confusion-drill"]') || [];
  for (const btn of cpBtns) {
    btn.addEventListener('click', () => {
      const idx = Number(btn.dataset?.pairIdx ?? btn.getAttribute?.('data-pair-idx'));
      const pair = confusionPairs[idx];
      if (!pair) return;
      const uidSet = new Set(pair.qids);
      let matched = allQuestions.filter((q) => uidSet.has(q.q_uid || q.qid));
      if (!matched.length) {
        matched = allQuestions.filter(
          (q) => q._subject_code === pair.subject_code && (q.sm_id === pair.sm_id || q.unit_id === pair.unit_id)
        );
      }
      launchDrill(`Confusion-Pair Drill: ${pair.concept_a} ↔ ${pair.concept_b}`, matched);
    });
  }

  return {
    packsCount: packs.length,
    reviewedCount: reviewedCards.length,
    confusionPairsCount: confusionPairs.length
  };
}

export default renderAnalyticsView;
