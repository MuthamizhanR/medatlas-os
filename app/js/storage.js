/* MedAtlas OS — Offline Storage Engine (OPFS + IndexedDB + localStorage + Memory Fallback) */

const DB_NAME = 'medatlas_os_v1';
const DB_VERSION = 1;
const LS_PREFIX = 'medatlas_os_v1::';

const STORES = {
  PACKS_META: 'installed_packs',
  PACK_BLOBS: 'pack_blobs',
  TIER2_ASSETS: 'tier2_assets',
  TIER2_PACKS: 'tier2_packs',
  TIER3_PINS: 'tier3_pins',
  KV_STATE: 'kv_state',
  SEARCH_INDEX: 'search_index'
};

const DEFAULT_TRAP_STATS = () => ({
  negative_stem: { attempts: 0, correct: 0 },
  superlative: { attempts: 0, correct: 0 },
  baseline: { attempts: 0, correct: 0 },
  confusion_swaps: {}
});

function sanitizeName(name) {
  return String(name || '')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9._-]+/g, '_');
}

const ENTITY_MAP = {
  nbsp: ' ',
  amp: '&',
  lt: '<',
  gt: '>',
  quot: '"',
  apos: "'",
  '#39': "'",
  '#x27': "'",
  mdash: '—',
  ndash: '–',
  rarr: '→',
  larr: '←',
  harr: '↔',
  hellip: '…',
  times: '×',
  divide: '÷',
  plusmn: '±',
  deg: '°',
  micro: 'µ',
  ge: '≥',
  le: '≤',
  ne: '≠',
  approx: '≈',
  alpha: 'α',
  beta: 'β',
  gamma: 'γ',
  delta: 'δ',
  Delta: 'Δ',
  ldquo: '“',
  rdquo: '”',
  lsquo: '‘',
  rsquo: '’',
  middot: '·',
  bull: '•'
};

export function escapeHtml(text) {
  return String(text ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function decodeHtmlEntities(raw) {
  if (!raw) return '';
  let s = String(raw);
  for (let i = 0; i < 3; i += 1) {
    const prev = s;
    s = s.replace(/&(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]+);/gi, (full, ent) => {
      const lower = ent.toLowerCase();
      if (Object.prototype.hasOwnProperty.call(ENTITY_MAP, ent)) {
        return ENTITY_MAP[ent];
      }
      if (Object.prototype.hasOwnProperty.call(ENTITY_MAP, lower)) {
        return ENTITY_MAP[lower];
      }
      if (lower.startsWith('#x')) {
        const code = Number.parseInt(lower.slice(2), 16);
        if (Number.isFinite(code) && code > 0 && code <= 0x10ffff) {
          return String.fromCodePoint(code);
        }
      } else if (lower.startsWith('#')) {
        const code = Number.parseInt(lower.slice(1), 10);
        if (Number.isFinite(code) && code > 0 && code <= 0x10ffff) {
          return String.fromCodePoint(code);
        }
      }
      return full;
    });
    if (s === prev) break;
  }
  return s;
}

export function trimClean(text, maxLen = 180) {
  const s = String(text ?? '').replace(/\s+/g, ' ').trim();
  if (s.length <= maxLen) return s;
  if (maxLen <= 1) return s.slice(0, maxLen);
  const cutoff = maxLen - 1;
  let head = s.slice(0, cutoff);
  const lastSpace = head.lastIndexOf(' ');
  if (lastSpace >= Math.max(1, Math.floor(cutoff * 0.45))) {
    head = head.slice(0, lastSpace);
  }
  head = head.replace(/[\s,;:\-—–]+$/g, '');
  if (!head) head = s.slice(0, cutoff).trim();
  return `${head}…`;
}

export function stripHtml(raw) {
  if (!raw) return '';
  let s = String(raw);
  const tagRe = /<(?:!doctype\b[^>]*|--[\s\S]*?--|\/?[a-zA-Z][a-zA-Z0-9:-]*(?:\s+[^>]*)?\/?)>/gi;
  for (let i = 0; i < 3; i += 1) {
    const prev = s;
    s = decodeHtmlEntities(s)
      .replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi, ' ')
      .replace(tagRe, ' ');
    if (s === prev) break;
  }
  return decodeHtmlEntities(s)
    .replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function stripSpamAndWatermarks(text) {
  return String(text || '')
    .replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/g, '')
    .replace(/(?:https?:\/\/)?t\.me\/\S+/gi, '')
    .replace(/\b(?:join|follow|channel|telegram)\s*:?\s*@[a-z0-9_]+/gi, '')
    .replace(/\bdownloaded\s+from\s+[^\s<]+/gi, '')
    .replace(/@[a-z0-9_]*bot\b/gi, '')
    .replace(/@dams[a-z0-9_]*/gi, '');
}

const ALLOWED_HTML_TAGS = new Set([
  'P', 'BR', 'B', 'STRONG', 'I', 'EM', 'U', 'S', 'SUB', 'SUP', 'MARK', 'SMALL',
  'SPAN', 'DIV', 'UL', 'OL', 'LI', 'TABLE', 'THEAD', 'TBODY', 'TFOOT', 'TR',
  'TH', 'TD', 'CAPTION', 'BLOCKQUOTE', 'CODE', 'PRE', 'HR', 'H1', 'H2', 'H3',
  'H4', 'H5', 'H6', 'A', 'IMG', 'DL', 'DT', 'DD', 'FIGURE', 'FIGCAPTION'
]);

const BLOCKED_HTML_TAGS = new Set([
  'SCRIPT', 'STYLE', 'IFRAME', 'OBJECT', 'EMBED', 'NOSCRIPT', 'TEMPLATE',
  'META', 'LINK', 'BASE', 'FORM', 'INPUT', 'BUTTON', 'SELECT', 'TEXTAREA', 'SVG'
]);

function isResolvableImageSrc(src) {
  const s = String(src || '').trim();
  if (!s) return false;
  if (/^(?:javascript|vbscript):/i.test(s)) return false;
  if (/^data:image\/(?:png|jpe?g|gif|webp|bmp|svg\+xml);/i.test(s)) return true;
  if (/^blob:/i.test(s)) return true;
  if (/^https?:\/\//i.test(s)) {
    // When explicitly offline, avoid firing doomed remote image requests
    return globalThis.navigator?.onLine !== false;
  }
  // Relative image paths like <hash>.jpg are not hosted locally unless in Tier 2 OPFS/IDB
  return false;
}

export function sanitizeRichHtml(rawHtml) {
  if (!rawHtml) return '';
  let htmlStr = String(rawHtml);

  // Collapse double-escaped HTML entities (&amp;lt; -> &lt;, &amp;gt; -> &gt;, &amp;amp; -> &amp;, etc.)
  htmlStr = htmlStr.replace(/&amp;(#x[0-9a-f]+|#\d+|[a-z][a-z0-9]+);/gi, '&$1;');
  htmlStr = stripSpamAndWatermarks(htmlStr);

  // Use DOMParser when available (browser / jsdom) for resilient tree sanitization
  if (typeof globalThis.DOMParser === 'function') {
    try {
      const parser = new globalThis.DOMParser();
      const doc = parser.parseFromString(`<body>${htmlStr}</body>`, 'text/html');
      const root = doc?.body;
      if (root) {
        const cleanNode = (node) => {
          const children = Array.from(node.childNodes || []);
          for (const child of children) {
            if (child.nodeType !== 1) continue;
            const tag = String(child.tagName || '').toUpperCase();
            if (BLOCKED_HTML_TAGS.has(tag)) {
              child.remove();
              continue;
            }
            cleanNode(child);

            if (tag === 'IMG') {
              const src = child.getAttribute('src') || '';
              if (!isResolvableImageSrc(src)) {
                const span = doc.createElement('span');
                span.className = 'q-img-fallback';
                span.textContent = '[Clinical figure offline — refer to stem or load Image Pack]';
                child.replaceWith(span);
                continue;
              }
              const alt = child.getAttribute('alt') || 'Clinical figure';
              for (const attr of Array.from(child.attributes)) {
                child.removeAttribute(attr.name);
              }
              child.setAttribute('src', src.trim());
              child.setAttribute('alt', alt);
              child.setAttribute('loading', 'lazy');
              continue;
            }

            if (!ALLOWED_HTML_TAGS.has(tag)) {
              const frag = doc.createDocumentFragment();
              while (child.firstChild) frag.appendChild(child.firstChild);
              child.replaceWith(frag);
              continue;
            }

            for (const attr of Array.from(child.attributes)) {
              const name = attr.name.toLowerCase();
              const val = String(attr.value || '').trim();
              if (name.startsWith('on') || name === 'srcdoc' || name === 'formaction') {
                child.removeAttribute(attr.name);
                continue;
              }
              if (name === 'href') {
                if (
                  /^(?:javascript|vbscript|data):/i.test(val) ||
                  !/^(?:https?:\/\/|#|\/)/i.test(val)
                ) {
                  child.removeAttribute(attr.name);
                } else if (/^https?:\/\//i.test(val)) {
                  child.setAttribute('rel', 'noopener noreferrer');
                  child.setAttribute('target', '_blank');
                }
                continue;
              }
              if (name === 'style') {
                if (/(?:javascript|vbscript|expression\s*\(|url\s*\()/i.test(val)) {
                  child.removeAttribute(attr.name);
                }
                continue;
              }
              if (!['class', 'colspan', 'rowspan', 'scope', 'title', 'alt', 'rel', 'target'].includes(name)) {
                child.removeAttribute(attr.name);
              }
            }
          }
        };
        cleanNode(root);
        return root.innerHTML.trim();
      }
    } catch (_err) {
      // Fall through to regex sanitizer
    }
  }

  // Regex allowlist fallback (for Node.js / non-DOM environments)
  htmlStr = htmlStr
    .replace(/<(script|style|iframe|object|embed|noscript|template|svg|form)\b[^>]*>[\s\S]*?<\/\1>/gi, '')
    .replace(/<(script|style|iframe|object|embed|meta|link|base)\b[^>]*\/?>/gi, '')
    .replace(/\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, '')
    .replace(/(href|src)\s*=\s*(['"])\s*(?:javascript|vbscript|data:text\/html):[^'"]*\2/gi, '$1="#"')
    .replace(/<img\b([^>]*)>/gi, (full, attrs) => {
      const m = attrs.match(/\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/i);
      const src = m ? (m[1] || m[2] || m[3] || '') : '';
      if (!isResolvableImageSrc(src)) {
        return '<span class="q-img-fallback">[Clinical figure offline — refer to stem or load Image Pack]</span>';
      }
      return full;
    });

  return htmlStr.trim();
}

function makeSnippet(text, terms, maxLen = 180) {
  const clean = stripHtml(text);
  if (!clean) return '';
  const lower = clean.toLowerCase();
  let idx = -1;
  for (const term of terms) {
    const pos = lower.indexOf(term);
    if (pos !== -1 && (idx === -1 || pos < idx)) idx = pos;
  }
  if (idx === -1 || clean.length <= maxLen) {
    return trimClean(clean, maxLen);
  }
  let start = Math.max(0, idx - 45);
  if (start > 0) {
    const nextSpace = clean.indexOf(' ', start);
    if (nextSpace !== -1 && nextSpace - start <= 16) {
      start = nextSpace + 1;
    }
  }
  const slice = trimClean(clean.slice(start), maxLen);
  const prefix = start > 0 ? '…' : '';
  return `${prefix}${slice}`;
}

function collectPackSubmodules(packObj) {
  const list = [];
  if (Array.isArray(packObj?.submodules)) {
    for (const sm of packObj.submodules) {
      if (sm && typeof sm === 'object') list.push(sm);
    }
  }
  if (Array.isArray(packObj?.units)) {
    for (const unit of packObj.units) {
      if (Array.isArray(unit?.submodules)) {
        for (const sm of unit.submodules) {
          if (sm && typeof sm === 'object') list.push(sm);
        }
      }
    }
  }
  return list;
}

function buildSearchDocs(slug, packObj) {
  const docs = [];
  const subjectCode = packObj?.subject_code || packObj?.subject_map?.subject_code || slug.toUpperCase();
  const subjectName = packObj?.subject_meta?.name || packObj?.subject_map?.subject_name || slug;

  const submodules = collectPackSubmodules(packObj);
  for (const sm of submodules) {
    const trapText = Array.isArray(sm.pyq_traps)
      ? sm.pyq_traps.map((t) => `${t.trap_title || ''} ${t.discriminator_rule || ''}`).join(' ')
      : '';
    const tableText = Array.isArray(sm.irreducible_core?.tables)
      ? sm.irreducible_core.tables
          .map((tbl) => `${tbl.heading || ''} ${(tbl.columns || []).join(' ')} ${(tbl.rows || []).flat().join(' ')}`)
          .join(' ')
      : '';
    const kvText = Array.isArray(sm.irreducible_core?.kv_blocks)
      ? sm.irreducible_core.kv_blocks
          .map((kv) => `${kv.heading || ''} ${(kv.pairs || []).map((p) => `${p.key} ${p.value}`).join(' ')}`)
          .join(' ')
      : '';
    const alertText = Array.isArray(sm.irreducible_core?.examined_alerts)
      ? sm.irreducible_core.examined_alerts.join(' ')
      : '';
    const mnText = sm.mnemonic
      ? `${sm.mnemonic.phrase || ''} ${sm.mnemonic.imagery || ''} ${(sm.mnemonic.mappings || []).map((m) => `${m.token} ${m.meaning}`).join(' ')}`
      : '';
    const fullText = stripHtml(
      [
        sm.essence,
        (sm.intro_paragraphs || []).join(' '),
        (sm.clinical_bridge || []).join(' '),
        sm.clinical_pearl,
        trapText,
        tableText,
        kvText,
        alertText,
        mnText,
        (sm.food_for_thought || []).join(' ')
      ]
        .filter(Boolean)
        .join(' ')
    );

    docs.push({
      type: 'submodule',
      slug,
      subject_code: subjectCode,
      subject_name: subjectName,
      unit_id: sm.unit_id || '',
      sm_id: sm.sm_id || '',
      title: `${sm.sm_id || 'SM'} · ${sm.title || 'Sub-Module'}`,
      body: fullText,
      search_haystack: `${sm.sm_id || ''} ${sm.title || ''} ${fullText}`.toLowerCase()
    });
  }

  const speedCards = packObj?.subject_map?.speed_reference_cards || [];
  for (const card of speedCards) {
    const body = stripHtml((card.anchors || []).join(' · '));
    docs.push({
      type: 'speed_card',
      slug,
      subject_code: subjectCode,
      subject_name: subjectName,
      unit_id: card.unit_id || '',
      sm_id: '',
      title: card.title || 'Speed Reference',
      body,
      search_haystack: `${card.title || ''} ${body}`.toLowerCase()
    });
  }

  const discRows = packObj?.subject_map?.cross_unit_discriminations || [];
  for (const row of discRows) {
    const body = stripHtml(`${row.unit_a || ''} vs ${row.unit_b || ''}: ${row.why_link_matters || ''}`);
    docs.push({
      type: 'discrimination',
      slug,
      subject_code: subjectCode,
      subject_name: subjectName,
      unit_id: row.unit_a || '',
      sm_id: '',
      title: row.concept || 'Cross-Unit Discrimination',
      body,
      search_haystack: `${row.concept || ''} ${body}`.toLowerCase()
    });
  }

  const questions = packObj?.questions || [];
  for (const q of questions) {
    const qUid = q.q_uid || q.qid || '';
    const optsText = Array.isArray(q.options)
      ? q.options.map((o) => `${o.label || ''}) ${o.text || ''}`).join(' ')
      : '';
    const explText = stripHtml(q.explanation_html || '');
    const stemText = stripHtml(q.stem || q.stem_text || '');
    const fullText = `${stemText} ${optsText} ${explText}`.trim();

    docs.push({
      type: 'question',
      slug,
      subject_code: subjectCode,
      subject_name: subjectName,
      unit_id: q.unit_id || '',
      sm_id: q.sm_id || '',
      q_uid: qUid,
      institute: q.institute || '',
      title: q.topic_hint || `${subjectCode} MCQ`,
      body: fullText,
      search_haystack: `${q.topic_hint || ''} ${fullText}`.toLowerCase()
    });
  }

  return docs;
}

// Shared in-memory store for bare environments or quota fallbacks
const MEMORY_STORE = {
  installed_packs: new Map(),
  pack_blobs: new Map(),
  tier2_assets: new Map(),
  tier2_packs: new Map(),
  tier3_pins: new Map(),
  kv_state: new Map(),
  search_index: new Map()
};

export class MedAtlasStorage {
  constructor(options = {}) {
    this._lsPrefix = options.localStoragePrefix || LS_PREFIX;
    this._dbName = options.dbName || DB_NAME;
    this._mem = options.memoryStore || MEMORY_STORE;
    this._db = null;
    this._opfsRoot = null;
    this._initPromise = null;
    this._capabilities = {
      backend: 'memory',
      opfs: false,
      idb: false,
      localStorage: false
    };
  }

  static _getDefault() {
    if (!MedAtlasStorage._defaultInstance) {
      MedAtlasStorage._defaultInstance = new MedAtlasStorage();
    }
    return MedAtlasStorage._defaultInstance;
  }

  static init() {
    return MedAtlasStorage._getDefault().init();
  }
  static savePack(slug, packObj, meta) {
    return MedAtlasStorage._getDefault().savePack(slug, packObj, meta);
  }
  static getPack(slug) {
    return MedAtlasStorage._getDefault().getPack(slug);
  }
  static listInstalledPacks() {
    return MedAtlasStorage._getDefault().listInstalledPacks();
  }
  static removePack(slug) {
    return MedAtlasStorage._getDefault().removePack(slug);
  }
  static saveTier2Asset(hash, blobOrMeta) {
    return MedAtlasStorage._getDefault().saveTier2Asset(hash, blobOrMeta);
  }
  static getTier2Asset(hash) {
    return MedAtlasStorage._getDefault().getTier2Asset(hash);
  }
  static saveTier2PackMeta(slug, hashes, bytes) {
    return MedAtlasStorage._getDefault().saveTier2PackMeta(slug, hashes, bytes);
  }
  static hasTier2Pack(slug) {
    return MedAtlasStorage._getDefault().hasTier2Pack(slug);
  }
  static removeTier2Pack(slug) {
    return MedAtlasStorage._getDefault().removeTier2Pack(slug);
  }
  static pinTier3Asset(slug, unitId, meta) {
    return MedAtlasStorage._getDefault().pinTier3Asset(slug, unitId, meta);
  }
  static getTier3Pins(slug) {
    return MedAtlasStorage._getDefault().getTier3Pins(slug);
  }
  static unpinTier3Asset(slug, unitId) {
    return MedAtlasStorage._getDefault().unpinTier3Asset(slug, unitId);
  }
  static getFSRSState() {
    return MedAtlasStorage._getDefault().getFSRSState();
  }
  static saveFSRSState(state) {
    return MedAtlasStorage._getDefault().saveFSRSState(state);
  }
  static getTrapStats() {
    return MedAtlasStorage._getDefault().getTrapStats();
  }
  static saveTrapStats(stats) {
    return MedAtlasStorage._getDefault().saveTrapStats(stats);
  }
  static searchInstalled(query) {
    return MedAtlasStorage._getDefault().searchInstalled(query);
  }

  _hasLocalStorage() {
    try {
      const ls = globalThis.localStorage;
      if (!ls || typeof ls.getItem !== 'function' || typeof ls.setItem !== 'function') {
        return false;
      }
      const probe = `${this._lsPrefix}__probe__`;
      ls.setItem(probe, '1');
      ls.removeItem(probe);
      return true;
    } catch (_err) {
      return false;
    }
  }

  async _initOPFS() {
    try {
      const getDir = globalThis.navigator?.storage?.getDirectory;
      if (typeof getDir !== 'function') return null;
      const root = await getDir.call(globalThis.navigator.storage);
      if (!root || typeof root.getDirectoryHandle !== 'function') return null;
      await root.getDirectoryHandle('packs', { create: true });
      await root.getDirectoryHandle('media', { create: true });
      return root;
    } catch (_err) {
      return null;
    }
  }

  async _initIDB() {
    try {
      const idb = globalThis.indexedDB;
      if (!idb || typeof idb.open !== 'function') return null;
      return await new Promise((resolve) => {
        try {
          const req = idb.open(this._dbName, DB_VERSION);
          req.onupgradeneeded = (event) => {
            const db = event?.target?.result || req.result;
            const ensureStore = (name, keyPath) => {
              if (!db.objectStoreNames.contains(name)) {
                db.createObjectStore(name, { keyPath });
              }
            };
            ensureStore(STORES.PACKS_META, 'slug');
            ensureStore(STORES.PACK_BLOBS, 'slug');
            ensureStore(STORES.TIER2_ASSETS, 'hash');
            ensureStore(STORES.TIER2_PACKS, 'slug');
            ensureStore(STORES.TIER3_PINS, 'key');
            ensureStore(STORES.KV_STATE, 'key');
            ensureStore(STORES.SEARCH_INDEX, 'slug');
          };
          req.onsuccess = () => resolve(req.result);
          req.onerror = () => resolve(null);
        } catch (_err) {
          resolve(null);
        }
      });
    } catch (_err) {
      return null;
    }
  }

  async init() {
    if (this._initPromise) return this._initPromise;
    this._initPromise = (async () => {
      const [opfsRoot, db] = await Promise.all([this._initOPFS(), this._initIDB()]);
      this._opfsRoot = opfsRoot;
      this._db = db;
      const hasLS = this._hasLocalStorage();

      let backend = 'memory';
      if (opfsRoot && db) backend = 'opfs+idb';
      else if (opfsRoot) backend = 'opfs';
      else if (db) backend = 'idb';
      else if (hasLS) backend = 'localStorage';

      this._capabilities = {
        backend,
        opfs: Boolean(opfsRoot),
        idb: Boolean(db),
        localStorage: hasLS
      };
      return { ...this._capabilities };
    })();
    return this._initPromise;
  }

  async _ensureInit() {
    await this.init();
  }

  // ── IndexedDB Low-Level Helpers ───────────────────────────────────────────
  _idbPut(storeName, value) {
    if (!this._db) return Promise.resolve(false);
    return new Promise((resolve) => {
      try {
        const tx = this._db.transaction(storeName, 'readwrite');
        const store = tx.objectStore(storeName);
        const req = store.put(value);
        req.onsuccess = () => resolve(true);
        req.onerror = () => resolve(false);
        tx.onerror = () => resolve(false);
      } catch (_err) {
        resolve(false);
      }
    });
  }

  _idbGet(storeName, key) {
    if (!this._db) return Promise.resolve(undefined);
    return new Promise((resolve) => {
      try {
        const tx = this._db.transaction(storeName, 'readonly');
        const store = tx.objectStore(storeName);
        const req = store.get(key);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => resolve(undefined);
      } catch (_err) {
        resolve(undefined);
      }
    });
  }

  _idbDelete(storeName, key) {
    if (!this._db) return Promise.resolve(false);
    return new Promise((resolve) => {
      try {
        const tx = this._db.transaction(storeName, 'readwrite');
        const store = tx.objectStore(storeName);
        const req = store.delete(key);
        req.onsuccess = () => resolve(true);
        req.onerror = () => resolve(false);
      } catch (_err) {
        resolve(false);
      }
    });
  }

  _idbGetAll(storeName) {
    if (!this._db) return Promise.resolve(null);
    return new Promise((resolve) => {
      try {
        const tx = this._db.transaction(storeName, 'readonly');
        const store = tx.objectStore(storeName);
        if (typeof store.getAll === 'function') {
          const req = store.getAll();
          req.onsuccess = () => resolve(req.result || []);
          req.onerror = () => resolve(null);
          return;
        }
        const items = [];
        const req = store.openCursor();
        req.onsuccess = (ev) => {
          const cursor = ev?.target?.result || req.result;
          if (cursor) {
            items.push(cursor.value);
            cursor.continue();
          } else {
            resolve(items);
          }
        };
        req.onerror = () => resolve(null);
      } catch (_err) {
        resolve(null);
      }
    });
  }

  // ── OPFS Low-Level Helpers ────────────────────────────────────────────────
  async _opfsWriteText(subdir, filename, text) {
    if (!this._opfsRoot) return false;
    try {
      const dir = await this._opfsRoot.getDirectoryHandle(subdir, { create: true });
      const fileHandle = await dir.getFileHandle(filename, { create: true });
      const writable = await fileHandle.createWritable();
      await writable.write(text);
      await writable.close();
      return true;
    } catch (_err) {
      return false;
    }
  }

  async _opfsReadText(subdir, filename) {
    if (!this._opfsRoot) return null;
    try {
      const dir = await this._opfsRoot.getDirectoryHandle(subdir, { create: false });
      const fileHandle = await dir.getFileHandle(filename, { create: false });
      const file = await fileHandle.getFile();
      return await file.text();
    } catch (_err) {
      return null;
    }
  }

  async _opfsWriteBinary(subdir, filename, data) {
    if (!this._opfsRoot) return false;
    try {
      const dir = await this._opfsRoot.getDirectoryHandle(subdir, { create: true });
      const fileHandle = await dir.getFileHandle(filename, { create: true });
      const writable = await fileHandle.createWritable();
      await writable.write(data);
      await writable.close();
      return true;
    } catch (_err) {
      return false;
    }
  }

  async _opfsReadFile(subdir, filename) {
    if (!this._opfsRoot) return null;
    try {
      const dir = await this._opfsRoot.getDirectoryHandle(subdir, { create: false });
      const fileHandle = await dir.getFileHandle(filename, { create: false });
      return await fileHandle.getFile();
    } catch (_err) {
      return null;
    }
  }

  async _opfsRemove(subdir, filename) {
    if (!this._opfsRoot) return false;
    try {
      const dir = await this._opfsRoot.getDirectoryHandle(subdir, { create: false });
      await dir.removeEntry(filename);
      return true;
    } catch (_err) {
      return false;
    }
  }

  // ── localStorage Helpers ──────────────────────────────────────────────────
  _lsSetJSON(key, value) {
    if (!this._hasLocalStorage()) return false;
    try {
      globalThis.localStorage.setItem(`${this._lsPrefix}${key}`, JSON.stringify(value));
      return true;
    } catch (_err) {
      return false;
    }
  }

  _lsGetJSON(key, fallback = undefined) {
    if (!this._hasLocalStorage()) return fallback;
    try {
      const raw = globalThis.localStorage.getItem(`${this._lsPrefix}${key}`);
      if (raw == null) return fallback;
      return JSON.parse(raw);
    } catch (_err) {
      return fallback;
    }
  }

  _lsRemove(key) {
    if (!this._hasLocalStorage()) return false;
    try {
      globalThis.localStorage.removeItem(`${this._lsPrefix}${key}`);
      return true;
    } catch (_err) {
      return false;
    }
  }

  // ── Generic Store Put/Get/Delete/GetAll (IDB -> localStorage -> Memory) ───
  async _putRecord(storeName, key, value) {
    this._mem[storeName].set(key, value);
    if (this._db) {
      const ok = await this._idbPut(storeName, value);
      if (ok) return true;
    }
    const mapObj = this._lsGetJSON(`store::${storeName}`, {});
    mapObj[key] = value;
    this._lsSetJSON(`store::${storeName}`, mapObj);
    return true;
  }

  async _getRecord(storeName, key) {
    if (this._db) {
      const rec = await this._idbGet(storeName, key);
      if (rec !== undefined) {
        this._mem[storeName].set(key, rec);
        return rec;
      }
    }
    const mapObj = this._lsGetJSON(`store::${storeName}`, null);
    if (mapObj && Object.prototype.hasOwnProperty.call(mapObj, key)) {
      this._mem[storeName].set(key, mapObj[key]);
      return mapObj[key];
    }
    return this._mem[storeName].get(key) ?? null;
  }

  async _deleteRecord(storeName, key) {
    const hadMem = this._mem[storeName].delete(key);
    let hadPersisted = false;
    if (this._db) {
      const existing = await this._idbGet(storeName, key);
      if (existing !== undefined) {
        hadPersisted = true;
        await this._idbDelete(storeName, key);
      }
    }
    const mapObj = this._lsGetJSON(`store::${storeName}`, null);
    if (mapObj && Object.prototype.hasOwnProperty.call(mapObj, key)) {
      hadPersisted = true;
      delete mapObj[key];
      this._lsSetJSON(`store::${storeName}`, mapObj);
    }
    return hadMem || hadPersisted;
  }

  async _getAllRecords(storeName) {
    if (this._db) {
      const rows = await this._idbGetAll(storeName);
      if (Array.isArray(rows)) {
        return rows;
      }
    }
    const mapObj = this._lsGetJSON(`store::${storeName}`, null);
    if (mapObj && typeof mapObj === 'object') {
      return Object.values(mapObj);
    }
    return Array.from(this._mem[storeName].values());
  }

  // ── Tier 1 Subject Pack API ───────────────────────────────────────────────
  async savePack(slug, packObj, meta = {}) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug || packObj?.slug);
    if (!normSlug) throw new Error('savePack requires a valid pack slug');
    if (!packObj || typeof packObj !== 'object') {
      throw new Error('savePack requires a pack object');
    }

    const serialized = JSON.stringify(packObj);
    const submodules = collectPackSubmodules(packObj);
    const now = new Date().toISOString();

    const opfsOk = await this._opfsWriteText('packs', `${normSlug}.pack.json`, serialized);
    if (!opfsOk) {
      if (this._db) {
        await this._idbPut(STORES.PACK_BLOBS, { slug: normSlug, data: packObj });
      } else {
        this._lsSetJSON(`pack_blob::${normSlug}`, packObj);
      }
    }
    this._mem.pack_blobs.set(normSlug, packObj);

    const record = {
      slug: normSlug,
      subject_code: meta.subject_code || packObj.subject_code || normSlug.toUpperCase(),
      name: meta.name || packObj.subject_meta?.name || packObj.subject_map?.subject_name || normSlug,
      emoji: meta.emoji || packObj.subject_meta?.emoji || '',
      phase: meta.phase || packObj.subject_meta?.phase || '',
      sha256: meta.sha256 || packObj.sha256 || '',
      stored_json_sha256: meta.stored_json_sha256 || '',
      bytes: meta.bytes || serialized.length,
      counts: meta.counts || {
        units: packObj.subject_map?.units?.length || packObj.units?.length || 0,
        submodules: submodules.length,
        questions: packObj.questions?.length || 0,
        tier2_images: packObj.media_manifest?.tier2_images?.length || 0,
        tier3_av:
          packObj.media_manifest?.tier3_av?.length ||
          packObj.media_manifest?.tier3_streams?.length ||
          0
      },
      tier1: true,
      storage_layer: opfsOk ? 'opfs' : this._db ? 'idb' : this._hasLocalStorage() ? 'localStorage' : 'memory',
      installed_at: meta.installed_at || now,
      updated_at: now
    };

    await this._putRecord(STORES.PACKS_META, normSlug, record);

    const searchDocs = buildSearchDocs(normSlug, packObj);
    await this._putRecord(STORES.SEARCH_INDEX, normSlug, {
      slug: normSlug,
      subject_code: record.subject_code,
      docs: searchDocs
    });

    return record;
  }

  async getPack(slug) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    if (!normSlug) return null;

    if (this._opfsRoot) {
      const txt = await this._opfsReadText('packs', `${normSlug}.pack.json`);
      if (txt) {
        try {
          const parsed = JSON.parse(txt);
          this._mem.pack_blobs.set(normSlug, parsed);
          return parsed;
        } catch (_err) {
          return null;
        }
      }
    }

    if (this._db) {
      const blobRec = await this._idbGet(STORES.PACK_BLOBS, normSlug);
      if (blobRec && blobRec.data) {
        this._mem.pack_blobs.set(normSlug, blobRec.data);
        return blobRec.data;
      }
    }

    const lsPack = this._lsGetJSON(`pack_blob::${normSlug}`, null);
    if (lsPack) {
      this._mem.pack_blobs.set(normSlug, lsPack);
      return lsPack;
    }

    return this._mem.pack_blobs.get(normSlug) || null;
  }

  async listInstalledPacks() {
    await this._ensureInit();
    const records = await this._getAllRecords(STORES.PACKS_META);
    const tier2List = await this._getAllRecords(STORES.TIER2_PACKS);
    const tier2Set = new Set(tier2List.map((r) => r.slug));
    const pinList = await this._getAllRecords(STORES.TIER3_PINS);
    const pinCounts = new Map();
    for (const p of pinList) {
      pinCounts.set(p.slug, (pinCounts.get(p.slug) || 0) + 1);
    }

    return records
      .filter((r) => r && r.slug)
      .map((r) => ({
        ...r,
        tier2: tier2Set.has(r.slug),
        tier3_pins: pinCounts.get(r.slug) || 0
      }))
      .sort((a, b) => String(a.slug).localeCompare(String(b.slug)));
  }

  async removePack(slug) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    if (!normSlug) return false;

    const opfsRemoved = await this._opfsRemove('packs', `${normSlug}.pack.json`);
    const idbBlobRemoved = this._db ? await this._idbDelete(STORES.PACK_BLOBS, normSlug) : false;
    const lsBlobRemoved = this._lsRemove(`pack_blob::${normSlug}`);
    const memBlobRemoved = this._mem.pack_blobs.delete(normSlug);
    const metaRemoved = await this._deleteRecord(STORES.PACKS_META, normSlug);
    await this._deleteRecord(STORES.SEARCH_INDEX, normSlug);

    // Cascade purge Tier 2 & Tier 3 assets for this subject
    await this.removeTier2Pack(normSlug);
    const pins = await this.getTier3Pins(normSlug);
    for (const pin of pins) {
      await this.unpinTier3Asset(normSlug, pin.unit_id);
    }

    return Boolean(opfsRemoved || idbBlobRemoved || lsBlobRemoved || memBlobRemoved || metaRemoved);
  }

  // ── Tier 2 Clinical Image Assets ──────────────────────────────────────────
  async saveTier2Asset(hash, blobOrMeta) {
    await this._ensureInit();
    const cleanHash = sanitizeName(hash);
    if (!cleanHash) throw new Error('saveTier2Asset requires a valid hash');

    const isBlobLike =
      (typeof Blob !== 'undefined' && blobOrMeta instanceof Blob) ||
      blobOrMeta instanceof ArrayBuffer ||
      ArrayBuffer.isView(blobOrMeta);

    let opfsOk = false;
    let storedPayload = blobOrMeta;

    if (isBlobLike) {
      opfsOk = await this._opfsWriteBinary('media', cleanHash, blobOrMeta);
      storedPayload = {
        hash: cleanHash,
        kind: 'binary',
        bytes: blobOrMeta.size ?? blobOrMeta.byteLength ?? 0,
        mimeType: blobOrMeta.type || 'application/octet-stream',
        opfs: opfsOk,
        data: opfsOk ? null : blobOrMeta,
        stored_at: new Date().toISOString()
      };
    } else if (blobOrMeta && typeof blobOrMeta === 'object') {
      const { blob, ...rest } = blobOrMeta;
      if (blob) {
        opfsOk = await this._opfsWriteBinary('media', cleanHash, blob);
      }
      storedPayload = {
        hash: cleanHash,
        kind: blob ? 'binary+meta' : 'meta',
        ...rest,
        ...(opfsOk ? {} : blob ? { blob } : {}),
        opfs: opfsOk,
        stored_at: rest.stored_at || new Date().toISOString()
      };
    } else {
      storedPayload = {
        hash: cleanHash,
        kind: 'value',
        value: blobOrMeta,
        stored_at: new Date().toISOString()
      };
    }

    this._mem.tier2_assets.set(cleanHash, blobOrMeta);
    if (this._db) {
      await this._idbPut(STORES.TIER2_ASSETS, storedPayload);
    } else {
      // Avoid throwing on non-JSON Blob in localStorage
      const safeLS = { ...storedPayload };
      if (safeLS.data && typeof safeLS.data !== 'string') delete safeLS.data;
      if (safeLS.blob && typeof safeLS.blob !== 'string') delete safeLS.blob;
      const mapObj = this._lsGetJSON(`store::${STORES.TIER2_ASSETS}`, {});
      mapObj[cleanHash] = safeLS;
      this._lsSetJSON(`store::${STORES.TIER2_ASSETS}`, mapObj);
    }

    return { hash: cleanHash, opfs: opfsOk };
  }

  async getTier2Asset(hash) {
    await this._ensureInit();
    const cleanHash = sanitizeName(hash);
    if (!cleanHash) return null;

    if (this._opfsRoot) {
      const file = await this._opfsReadFile('media', cleanHash);
      if (file) return file;
    }

    const mem = this._mem.tier2_assets.get(cleanHash);
    if (mem !== undefined) return mem;

    const rec = await this._getRecord(STORES.TIER2_ASSETS, cleanHash);
    if (!rec) return null;
    if (rec.data !== undefined && rec.data !== null) return rec.data;
    return rec;
  }

  async saveTier2PackMeta(slug, hashes = [], bytes = 0) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    if (!normSlug) throw new Error('saveTier2PackMeta requires a slug');
    const record = {
      slug: normSlug,
      hashes: Array.from(new Set(hashes.map((h) => sanitizeName(h)).filter(Boolean))),
      bytes: Number(bytes) || 0,
      installed_at: new Date().toISOString()
    };
    await this._putRecord(STORES.TIER2_PACKS, normSlug, record);
    return record;
  }

  async hasTier2Pack(slug) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    if (!normSlug) return false;
    const rec = await this._getRecord(STORES.TIER2_PACKS, normSlug);
    return Boolean(rec && rec.slug === normSlug);
  }

  async removeTier2Pack(slug) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    if (!normSlug) return false;

    const rec = await this._getRecord(STORES.TIER2_PACKS, normSlug);
    if (!rec) return false;

    await this._deleteRecord(STORES.TIER2_PACKS, normSlug);
    const otherPacks = await this._getAllRecords(STORES.TIER2_PACKS);
    const stillReferenced = new Set();
    for (const p of otherPacks) {
      for (const h of p.hashes || []) stillReferenced.add(h);
    }

    for (const h of rec.hashes || []) {
      if (!stillReferenced.has(h)) {
        await this._opfsRemove('media', h);
        await this._deleteRecord(STORES.TIER2_ASSETS, h);
      }
    }
    return true;
  }

  // ── Tier 3 Video / Audio Offline Pins ─────────────────────────────────────
  async pinTier3Asset(slug, unitId, meta = {}) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    const unitKey = String(unitId || 'ALL').trim();
    if (!normSlug) throw new Error('pinTier3Asset requires a slug');
    const key = `${normSlug}::${unitKey}`;
    const record = {
      key,
      slug: normSlug,
      unit_id: unitKey,
      ...meta,
      pinned_at: meta.pinned_at || new Date().toISOString()
    };
    await this._putRecord(STORES.TIER3_PINS, key, record);
    return record;
  }

  async getTier3Pins(slug) {
    await this._ensureInit();
    const all = await this._getAllRecords(STORES.TIER3_PINS);
    if (!slug) return all;
    const normSlug = sanitizeName(slug);
    return all.filter((item) => item && item.slug === normSlug);
  }

  async unpinTier3Asset(slug, unitId) {
    await this._ensureInit();
    const normSlug = sanitizeName(slug);
    const unitKey = String(unitId || 'ALL').trim();
    if (!normSlug) return false;
    return this._deleteRecord(STORES.TIER3_PINS, `${normSlug}::${unitKey}`);
  }

  // ── FSRS v5 & Trap Analytics State ────────────────────────────────────────
  async getFSRSState() {
    await this._ensureInit();
    const rec = await this._getRecord(STORES.KV_STATE, 'fsrs_state');
    return rec && typeof rec === 'object' && 'value' in rec ? rec.value : {};
  }

  async saveFSRSState(state) {
    await this._ensureInit();
    const payload = state && typeof state === 'object' ? state : {};
    await this._putRecord(STORES.KV_STATE, 'fsrs_state', {
      key: 'fsrs_state',
      value: payload,
      updated_at: new Date().toISOString()
    });
    return payload;
  }

  async getTrapStats() {
    await this._ensureInit();
    const rec = await this._getRecord(STORES.KV_STATE, 'trap_stats');
    return rec && typeof rec === 'object' && 'value' in rec ? rec.value : DEFAULT_TRAP_STATS();
  }

  async saveTrapStats(stats) {
    await this._ensureInit();
    const payload = stats && typeof stats === 'object' ? stats : DEFAULT_TRAP_STATS();
    await this._putRecord(STORES.KV_STATE, 'trap_stats', {
      key: 'trap_stats',
      value: payload,
      updated_at: new Date().toISOString()
    });
    return payload;
  }

  // ── Offline Search Across Installed Subject Packs ─────────────────────────
  async searchInstalled(query, options = {}) {
    await this._ensureInit();
    const cleanQ = String(query || '').trim().toLowerCase();
    if (!cleanQ) return [];

    const terms = cleanQ.split(/\s+/).filter(Boolean);
    const subjectFilter = options.subject ? String(options.subject).trim().toUpperCase() : '';
    const limit = Math.max(1, Math.min(200, Number(options.limit) || 40));

    let indexRows = await this._getAllRecords(STORES.SEARCH_INDEX);
    if (!indexRows.length) {
      // Rebuild index from installed packs if needed
      const installed = await this.listInstalledPacks();
      indexRows = [];
      for (const meta of installed) {
        const pack = await this.getPack(meta.slug);
        if (pack) {
          const docs = buildSearchDocs(meta.slug, pack);
          const row = { slug: meta.slug, subject_code: meta.subject_code, docs };
          await this._putRecord(STORES.SEARCH_INDEX, meta.slug, row);
          indexRows.push(row);
        }
      }
    }

    const matches = [];
    for (const row of indexRows) {
      if (!row || !Array.isArray(row.docs)) continue;
      if (subjectFilter && String(row.subject_code || '').toUpperCase() !== subjectFilter) continue;

      for (const doc of row.docs) {
        const haystack = doc.search_haystack || '';
        let allPresent = true;
        let score = 0;
        for (const t of terms) {
          if (!haystack.includes(t)) {
            allPresent = false;
            break;
          }
          score += 10;
          if ((doc.title || '').toLowerCase().includes(t)) score += 15;
        }
        if (!allPresent) continue;
        if (haystack.includes(cleanQ)) score += 20;
        if (doc.type === 'submodule') score += 5;

        matches.push({
          type: doc.type,
          slug: doc.slug,
          subject_code: doc.subject_code,
          subject_name: doc.subject_name,
          unit_id: doc.unit_id,
          sm_id: doc.sm_id,
          q_uid: doc.q_uid || null,
          institute: doc.institute || null,
          title: doc.title,
          snippet: makeSnippet(doc.body || doc.title, terms),
          score
        });
      }
    }

    matches.sort((a, b) => b.score - a.score || String(a.title).localeCompare(String(b.title)));
    return matches.slice(0, limit);
  }
}

export default MedAtlasStorage;
