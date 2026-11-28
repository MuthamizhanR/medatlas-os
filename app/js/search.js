/* MedAtlas OS — Global Instant Search (Offline Installed Packs + Optional FTS5 API) */

import { MedAtlasStorage, escapeHtml } from './storage.js';

export class GlobalSearch {
  constructor(options = {}) {
    this._storage = options.storage || MedAtlasStorage;
    this._apiEndpoint = options.apiEndpoint || '/api/search';
    this._debounceMs = Number(options.debounceMs ?? 180);
    this._timer = null;
    this._bound = false;
  }

  async search(query, options = {}) {
    const cleanQ = String(query || '').trim();
    if (!cleanQ) return { query: '', offlineResults: [], ftsResults: [], results: [] };

    const limit = Math.max(1, Math.min(50, Number(options.limit) || 24));
    const offlineResults = await this._storage.searchInstalled(cleanQ, {
      subject: options.subject,
      limit
    });

    let ftsResults = [];
    if (options.useApi !== false && typeof globalThis.fetch === 'function') {
      try {
        const params = new URLSearchParams({ q: cleanQ, limit: String(Math.min(15, limit)) });
        if (options.subject) params.set('subject', options.subject);
        const url = `${this._apiEndpoint}?${params.toString()}`;
        const res = await globalThis.fetch(url);
        if (res && res.ok) {
          const payload = await res.json();
          if (payload && Array.isArray(payload.results)) {
            ftsResults = payload.results.map((r) => ({
              type: 'fts5_question',
              source: 'fts5',
              q_uid: r.q_uid,
              subject_code: r.subject_code,
              title: r.topic_hint || `${r.subject_code || 'ARCHIVE'} MCQ`,
              snippet: r.snippet || r.stem || '',
              institute: r.institute || '',
              stem: r.stem || ''
            }));
          }
        }
      } catch (_err) {
        // Offline or API unavailable — silent fallback to installed packs
      }
    }

    const seenQ = new Set(
      offlineResults.map((r) => r.q_uid).filter(Boolean)
    );
    const merged = [
      ...offlineResults.map((r) => ({ ...r, source: 'offline' })),
      ...ftsResults.filter((r) => !r.q_uid || !seenQ.has(r.q_uid))
    ].slice(0, limit);

    return {
      query: cleanQ,
      offlineResults,
      ftsResults,
      results: merged
    };
  }

  bind(inputEl, dropdownEl, opts = {}) {
    if (!inputEl || !dropdownEl) return null;

    const onSelect = typeof opts.onSelectResult === 'function' ? opts.onSelectResult : () => {};

    const hideDropdown = () => {
      dropdownEl.hidden = true;
    };

    const renderResults = (payload) => {
      if (!payload.query) {
        dropdownEl.innerHTML = '';
        hideDropdown();
        return;
      }

      const items = payload.results || [];
      if (!items.length) {
        dropdownEl.innerHTML = `
          <div class="search-head">
            <span>Search: "${escapeHtml(payload.query)}"</span>
            <span>0 matches</span>
          </div>
          <div class="search-empty">No matches in installed Subject Packs or FTS5 archive.</div>
        `;
        dropdownEl.hidden = false;
        return;
      }

      const itemsHtml = items
        .map((item, idx) => {
          const typeLabel =
            item.type === 'submodule'
              ? 'SUB-MODULE'
              : item.type === 'speed_card'
              ? 'SPEED CARD'
              : item.type === 'discrimination'
              ? 'DISCRIMINATION'
              : item.type === 'fts5_question'
              ? 'FTS5 ARCHIVE'
              : 'MCQ';
          const badgeClass = item.source === 'fts5' ? 'search-badge fts5' : 'search-badge';
          const loc = [item.subject_code, item.unit_id, item.sm_id].filter(Boolean).join(' · ');
          return `
            <button type="button" class="search-item" data-search-idx="${idx}">
              <div class="search-item-meta">
                <span class="${badgeClass}">${escapeHtml(typeLabel)}</span>
                <span>${escapeHtml(loc)}</span>
                ${item.institute ? `<span>&middot; ${escapeHtml(String(item.institute).toUpperCase())}</span>` : ''}
              </div>
              <div class="search-item-title">${escapeHtml(item.title || 'Result')}</div>
              <div class="search-item-snip">${escapeHtml(item.snippet || '')}</div>
            </button>
          `;
        })
        .join('');

      dropdownEl.innerHTML = `
        <div class="search-head">
          <span>Results for "${escapeHtml(payload.query)}"</span>
          <span>${items.length} hit${items.length === 1 ? '' : 's'}</span>
        </div>
        ${itemsHtml}
      `;
      dropdownEl.hidden = false;

      const btns = dropdownEl.querySelectorAll?.('.search-item[data-search-idx]') || [];
      for (const btn of btns) {
        btn.addEventListener('click', () => {
          const idx = Number(btn.dataset?.searchIdx ?? btn.getAttribute?.('data-search-idx'));
          const chosen = items[idx];
          hideDropdown();
          if (chosen) onSelect(chosen);
        });
      }
    };

    const runSearch = async () => {
      const q = inputEl.value || '';
      if (!q.trim()) {
        hideDropdown();
        return;
      }
      const payload = await this.search(q, { useApi: opts.useApi });
      renderResults(payload);
    };

    if (!this._bound) {
      this._bound = true;

      inputEl.addEventListener('input', () => {
        if (this._timer) clearTimeout(this._timer);
        if (this._debounceMs <= 0) {
          runSearch();
        } else {
          this._timer = setTimeout(runSearch, this._debounceMs);
        }
      });

      inputEl.addEventListener('keydown', (ev) => {
        if (ev.key === 'Escape') {
          hideDropdown();
          inputEl.blur?.();
        } else if (ev.key === 'Enter') {
          if (this._timer) clearTimeout(this._timer);
          runSearch();
        }
      });

      inputEl.addEventListener('focus', () => {
        if (inputEl.value && inputEl.value.trim() && dropdownEl.innerHTML) {
          dropdownEl.hidden = false;
        }
      });

      if (typeof globalThis.document?.addEventListener === 'function') {
        globalThis.document.addEventListener('keydown', (ev) => {
          const tag = ev.target?.tagName?.toLowerCase?.() || '';
          const isInput = tag === 'input' || tag === 'textarea' || tag === 'select';
          if ((ev.ctrlKey || ev.metaKey) && String(ev.key || '').toLowerCase() === 'k') {
            ev.preventDefault?.();
            inputEl.focus?.();
          } else if (ev.key === '/' && !isInput) {
            ev.preventDefault?.();
            inputEl.focus?.();
          }
        });

        globalThis.document.addEventListener('click', (ev) => {
          const wrap = inputEl.closest?.('.os-search-wrap');
          if (wrap && !wrap.contains?.(ev.target)) {
            hideDropdown();
          }
        });
      }
    }

    return { runSearch, hideDropdown };
  }
}

export default GlobalSearch;
