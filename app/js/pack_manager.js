/* MedAtlas OS — Granular Per-Subject Module Pack Manager (Tiers 1–3) */

import { MedAtlasStorage } from './storage.js';

const PACK_CACHE_NAME = 'medatlas-packs-v2';
const MEDIA_CACHE_NAME = 'medatlas-media-v2';

// Pure-JS SHA-256 fallback when crypto.subtle is unavailable (e.g., restricted environments)
const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
]);

function sha256Fallback(bytes) {
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));
  const len = bytes.length;
  const bitLen = len * 8;
  const paddedLen = Math.ceil((len + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(bytes);
  padded[len] = 0x80;
  const view = new DataView(padded.buffer);
  view.setUint32(paddedLen - 8, Math.floor(bitLen / 0x100000000), false);
  view.setUint32(paddedLen - 4, bitLen >>> 0, false);

  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;
  const w = new Uint32Array(64);

  for (let i = 0; i < paddedLen; i += 64) {
    for (let j = 0; j < 16; j++) w[j] = view.getUint32(i + j * 4, false);
    for (let j = 16; j < 64; j++) {
      const s0 = rotr(w[j - 15], 7) ^ rotr(w[j - 15], 18) ^ (w[j - 15] >>> 3);
      const s1 = rotr(w[j - 2], 17) ^ rotr(w[j - 2], 19) ^ (w[j - 2] >>> 10);
      w[j] = (w[j - 16] + s0 + w[j - 7] + s1) >>> 0;
    }
    let a = h0;
    let b = h1;
    let c = h2;
    let d = h3;
    let e = h4;
    let f = h5;
    let g = h6;
    let h = h7;
    for (let j = 0; j < 64; j++) {
      const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + SHA256_K[j] + w[j]) >>> 0;
      const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;
      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }
    h0 = (h0 + a) >>> 0;
    h1 = (h1 + b) >>> 0;
    h2 = (h2 + c) >>> 0;
    h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0;
    h5 = (h5 + f) >>> 0;
    h6 = (h6 + g) >>> 0;
    h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7]
    .map((n) => n.toString(16).padStart(8, '0'))
    .join('');
}

async function computeSha256Hex(input) {
  const bytes =
    typeof input === 'string'
      ? new TextEncoder().encode(input)
      : input instanceof Uint8Array
      ? input
      : new Uint8Array(input);

  if (globalThis.crypto?.subtle?.digest) {
    const digest = await globalThis.crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  }
  return sha256Fallback(bytes);
}

async function gunzipBytes(compressedBytes) {
  if (typeof DecompressionStream === 'function') {
    const ds = new DecompressionStream('gzip');
    const stream = new Response(compressedBytes).body.pipeThrough(ds);
    const buf = await new Response(stream).arrayBuffer();
    return new Uint8Array(buf);
  }
  throw new Error('DecompressionStream("gzip") is not supported in this runtime');
}

function escapeHtml(text) {
  return String(text ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatBytes(bytes) {
  const n = Number(bytes) || 0;
  if (n <= 0) return '0 B';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

function collectSubmodules(packObj) {
  const out = [];
  if (Array.isArray(packObj?.submodules)) {
    for (const sm of packObj.submodules) {
      if (sm && typeof sm === 'object') out.push(sm);
    }
  }
  if (Array.isArray(packObj?.units)) {
    for (const u of packObj.units) {
      if (Array.isArray(u?.submodules)) {
        for (const sm of u.submodules) {
          if (sm && typeof sm === 'object') out.push(sm);
        }
      }
    }
  }
  return out;
}

function validatePackStructure(packObj, expectedCode) {
  const errors = [];
  if (!packObj || typeof packObj !== 'object') {
    return ['Pack payload is not a JSON object'];
  }
  if (!packObj.subject_map || typeof packObj.subject_map !== 'object') {
    errors.push('Missing subject_map object');
  } else {
    if (!Array.isArray(packObj.subject_map.units)) {
      errors.push('subject_map.units must be an array');
    }
  }
  const submodules = collectSubmodules(packObj);
  const hasTopOrNestedArray =
    Array.isArray(packObj.submodules) ||
    (Array.isArray(packObj.units) && packObj.units.some((u) => Array.isArray(u.submodules)));
  if (!hasTopOrNestedArray) {
    errors.push('Missing submodules array');
  } else if (submodules.length === 0) {
    errors.push('Pack contains 0 submodules');
  }
  if (expectedCode && packObj.subject_code && packObj.subject_code !== expectedCode) {
    errors.push(`subject_code mismatch (${packObj.subject_code} !== ${expectedCode})`);
  }
  return errors;
}

const MODAL_BOUND_CONTAINERS = new WeakSet();

export class PackManager {
  constructor(options = {}) {
    this._storage = options.storage || MedAtlasStorage;
    this._baseUrl = options.baseUrl || '';
    this._catalogUrl = options.catalogUrl || 'packs/catalog.json';
    this._catalog = null;
  }

  static _getDefault() {
    if (!PackManager._defaultInstance) {
      PackManager._defaultInstance = new PackManager();
    }
    return PackManager._defaultInstance;
  }

  static loadCatalog(options) {
    return PackManager._getDefault().loadCatalog(options);
  }
  static installTier1(slug, onProgress) {
    return PackManager._getDefault().installTier1(slug, onProgress);
  }
  static verifyPack(slug) {
    return PackManager._getDefault().verifyPack(slug);
  }
  static removeTier1(slug) {
    return PackManager._getDefault().removeTier1(slug);
  }
  static installTier2(slug, onProgress) {
    return PackManager._getDefault().installTier2(slug, onProgress);
  }
  static removeTier2(slug) {
    return PackManager._getDefault().removeTier2(slug);
  }
  static pinTier3(slug, unitId, onProgress) {
    return PackManager._getDefault().pinTier3(slug, unitId, onProgress);
  }
  static streamTier3(url) {
    return PackManager._getDefault().streamTier3(url);
  }
  static unpinTier3(slug, unitId) {
    return PackManager._getDefault().unpinTier3(slug, unitId);
  }
  static renderPackModal(container, opts) {
    return PackManager._getDefault().renderPackModal(container, opts);
  }

  _resolveUrl(relOrAbs) {
    if (!relOrAbs) return '';
    if (/^https?:\/\//i.test(relOrAbs)) return relOrAbs;
    if (this._baseUrl) {
      return new URL(relOrAbs, this._baseUrl).toString();
    }
    return relOrAbs;
  }

  async _putCache(url, response) {
    try {
      if (!globalThis.caches?.open) return;
      const cache = await globalThis.caches.open(PACK_CACHE_NAME);
      await cache.put(url, response);
    } catch (_err) {
      // Ignore Cache Storage errors in restricted contexts / Node mocks
    }
  }

  async _deleteCache(url) {
    try {
      if (!globalThis.caches?.open) return;
      const cache = await globalThis.caches.open(PACK_CACHE_NAME);
      await cache.delete(url);
    } catch (_err) {
      // Ignore
    }
  }

  async loadCatalog(options = {}) {
    if (this._catalog && !options.forceRefresh) {
      return this._catalog;
    }

    const url = this._resolveUrl(this._catalogUrl);
    try {
      const res = await fetch(url);
      if (!res || !res.ok) {
        throw new Error(`HTTP ${res?.status || 'ERR'} fetching ${url}`);
      }
      if (typeof res.clone === 'function') {
        await this._putCache(url, res.clone());
      }
      const data = await res.json();
      if (!data || !Array.isArray(data.subjects)) {
        throw new Error('Invalid catalog.json format: missing subjects array');
      }
      this._catalog = data;
      return this._catalog;
    } catch (err) {
      // Try Cache Storage fallback
      if (globalThis.caches?.match) {
        try {
          const cached = await globalThis.caches.match(url);
          if (cached) {
            const data = await cached.json();
            if (data && Array.isArray(data.subjects)) {
              this._catalog = data;
              return this._catalog;
            }
          }
        } catch (_cacheErr) {
          // fall through
        }
      }

      // Fallback from locally installed packs so offline startup never crashes
      const installed = await this._storage.listInstalledPacks();
      if (installed.length > 0) {
        this._catalog = {
          catalog_version: '1.0.0',
          offline: true,
          subjects: installed.map((p) => ({
            subject_code: p.subject_code,
            slug: p.slug,
            name: p.name,
            phase: p.phase || 'Installed Offline',
            emoji: p.emoji || '📘',
            pilot_ready: true,
            json_bytes: p.bytes || 0,
            sha256: p.sha256 || '',
            counts: p.counts || {}
          }))
        };
        return this._catalog;
      }

      throw err;
    }
  }

  async _findCatalogEntry(slug) {
    const catalog = await this.loadCatalog();
    const norm = String(slug || '').trim().toLowerCase();
    return (
      catalog.subjects.find(
        (s) => s.slug.toLowerCase() === norm || String(s.subject_code || '').toLowerCase() === norm
      ) || null
    );
  }

  async _fetchBytesWithProgress(url, onProgress, slug) {
    const res = await fetch(url);
    if (!res || !res.ok) {
      throw new Error(`Failed to fetch ${url} (HTTP ${res?.status || 'ERR'})`);
    }
    const contentLength = Number(res.headers?.get?.('content-length') || 0);
    if (res.body && typeof res.body.getReader === 'function' && onProgress) {
      const reader = res.body.getReader();
      const chunks = [];
      let received = 0;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value) {
          chunks.push(value);
          received += value.byteLength;
          const pct = contentLength > 0 ? Math.min(70, Math.round((received / contentLength) * 65) + 5) : 35;
          onProgress({
            stage: 'downloading',
            slug,
            loadedBytes: received,
            totalBytes: contentLength || received,
            percent: pct,
            message: `Downloading ${formatBytes(received)}...`
          });
        }
      }
      const merged = new Uint8Array(received);
      let offset = 0;
      for (const c of chunks) {
        merged.set(c, offset);
        offset += c.byteLength;
      }
      return { bytes: merged, response: res };
    }
    const buf = await res.arrayBuffer();
    return { bytes: new Uint8Array(buf), response: res };
  }

  async installTier1(slug, onProgress) {
    const emit = typeof onProgress === 'function' ? onProgress : () => {};
    emit({ stage: 'loading_catalog', slug, percent: 5, message: `Checking catalog for ${slug}...` });

    const entry = await this._findCatalogEntry(slug);
    if (!entry) {
      throw new Error(`Subject pack not found in catalog: ${slug}`);
    }
    if (!entry.pack_url && !entry.pack_gz_url) {
      throw new Error(`Subject pack "${entry.name || slug}" is not yet compiled for offline download.`);
    }

    const canGunzip = typeof DecompressionStream === 'function';
    let rawJsonBytes = null;
    let sourceUrl = '';

    if (entry.pack_gz_url && canGunzip) {
      sourceUrl = this._resolveUrl(entry.pack_gz_url);
      try {
        const { bytes: gzBytes } = await this._fetchBytesWithProgress(sourceUrl, emit, entry.slug);
        emit({ stage: 'decompressing', slug: entry.slug, percent: 74, message: 'Decompressing gzip pack...' });
        // Note: if HTTP server transparently decompressed gzip, detect JSON prefix '{'
        if (gzBytes.length > 0 && gzBytes[0] === 0x7b) {
          rawJsonBytes = gzBytes;
        } else {
          rawJsonBytes = await gunzipBytes(gzBytes);
        }
      } catch (gzErr) {
        if (!entry.pack_url) throw gzErr;
        rawJsonBytes = null;
      }
    }

    if (!rawJsonBytes && entry.pack_url) {
      sourceUrl = this._resolveUrl(entry.pack_url);
      const { bytes } = await this._fetchBytesWithProgress(sourceUrl, emit, entry.slug);
      rawJsonBytes = bytes;
    }

    if (!rawJsonBytes || rawJsonBytes.byteLength === 0) {
      throw new Error(`Empty payload downloaded for ${entry.slug}`);
    }

    emit({ stage: 'verifying', slug: entry.slug, percent: 82, message: 'Verifying SHA-256 checksum...' });
    const computedSha = await computeSha256Hex(rawJsonBytes);
    if (entry.sha256) {
      const expected = String(entry.sha256).trim().toLowerCase();
      if (computedSha.toLowerCase() !== expected) {
        throw new Error(`SHA-256 mismatch for ${entry.slug}: expected ${expected}, got ${computedSha}`);
      }
    }

    emit({ stage: 'validating', slug: entry.slug, percent: 88, message: 'Validating Subject Map & Sub-Modules...' });
    const jsonText = new TextDecoder('utf-8').decode(rawJsonBytes);
    const packObj = JSON.parse(jsonText);
    const validationErrors = validatePackStructure(packObj, entry.subject_code);
    if (validationErrors.length > 0) {
      throw new Error(`Invalid pack schema (${entry.slug}): ${validationErrors.join('; ')}`);
    }

    emit({ stage: 'saving', slug: entry.slug, percent: 94, message: 'Saving to offline OPFS / IndexedDB...' });
    const canonicalStoredSha = await computeSha256Hex(JSON.stringify(packObj));
    const meta = await this._storage.savePack(entry.slug, packObj, {
      subject_code: entry.subject_code,
      name: entry.name,
      emoji: entry.emoji,
      phase: entry.phase,
      sha256: computedSha,
      stored_json_sha256: canonicalStoredSha,
      bytes: rawJsonBytes.byteLength,
      counts: entry.counts
    });

    if (entry.pack_url && typeof Response === 'function') {
      await this._putCache(
        this._resolveUrl(entry.pack_url),
        new Response(jsonText, {
          status: 200,
          headers: { 'Content-Type': 'application/json' }
        })
      );
    }

    emit({
      stage: 'complete',
      slug: entry.slug,
      percent: 100,
      bytes: rawJsonBytes.byteLength,
      sha256: computedSha,
      message: `${entry.name || entry.slug} installed (${formatBytes(rawJsonBytes.byteLength)})`
    });

    return {
      ok: true,
      slug: entry.slug,
      sha256: computedSha,
      bytes: rawJsonBytes.byteLength,
      meta,
      pack: packObj
    };
  }

  async verifyPack(slug) {
    const normSlug = String(slug || '').trim().toLowerCase();
    const installedList = await this._storage.listInstalledPacks();
    const meta = installedList.find((p) => p.slug === normSlug);
    const packObj = await this._storage.getPack(normSlug);

    if (!meta || !packObj) {
      return {
        valid: false,
        installed: false,
        slug: normSlug,
        sha256_match: false,
        structure_valid: false,
        errors: ['Pack is not installed']
      };
    }

    const errors = validatePackStructure(packObj, meta.subject_code);
    const structureValid = errors.length === 0;

    let shaMatch = true;
    const recomputedStoredSha = await computeSha256Hex(JSON.stringify(packObj));
    if (meta.stored_json_sha256 && recomputedStoredSha !== meta.stored_json_sha256) {
      shaMatch = false;
      errors.push('Local stored pack digest mismatch');
    }

    try {
      const catEntry = await this._findCatalogEntry(normSlug);
      if (catEntry?.sha256 && meta.sha256) {
        if (catEntry.sha256.toLowerCase() !== meta.sha256.toLowerCase()) {
          shaMatch = false;
          errors.push('Installed pack SHA-256 differs from catalog checksum');
        }
      }
    } catch (_offlineErr) {
      // Offline without catalog: rely on stored_json_sha256 verification
    }

    return {
      valid: structureValid && shaMatch,
      installed: true,
      slug: normSlug,
      sha256: meta.sha256 || recomputedStoredSha,
      sha256_match: shaMatch,
      structure_valid: structureValid,
      counts: meta.counts || {},
      errors
    };
  }

  isPackStale(installedMeta, catalogEntry) {
    if (!installedMeta || !catalogEntry) return false;
    if (!catalogEntry.pack_url && !catalogEntry.pack_gz_url) return false;
    const catSha = String(catalogEntry.sha256 || '').trim().toLowerCase();
    if (!catSha) return false;
    const instSha = String(installedMeta.sha256 || '').trim().toLowerCase();
    return !instSha || instSha !== catSha;
  }

  async refreshIfStale(slug, catalogEntry = null, installedMeta = null, onProgress = null) {
    const normSlug = String(slug || '').trim().toLowerCase();
    if (!normSlug) return { refreshed: false, reason: 'missing_slug' };
    if (globalThis.navigator?.onLine === false) {
      return { refreshed: false, reason: 'offline' };
    }

    let entry = catalogEntry;
    if (!entry) {
      try {
        const cat = await this.loadCatalog();
        if (cat?.offline) return { refreshed: false, reason: 'offline_catalog' };
        entry = (cat.subjects || []).find((s) => s.slug.toLowerCase() === normSlug) || null;
      } catch (_err) {
        return { refreshed: false, reason: 'catalog_unavailable' };
      }
    }

    let inst = installedMeta;
    if (!inst) {
      const list = await this._storage.listInstalledPacks();
      inst = list.find((p) => p.slug === normSlug) || null;
    }

    if (!this.isPackStale(inst, entry)) {
      return { refreshed: false, reason: 'up_to_date' };
    }

    const res = await this.installTier1(normSlug, onProgress);
    return { refreshed: true, result: res };
  }

  async removeTier1(slug) {
    const normSlug = String(slug || '').trim().toLowerCase();
    try {
      const entry = await this._findCatalogEntry(normSlug);
      if (entry?.pack_url) await this._deleteCache(this._resolveUrl(entry.pack_url));
      if (entry?.pack_gz_url) await this._deleteCache(this._resolveUrl(entry.pack_gz_url));
    } catch (_err) {
      // Offline catalog unavailable — proceed with storage removal
    }
    return this._storage.removePack(normSlug);
  }

  async installTier2(slug, onProgress) {
    const normSlug = String(slug || '').trim().toLowerCase();
    const emit = typeof onProgress === 'function' ? onProgress : () => {};
    const pack = await this._storage.getPack(normSlug);
    if (!pack) {
      throw new Error(`Install Tier 1 pack first for ${normSlug}`);
    }

    const images = pack.media_manifest?.tier2_images || [];
    const hashes = [];
    let totalBytes = 0;
    let cachedCount = 0;
    let manifestOnlyCount = 0;

    let mediaCache = null;
    try {
      if (globalThis.caches?.open) {
        mediaCache = await globalThis.caches.open(MEDIA_CACHE_NAME);
      }
    } catch (_err) {
      mediaCache = null;
    }

    for (let i = 0; i < images.length; i++) {
      const item = images[i];
      const hash = item.media_hash || item.sha256 || `img_${i}`;
      const fetchUrl = this._resolveUrl(item.local_path || item.url || '');
      hashes.push(hash);

      emit({
        stage: 'tier2',
        slug: normSlug,
        percent: images.length ? Math.round(((i + 1) / images.length) * 100) : 100,
        message: `Caching clinical image ${i + 1}/${images.length}...`
      });

      let cachedOk = false;
      if (fetchUrl && typeof fetch === 'function') {
        try {
          const res = await fetch(fetchUrl);
          if (res && res.ok) {
            if (mediaCache && typeof res.clone === 'function') {
              await mediaCache.put(fetchUrl, res.clone());
            }
            const buf = typeof res.arrayBuffer === 'function' ? await res.arrayBuffer() : new ArrayBuffer(0);
            const byteLen = buf.byteLength || item.bytes || 0;
            totalBytes += byteLen;
            await this._storage.saveTier2Asset(hash, {
              slug: normSlug,
              hash,
              url: fetchUrl,
              role: item.role || 'image',
              mimeType: res.headers?.get?.('content-type') || 'image/webp',
              bytes: byteLen,
              cached: true,
              blob: new Uint8Array(buf)
            });
            cachedCount++;
            cachedOk = true;
          }
        } catch (_err) {
          cachedOk = false;
        }
      }

      if (!cachedOk) {
        totalBytes += Number(item.bytes) || 0;
        await this._storage.saveTier2Asset(hash, {
          slug: normSlug,
          hash,
          url: fetchUrl,
          role: item.role || 'image',
          bytes: Number(item.bytes) || 0,
          cached: false
        });
        manifestOnlyCount++;
      }
    }

    await this._storage.saveTier2PackMeta(normSlug, hashes, totalBytes);
    emit({
      stage: 'complete',
      slug: normSlug,
      percent: 100,
      message: `Tier 2 images ready (${cachedCount} cached, ${manifestOnlyCount} manifest)`
    });

    return {
      ok: true,
      slug: normSlug,
      total: images.length,
      cached: cachedCount,
      manifest_only: manifestOnlyCount,
      bytes: totalBytes
    };
  }

  async removeTier2(slug) {
    const normSlug = String(slug || '').trim().toLowerCase();
    const pack = await this._storage.getPack(normSlug);
    if (pack && globalThis.caches?.open) {
      try {
        const mediaCache = await globalThis.caches.open(MEDIA_CACHE_NAME);
        for (const img of pack.media_manifest?.tier2_images || []) {
          const u = this._resolveUrl(img.local_path || img.url || '');
          if (u) await mediaCache.delete(u);
        }
      } catch (_err) {
        // Ignore
      }
    }
    return this._storage.removeTier2Pack(normSlug);
  }

  async pinTier3(slug, unitId = 'ALL', onProgress) {
    const normSlug = String(slug || '').trim().toLowerCase();
    const emit = typeof onProgress === 'function' ? onProgress : () => {};
    const pack = await this._storage.getPack(normSlug);
    if (!pack) {
      throw new Error(`Install Tier 1 pack first for ${normSlug}`);
    }

    const allStreams = pack.media_manifest?.tier3_av || pack.media_manifest?.tier3_streams || [];
    const matching =
      !unitId || unitId === 'ALL' || unitId === '*'
        ? allStreams
        : allStreams.filter((item) => String(item.unit_id || '') === String(unitId));

    let totalBytes = 0;
    const cachedUrls = [];
    let mediaCache = null;
    try {
      if (globalThis.caches?.open) mediaCache = await globalThis.caches.open(MEDIA_CACHE_NAME);
    } catch (_err) {
      mediaCache = null;
    }

    for (let i = 0; i < matching.length; i++) {
      const item = matching[i];
      totalBytes += Number(item.bytes) || 0;
      emit({
        stage: 'tier3',
        slug: normSlug,
        percent: matching.length ? Math.round(((i + 1) / matching.length) * 100) : 100,
        message: `Pinning Tier 3 A/V ${i + 1}/${matching.length}...`
      });
      const u = this._resolveUrl(item.url || '');
      if (u && mediaCache && typeof fetch === 'function') {
        try {
          const res = await fetch(u);
          if (res && res.ok) {
            await mediaCache.put(u, res.clone());
            cachedUrls.push(u);
          }
        } catch (_err) {
          // Offline or HLS manifest — pin metadata remains recorded
        }
      }
    }

    const pinRecord = await this._storage.pinTier3Asset(normSlug, unitId || 'ALL', {
      items: matching,
      count: matching.length,
      bytes: totalBytes,
      cached_urls: cachedUrls
    });

    return {
      ok: true,
      slug: normSlug,
      unit_id: unitId || 'ALL',
      items: matching,
      bytes: totalBytes,
      pin: pinRecord
    };
  }

  async streamTier3(url) {
    const resolved = this._resolveUrl(url);
    let cached = null;
    if (resolved && globalThis.caches?.open) {
      try {
        const mediaCache = await globalThis.caches.open(MEDIA_CACHE_NAME);
        cached = (await mediaCache.match(resolved)) || null;
      } catch (_err) {
        cached = null;
      }
    }
    return {
      url: resolved,
      mode: cached ? 'offline' : 'stream',
      offline_cached: Boolean(cached),
      response: cached
    };
  }

  async unpinTier3(slug, unitId = 'ALL') {
    const normSlug = String(slug || '').trim().toLowerCase();
    const pins = await this._storage.getTier3Pins(normSlug);
    const target = pins.find((p) => p.unit_id === String(unitId));
    if (target?.cached_urls && globalThis.caches?.open) {
      try {
        const mediaCache = await globalThis.caches.open(MEDIA_CACHE_NAME);
        for (const u of target.cached_urls) await mediaCache.delete(u);
      } catch (_err) {
        // Ignore
      }
    }
    return this._storage.unpinTier3Asset(normSlug, unitId);
  }

  async renderPackModal(container, opts = {}) {
    if (!container) return;
    const onPackChanged = typeof opts.onPackChanged === 'function' ? opts.onPackChanged : () => {};

    let catalog = { subjects: [], offline: false };
    let catalogErr = null;
    try {
      catalog = await this.loadCatalog();
    } catch (err) {
      catalogErr = err;
    }

    const installed = await this._storage.listInstalledPacks();
    const installedBySlug = new Map(installed.map((item) => [item.slug, item]));
    const totalBytes = installed.reduce((acc, p) => acc + (Number(p.bytes) || 0), 0);

    const rowsHtml = (catalog.subjects || [])
      .map((subj) => {
        const slug = subj.slug;
        const inst = installedBySlug.get(slug);
        const isInstalled = Boolean(inst);
        const hasBundle = Boolean(subj.pack_url || subj.pack_gz_url);
        const counts = inst?.counts || subj.counts || {};
        const t1Size = formatBytes(inst?.bytes || subj.gz_bytes || subj.json_bytes || 0);
        const t2Count = counts.tier2_images || 0;
        const t3Count = counts.tier3_av || 0;
        const t2Installed = Boolean(inst?.tier2);
        const t3Pins = inst?.tier3_pins || 0;

        const isStale = isInstalled && !catalog.offline && this.isPackStale(inst, subj);
        let t1Buttons = '';
        if (isInstalled) {
          t1Buttons = `
            <span class="pack-chip installed">&#10003; Installed (${escapeHtml(t1Size)})</span>
            ${isStale ? `<button type="button" class="pack-chip" data-action="install-tier1" data-slug="${escapeHtml(slug)}">&#8635; Update</button>` : ''}
            <button type="button" class="pack-chip" data-action="verify-tier1" data-slug="${escapeHtml(slug)}">Verify</button>
            <button type="button" class="pack-chip" data-action="remove-tier1" data-slug="${escapeHtml(slug)}">Remove</button>
          `;
        } else if (hasBundle) {
          t1Buttons = `
            <button type="button" class="pack-chip" data-action="install-tier1" data-slug="${escapeHtml(slug)}">
              &#11015; Install (${escapeHtml(t1Size)})
            </button>
          `;
        } else {
          t1Buttons = `<span class="pack-chip" style="opacity:.6">Coming Soon (0 B)</span>`;
        }

        let t2Buttons = '';
        if (!isInstalled) {
          t2Buttons = `<span class="pack-chip" style="opacity:.55">Requires Tier 1 (${t2Count} imgs)</span>`;
        } else if (t2Installed) {
          t2Buttons = `
            <span class="pack-chip installed">&#10003; Images Cached (${t2Count})</span>
            <button type="button" class="pack-chip" data-action="remove-tier2" data-slug="${escapeHtml(slug)}">Purge</button>
          `;
        } else {
          t2Buttons = `
            <button type="button" class="pack-chip" data-action="install-tier2" data-slug="${escapeHtml(slug)}">
              &#11015; Cache Images (${t2Count})
            </button>
          `;
        }

        let t3Buttons = '';
        if (!isInstalled) {
          t3Buttons = `<span class="pack-chip" style="opacity:.55">Requires Tier 1 (${t3Count} A/V)</span>`;
        } else if (t3Pins > 0) {
          t3Buttons = `
            <span class="pack-chip installed">&#10003; Pinned (${t3Pins})</span>
            <button type="button" class="pack-chip" data-action="unpin-tier3" data-slug="${escapeHtml(slug)}">Unpin</button>
          `;
        } else {
          t3Buttons = `
            <button type="button" class="pack-chip" data-action="pin-tier3" data-slug="${escapeHtml(slug)}">
              &#11015; Pin A/V (${t3Count})
            </button>
          `;
        }

        return `
          <div class="pack-row" data-subject-slug="${escapeHtml(slug)}" data-subject-code="${escapeHtml(subj.subject_code || '')}">
            <div>
              <strong style="color:#fff">${escapeHtml(subj.emoji || '📘')} ${escapeHtml(subj.name || slug)}</strong>
              <span style="font-family:var(--mono);font-size:10px;color:#9aa5b4;margin-left:6px">${escapeHtml(subj.subject_code || '')} · ${escapeHtml(subj.phase || '')}</span>
              <br>
              <small style="color:#9aa5b4">
                ${counts.units || 0} Units &middot; ${counts.submodules || 0} Sub-Modules &middot; ${counts.questions || 0} Qs
              </small>
            </div>
            <div class="pack-tier-col" style="display:flex;flex-wrap:wrap;gap:6px">${t1Buttons}</div>
            <div class="pack-tier-col" style="display:flex;flex-wrap:wrap;gap:6px">${t2Buttons}</div>
            <div class="pack-tier-col" style="display:flex;flex-wrap:wrap;gap:6px">${t3Buttons}</div>
          </div>
        `;
      })
      .join('');

    container.innerHTML = `
      <div style="padding:18px 20px;background:#1c1c2c;display:flex;justify-content:space-between;align-items:center;gap:12px">
        <div>
          <strong style="font-family:var(--serif);font-size:20px;color:#fff">Offline Module Pack Manager (OPFS / IndexedDB)</strong>
          <div style="font-family:var(--mono);font-size:11px;color:#9aa5b4">
            ${installed.length} of ${(catalog.subjects || []).length} modules installed &middot; ${escapeHtml(formatBytes(totalBytes))} offline
            ${catalogErr ? ` &middot; <span style="color:#ff9b90">Catalog offline</span>` : ''}
          </div>
        </div>
        <button type="button" data-action="close-modal" style="background:none;border:1px solid #444;color:#fff;padding:5px 10px;border-radius:4px;cursor:pointer">Close &times;</button>
      </div>
      <div data-pack-progress style="padding:10px 20px;background:#12121f;border-top:1px solid #26263a;display:none">
        <div data-pack-progress-text style="font-family:var(--mono);font-size:11px;color:#76d7c4;margin-bottom:6px">Ready</div>
        <progress data-pack-progress-bar value="0" max="100" style="width:100%;height:8px"></progress>
      </div>
      <div class="pack-row" style="font-family:var(--mono);font-size:11px;color:#9aa5b4;background:#10101a">
        <div>SUBJECT / EXAM VAULT</div>
        <div>TIER 1: TEXT + SVG + MCQs</div>
        <div>TIER 2: CLINICAL IMAGES</div>
        <div>TIER 3: AUDIO / VIDEO</div>
      </div>
      <div class="pack-list" style="max-height:65vh;overflow-y:auto">
        ${rowsHtml || '<div style="padding:18px;color:#9aa5b4">No catalog entries available offline.</div>'}
      </div>
    `;

    const setProgress = (info) => {
      const box = container.querySelector('[data-pack-progress]');
      const txt = container.querySelector('[data-pack-progress-text]');
      const bar = container.querySelector('[data-pack-progress-bar]');
      if (!box || !txt || !bar) return;
      box.style.display = 'block';
      txt.textContent = info.message || `${info.stage || 'Working'} (${info.percent || 0}%)`;
      bar.value = Number(info.percent) || 0;
    };

    if (!MODAL_BOUND_CONTAINERS.has(container)) {
      MODAL_BOUND_CONTAINERS.add(container);
      container.addEventListener('click', async (ev) => {
        const btn = ev.target?.closest?.('[data-action]') || (ev.target?.dataset?.action ? ev.target : null);
        if (!btn) return;
        const action = btn.dataset.action;
        const slug = btn.dataset.slug;

        if (action === 'close-modal') {
          if (typeof container.close === 'function') container.close();
          return;
        }
        if (!slug) return;

        try {
          if (action === 'install-tier1') {
            await this.installTier1(slug, setProgress);
            onPackChanged({ action, slug });
            await this.renderPackModal(container, opts);
          } else if (action === 'verify-tier1') {
            const report = await this.verifyPack(slug);
            setProgress({
              stage: 'verify',
              percent: 100,
              message: report.valid
                ? `✓ ${slug}: Verified (SHA-256 ${String(report.sha256 || '').slice(0, 12)}…)`
                : `✗ ${slug}: Verification failed (${report.errors.join(', ')})`
            });
          } else if (action === 'remove-tier1') {
            await this.removeTier1(slug);
            onPackChanged({ action, slug });
            await this.renderPackModal(container, opts);
          } else if (action === 'install-tier2') {
            await this.installTier2(slug, setProgress);
            onPackChanged({ action, slug });
            await this.renderPackModal(container, opts);
          } else if (action === 'remove-tier2') {
            await this.removeTier2(slug);
            onPackChanged({ action, slug });
            await this.renderPackModal(container, opts);
          } else if (action === 'pin-tier3') {
            await this.pinTier3(slug, 'ALL', setProgress);
            onPackChanged({ action, slug });
            await this.renderPackModal(container, opts);
          } else if (action === 'unpin-tier3') {
            await this.unpinTier3(slug, 'ALL');
            onPackChanged({ action, slug });
            await this.renderPackModal(container, opts);
          }
        } catch (err) {
          setProgress({
            stage: 'error',
            percent: 0,
            message: `Error (${slug}): ${err?.message || err}`
          });
        }
      });
    }
  }
}

export default PackManager;
