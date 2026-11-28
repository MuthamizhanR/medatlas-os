/* MedAtlas OS — FSRS v5 19-Parameter Spaced-Repetition Engine */

const MS_PER_DAY = 86400000;
const MS_PER_MINUTE = 60000;
const DECAY = -0.5;
const FACTOR = 19 / 81; // 0.9^(1 / DECAY) - 1

// Standard FSRS v5 default 19-parameter weights w[0..18]
export const FSRS_V5_WEIGHTS = Object.freeze([
  0.40255, // w0: initial stability for Again
  1.18385, // w1: initial stability for Hard
  3.17300, // w2: initial stability for Good
  15.69105, // w3: initial stability for Easy
  7.19490, // w4: initial difficulty anchor
  0.53450, // w5: initial difficulty grade slope
  1.46040, // w6: difficulty delta per grade
  0.00460, // w7: difficulty mean reversion weight
  1.54575, // w8: stability increase factor
  0.11920, // w9: stability power decay
  1.01925, // w10: retrievability sensitivity on recall
  1.93950, // w11: lapse stability base
  0.11000, // w12: lapse difficulty power
  0.29605, // w13: lapse stability power
  2.26980, // w14: lapse retrievability sensitivity
  0.23150, // w15: Hard penalty
  2.98980, // w16: Easy bonus
  0.51655, // w17: same-day review factor
  0.66210  // w18: same-day review offset
]);

export const REQUEST_RETENTION = 0.9;

function clamp(val, min, max) {
  return Math.min(max, Math.max(min, val));
}

function clampDifficulty(d) {
  return clamp(d, 1, 10);
}

function clampStability(s) {
  return Math.max(0.1, Math.min(36500, s));
}

function initialStability(rating, w = FSRS_V5_WEIGHTS) {
  const idx = clamp(Math.round(rating) - 1, 0, 3);
  return clampStability(w[idx]);
}

function initialDifficulty(rating, w = FSRS_V5_WEIGHTS) {
  const g = clamp(Math.round(rating), 1, 4);
  return clampDifficulty(w[4] - Math.exp(w[5] * (g - 1)) + 1);
}

function nextDifficulty(d, rating, w = FSRS_V5_WEIGHTS) {
  const g = clamp(Math.round(rating), 1, 4);
  const deltaD = -w[6] * (g - 3);
  const nextRaw = d + deltaD * ((10 - d) / 9);
  const anchor = initialDifficulty(4, w); // FSRS v5 uses D0(4) for mean reversion
  return clampDifficulty(w[7] * anchor + (1 - w[7]) * nextRaw);
}

function nextIntervalDays(stability, requestRetention = REQUEST_RETENTION) {
  const r = clamp(Number(requestRetention) || REQUEST_RETENTION, 0.7, 0.99);
  const raw = (stability / FACTOR) * (Math.pow(r, 1 / DECAY) - 1);
  return Math.max(1, Math.round(raw));
}

function shortTermStability(s, rating, w = FSRS_V5_WEIGHTS) {
  const g = clamp(Math.round(rating), 1, 4);
  return clampStability(s * Math.exp(w[17] * (g - 3 + w[18])));
}

function nextRecallStability(d, s, r, rating, w = FSRS_V5_WEIGHTS) {
  const hardPenalty = rating === 2 ? w[15] : 1;
  const easyBonus = rating === 4 ? w[16] : 1;
  const factor =
    Math.exp(w[8]) *
    (11 - d) *
    Math.pow(s, -w[9]) *
    (Math.exp((1 - r) * w[10]) - 1) *
    hardPenalty *
    easyBonus;
  return clampStability(s * (1 + factor));
}

function nextForgetStability(d, s, r, w = FSRS_V5_WEIGHTS) {
  const nextS =
    w[11] *
    Math.pow(d, -w[12]) *
    (Math.pow(s + 1, w[13]) - 1) *
    Math.exp((1 - r) * w[14]);
  return clampStability(Math.min(s, nextS));
}

export function createCard(id, now = Date.now()) {
  const ts = typeof now === 'number' && Number.isFinite(now) ? now : Date.now();
  return {
    id: String(id || ''),
    state: 'New',
    stability: 0,
    difficulty: 0,
    elapsed_days: 0,
    scheduled_days: 0,
    reps: 0,
    lapses: 0,
    due: ts,
    last_review: null
  };
}

export function retrievability(card, now = Date.now()) {
  if (!card || card.state === 'New' || !card.stability || card.stability <= 0 || !card.last_review) {
    return 0;
  }
  const ts = typeof now === 'number' && Number.isFinite(now) ? now : Date.now();
  const elapsedDays = Math.max(0, (ts - card.last_review) / MS_PER_DAY);
  return Math.pow(1 + (FACTOR * elapsedDays) / card.stability, DECAY);
}

export function reviewCard(card, rating, now = Date.now(), options = {}) {
  const ts = typeof now === 'number' && Number.isFinite(now) ? now : Date.now();
  const g = clamp(Math.round(Number(rating) || 3), 1, 4);
  const w = Array.isArray(options.weights) && options.weights.length >= 19 ? options.weights : FSRS_V5_WEIGHTS;
  const reqRetention = options.requestRetention || REQUEST_RETENTION;

  const base = card && typeof card === 'object' ? { ...card } : createCard('', ts);
  const wasNew = base.state === 'New' || !base.last_review || base.reps === 0;
  const elapsedDays = base.last_review ? Math.max(0, (ts - base.last_review) / MS_PER_DAY) : 0;

  let nextS;
  let nextD;
  let nextState;
  let scheduledDays = 0;
  let dueTs = ts;
  let lapses = Number(base.lapses) || 0;

  if (wasNew) {
    nextS = initialStability(g, w);
    nextD = initialDifficulty(g, w);
    if (g === 1) {
      nextState = 'Learning';
      scheduledDays = 0;
      dueTs = ts + 10 * MS_PER_MINUTE;
    } else if (g === 2) {
      nextState = 'Learning';
      scheduledDays = 1;
      dueTs = ts + MS_PER_DAY;
    } else if (g === 3) {
      nextState = 'Review';
      scheduledDays = nextIntervalDays(nextS, reqRetention);
      dueTs = ts + scheduledDays * MS_PER_DAY;
    } else {
      nextState = 'Review';
      scheduledDays = nextIntervalDays(nextS, reqRetention);
      dueTs = ts + scheduledDays * MS_PER_DAY;
    }
  } else {
    const curD = clampDifficulty(Number(base.difficulty) || initialDifficulty(3, w));
    const curS = clampStability(Number(base.stability) || initialStability(3, w));
    const r = elapsedDays === 0 ? 1 : Math.pow(1 + (FACTOR * elapsedDays) / curS, DECAY);
    nextD = nextDifficulty(curD, g, w);

    if (elapsedDays < 1) {
      nextS = shortTermStability(curS, g, w);
    } else if (g === 1) {
      nextS = nextForgetStability(nextD, curS, r, w);
    } else {
      nextS = nextRecallStability(nextD, curS, r, g, w);
    }

    if (g === 1) {
      lapses += 1;
      nextState = 'Relearning';
      scheduledDays = 0;
      dueTs = ts + 10 * MS_PER_MINUTE;
    } else {
      nextState = 'Review';
      scheduledDays = nextIntervalDays(nextS, reqRetention);
      dueTs = ts + scheduledDays * MS_PER_DAY;
    }
  }

  return {
    ...base,
    state: nextState,
    stability: Number(nextS.toFixed(6)),
    difficulty: Number(nextD.toFixed(6)),
    elapsed_days: Number(elapsedDays.toFixed(4)),
    scheduled_days: scheduledDays,
    reps: (Number(base.reps) || 0) + 1,
    lapses,
    due: dueTs,
    last_review: ts
  };
}

export const FSRS_V5 = {
  WEIGHTS: FSRS_V5_WEIGHTS,
  REQUEST_RETENTION,
  createCard,
  reviewCard,
  retrievability,
  nextIntervalDays
};

export default FSRS_V5;
