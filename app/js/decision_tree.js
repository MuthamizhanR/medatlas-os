/* MedAtlas OS — Interactive Bedside Clinical Decision Tree Widget */

import { escapeHtml, sanitizeRichHtml } from './storage.js';

function renderVitals(vitals) {
  if (!vitals) return '';
  if (typeof vitals === 'string') {
    return `<div class="dt-vitals"><span class="dt-vital-chip">${escapeHtml(vitals)}</span></div>`;
  }
  if (Array.isArray(vitals)) {
    if (!vitals.length) return '';
    return `<div class="dt-vitals">${vitals
      .map((v) => `<span class="dt-vital-chip">${escapeHtml(v)}</span>`)
      .join('')}</div>`;
  }
  if (typeof vitals === 'object') {
    const entries = Object.entries(vitals);
    if (!entries.length) return '';
    return `<div class="dt-vitals">${entries
      .map(([k, v]) => `<span class="dt-vital-chip">${escapeHtml(k)}: ${escapeHtml(v)}</span>`)
      .join('')}</div>`;
  }
  return '';
}

export function renderDecisionTree(containerEl, tree) {
  if (!containerEl || !tree || typeof tree !== 'object') return null;

  const nodes = tree.nodes && typeof tree.nodes === 'object' ? tree.nodes : {};
  const nodeIds = Object.keys(nodes);
  const startNodeId =
    tree.initial_node_id && nodes[tree.initial_node_id]
      ? tree.initial_node_id
      : nodeIds[0] || null;

  if (!startNodeId) {
    containerEl.innerHTML = `<div class="dt-prompt">No decision nodes available for ${escapeHtml(tree.title || 'Decision Tree')}.</div>`;
    return null;
  }

  const state = {
    currentNodeId: startNodeId,
    history: [{ nodeId: startNodeId, choiceLabel: null }],
    triedWrongIndices: new Set(),
    lastFeedback: null,
    completed: false
  };

  function render() {
    const node = nodes[state.currentNodeId];
    if (!node) {
      containerEl.innerHTML = `<div class="dt-prompt">Decision node missing: ${escapeHtml(state.currentNodeId)}</div>`;
      return;
    }

    const crumbsHtml = state.history
      .map((h, idx) => {
        const label = idx === 0 ? 'Start' : `Step ${idx + 1}`;
        return `<span class="dt-crumb">${escapeHtml(label)}</span>`;
      })
      .join('<span style="color:#6d7888">&rarr;</span>');

    const choices = Array.isArray(node.choices) ? node.choices : [];
    const choicesHtml = state.completed
      ? `<div style="margin-top:10px;font-family:var(--mono);font-size:12px;color:#76d7c4">&#10003; Ward cascade complete (${state.history.length} step${state.history.length === 1 ? '' : 's'}).</div>`
      : `<div class="dt-choices">${choices
          .map((c, idx) => {
            const triedTrap = state.triedWrongIndices.has(idx);
            const cls = triedTrap ? 'dt-btn chosen-trap' : 'dt-btn';
            return `<button type="button" class="${cls}" data-dt-choice="${idx}">${escapeHtml(c.label)}</button>`;
          })
          .join('')}</div>`;

    let feedbackHtml = '';
    if (state.lastFeedback) {
      const fbClass = state.lastFeedback.isOptimal ? 'dt-feedback optimal' : 'dt-feedback trap';
      const prefix = state.lastFeedback.isOptimal ? '&#10003; Optimal Action' : '&#10007; Clinical Trap';
      const pearlHtml = state.lastFeedback.pearl
        ? `<div class="dt-pearl">PEARL &rarr; ${escapeHtml(state.lastFeedback.pearl)}</div>`
        : '';
      feedbackHtml = `
        <div class="${fbClass}" role="status">
          <div><strong>${prefix}:</strong> ${sanitizeRichHtml(state.lastFeedback.html)}</div>
          ${pearlHtml}
        </div>
      `;
    }

    containerEl.innerHTML = `
      <div class="dt-header">
        <span class="dt-kicker">INTERACTIVE BEDSIDE DECISION TREE &middot; ${escapeHtml(tree.title || 'Ward Cascade')}</span>
        <button type="button" class="dt-restart" data-dt-restart="1">&#8635; Restart Cascade</button>
      </div>
      <div class="dt-breadcrumbs">${crumbsHtml}</div>
      ${renderVitals(node.vitals)}
      <div class="dt-prompt">${escapeHtml(node.prompt || '')}</div>
      ${choicesHtml}
      ${feedbackHtml}
    `;
  }

  function handleChoice(idx) {
    const node = nodes[state.currentNodeId];
    const choices = Array.isArray(node?.choices) ? node.choices : [];
    const choice = choices[idx];
    if (!choice) return;

    const isOptimal = Boolean(choice.is_optimal);
    const fbHtml = choice.consequence_html || choice.feedback || (isOptimal ? 'Correct management step.' : 'Suboptimal or dangerous branch.');
    state.lastFeedback = {
      isOptimal,
      html: sanitizeRichHtml(fbHtml),
      pearl: choice.pearl || ''
    };

    const nextId = choice.next_node_id || choice.next_id || null;
    if (isOptimal) {
      state.triedWrongIndices.clear();
      if (nextId && nodes[nextId]) {
        state.currentNodeId = nextId;
        state.history.push({ nodeId: nextId, choiceLabel: choice.label });
      } else {
        state.completed = true;
      }
    } else {
      state.triedWrongIndices.add(idx);
      if (nextId && nodes[nextId] && nextId !== state.currentNodeId) {
        state.triedWrongIndices.clear();
        state.currentNodeId = nextId;
        state.history.push({ nodeId: nextId, choiceLabel: choice.label });
      }
    }
    render();
  }

  function restart() {
    state.currentNodeId = startNodeId;
    state.history = [{ nodeId: startNodeId, choiceLabel: null }];
    state.triedWrongIndices.clear();
    state.lastFeedback = null;
    state.completed = false;
    render();
  }

  if (!containerEl.__dtBound) {
    containerEl.__dtBound = true;
    containerEl.addEventListener('click', (ev) => {
      const restartBtn = ev.target?.closest?.('[data-dt-restart]') || (ev.target?.dataset?.dtRestart ? ev.target : null);
      if (restartBtn) {
        containerEl.__dtController?.restart();
        return;
      }
      const choiceBtn = ev.target?.closest?.('[data-dt-choice]') || (ev.target?.dataset?.dtChoice !== undefined ? ev.target : null);
      if (choiceBtn) {
        const idx = Number(choiceBtn.dataset.dtChoice);
        if (Number.isInteger(idx)) {
          containerEl.__dtController?.handleChoice(idx);
        }
      }
    });
  }

  const controller = { handleChoice, restart, getState: () => ({ ...state }) };
  containerEl.__dtController = controller;
  render();
  return controller;
}

export default renderDecisionTree;
