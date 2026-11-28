/* MedAtlas OS — Main PWA Controller */

import { MedAtlasStorage, escapeHtml } from './storage.js';
import { PackManager } from './pack_manager.js';
import { FSRS_V5 } from './fsrs.js';
import { renderMapView } from './map_view.js';
import { renderStudyView } from './study_view.js';
import { renderAnalyticsView } from './analytics_view.js';
import { GlobalSearch } from './search.js';

export class MedAtlasController {
  constructor(options = {}) {
    this.storage = options.storage || MedAtlasStorage;
    this.packManager = options.packManager || new PackManager({ storage: this.storage });
    this.searchEngine = options.searchEngine || new GlobalSearch({ storage: this.storage });
    this.doc = options.document || globalThis.document;
    this.win = options.window || globalThis;

    this.state = {
      catalog: { subjects: [] },
      installedList: [],
      selectedSlug: '',
      selectedUnitId: 'ALL',
      activePack: null,
      view: 'map', // 'map' | 'visual' | 'rapid' | 'analytics'
      lastStudyMode: 'visual'
    };

    this._bound = false;
    this._autoRefreshingSlugs = new Set();
  }

  _el(id) {
    return this.doc?.getElementById?.(id) || null;
  }

  _isOnlineAndLiveCatalog() {
    return !this.state.catalog?.offline && this.win?.navigator?.onLine !== false;
  }

  _isInstalledPackStale(installedMeta, catEntry) {
    if (!installedMeta || !catEntry) return false;
    if (!catEntry.pack_url && !catEntry.pack_gz_url) return false;
    const catSha = String(catEntry.sha256 || '').trim().toLowerCase();
    if (!catSha) return false;
    const instSha = String(installedMeta.sha256 || '').trim().toLowerCase();
    return !instSha || instSha !== catSha;
  }

  async _autoRefreshPackIfStale(slug, installedMeta, catEntry) {
    if (!slug || !this._isOnlineAndLiveCatalog()) return false;
    if (!this._isInstalledPackStale(installedMeta, catEntry)) return false;
    if (this._autoRefreshingSlugs.has(slug)) return false;

    this._autoRefreshingSlugs.add(slug);
    try {
      await this.packManager.installTier1(slug);
      return true;
    } catch (_err) {
      return false;
    } finally {
      this._autoRefreshingSlugs.delete(slug);
    }
  }

  _applySubjectTheme(entryOrPack) {
    const color =
      entryOrPack?.color ||
      entryOrPack?.subject_meta?.color ||
      '#1A5276';
    const dark =
      entryOrPack?.dark ||
      entryOrPack?.subject_meta?.dark ||
      '#0E2F44';
    const rootStyle = this.doc?.documentElement?.style;
    if (rootStyle && typeof rootStyle.setProperty === 'function') {
      rootStyle.setProperty('--subject-color', color);
      rootStyle.setProperty('--subject-dark', dark);
    }
  }

  async registerServiceWorker() {
    try {
      const sw = this.win?.navigator?.serviceWorker;
      if (sw && typeof sw.register === 'function') {
        await sw.register('./sw.js');
      }
    } catch (_err) {
      // SW registration may be skipped in non-HTTP or test contexts
    }
  }

  updateOnlineBadge() {
    const badge = this._el('offlineStatusBadge');
    if (!badge) return;
    const online = this.win?.navigator?.onLine !== false;
    badge.textContent = online ? 'OFFLINE-FIRST · OPFS + IDB' : 'OFFLINE MODE · LOCAL PACKS';
    badge.classList?.toggle('offline', !online);
  }

  async refreshCatalogAndPicker(preferredSlug = null) {
    try {
      this.state.catalog = await this.packManager.loadCatalog({ forceRefresh: true });
    } catch (_err) {
      this.state.catalog = { subjects: [], offline: true };
    }

    this.state.installedList = await this.storage.listInstalledPacks();
    const subjects = this.state.catalog.subjects || [];
    if (this._isOnlineAndLiveCatalog() && this.state.installedList.length && subjects.length) {
      const catBySlug = new Map(subjects.map((s) => [s.slug, s]));
      let anyRefreshed = false;
      for (const inst of this.state.installedList) {
        const catEntry = catBySlug.get(inst.slug);
        if (await this._autoRefreshPackIfStale(inst.slug, inst, catEntry)) {
          anyRefreshed = true;
        }
      }
      if (anyRefreshed) {
        this.state.installedList = await this.storage.listInstalledPacks();
      }
    }

    const installedSlugs = new Set(this.state.installedList.map((p) => p.slug));

    // Choose selected slug: preferred -> current -> first installed -> first pilot_ready -> first catalog
    let nextSlug = preferredSlug || this.state.selectedSlug;
    if (!nextSlug || (!installedSlugs.has(nextSlug) && !subjects.some((s) => s.slug === nextSlug))) {
      nextSlug =
        this.state.installedList[0]?.slug ||
        subjects.find((s) => s.pilot_ready)?.slug ||
        subjects[0]?.slug ||
        '';
    }
    this.state.selectedSlug = nextSlug;

    const picker = this._el('subjectPicker');
    if (picker) {
      if (!subjects.length && !this.state.installedList.length) {
        picker.innerHTML = `<option value="">No subjects in catalog</option>`;
      } else {
        const list = subjects.length ? subjects : this.state.installedList;
        picker.innerHTML = list
          .map((s) => {
            const slug = s.slug;
            const isInst = installedSlugs.has(slug);
            const qCount = Number(s.counts?.questions) || 0;
            const status = isInst ? 'Installed' : s.pilot_ready ? 'Tier 1 Ready' : 'Catalog';
            const sel = slug === nextSlug ? ' selected' : '';
            return `<option value="${escapeHtml(slug)}"${sel}>${escapeHtml(s.emoji || '📘')} ${escapeHtml(s.name || slug)} (${escapeHtml(status)}${qCount ? ` · ${qCount} Qs` : ''})</option>`;
          })
          .join('');
        picker.value = nextSlug;
      }
    }

    await this.loadSelectedPack();
  }

  async loadSelectedPack() {
    const slug = this.state.selectedSlug;
    const catEntry = (this.state.catalog.subjects || []).find((s) => s.slug === slug) || null;
    if (slug && catEntry) {
      const instMeta = this.state.installedList.find((p) => p.slug === slug) || null;
      if (await this._autoRefreshPackIfStale(slug, instMeta, catEntry)) {
        this.state.installedList = await this.storage.listInstalledPacks();
      }
    }
    this.state.activePack = slug ? await this.storage.getPack(slug) : null;
    this._applySubjectTheme(this.state.activePack || catEntry);
  }

  async recordMCQOutcome(qObj, _pickedLabel, isCorrect) {
    if (!qObj) return;
    const now = Date.now();
    const rating = isCorrect ? 3 : 1; // Good vs Again
    const uid = String(qObj.q_uid || qObj.qid || `q_${now}`);
    const subjCode = qObj._subject_code || this.state.activePack?.subject_code || 'GENERAL';
    const smId = qObj.sm_id || '';

    const fsrsState = (await this.storage.getFSRSState()) || {};
    const prevQCard = fsrsState[uid] || FSRS_V5.createCard(uid, now);
    const updatedQCard = {
      ...FSRS_V5.reviewCard(prevQCard, rating, now),
      subject_code: subjCode,
      unit_id: qObj.unit_id || '',
      sm_id: smId
    };
    fsrsState[uid] = updatedQCard;

    if (smId) {
      const smKey = `${subjCode}::${smId}`;
      const prevSmCard = fsrsState[smKey] || FSRS_V5.createCard(smKey, now);
      fsrsState[smKey] = {
        ...FSRS_V5.reviewCard(prevSmCard, rating, now),
        subject_code: subjCode,
        unit_id: qObj.unit_id || '',
        sm_id: smId
      };
    }

    await this.storage.saveFSRSState(fsrsState);

    const trapStats = await this.storage.getTrapStats();
    trapStats.baseline = trapStats.baseline || { attempts: 0, correct: 0 };
    trapStats.baseline.attempts += 1;
    if (isCorrect) trapStats.baseline.correct += 1;

    if (qObj.flags?.negative_stem) {
      trapStats.negative_stem = trapStats.negative_stem || { attempts: 0, correct: 0 };
      trapStats.negative_stem.attempts += 1;
      if (isCorrect) trapStats.negative_stem.correct += 1;
    }
    if (qObj.flags?.superlative) {
      trapStats.superlative = trapStats.superlative || { attempts: 0, correct: 0 };
      trapStats.superlative.attempts += 1;
      if (isCorrect) trapStats.superlative.correct += 1;
    }

    await this.storage.saveTrapStats(trapStats);
  }

  async rateQuestionFSRS(qObj, rating) {
    if (!qObj) return;
    const now = Date.now();
    const uid = String(qObj.q_uid || qObj.qid || `q_${now}`);
    const subjCode = qObj._subject_code || this.state.activePack?.subject_code || 'GENERAL';
    const smId = qObj.sm_id || '';
    const fsrsState = (await this.storage.getFSRSState()) || {};

    const prevQ = fsrsState[uid] || FSRS_V5.createCard(uid, now);
    fsrsState[uid] = {
      ...FSRS_V5.reviewCard(prevQ, rating, now),
      subject_code: subjCode,
      unit_id: qObj.unit_id || '',
      sm_id: smId
    };

    if (smId) {
      const smKey = `${subjCode}::${smId}`;
      const prevSm = fsrsState[smKey] || FSRS_V5.createCard(smKey, now);
      fsrsState[smKey] = {
        ...FSRS_V5.reviewCard(prevSm, rating, now),
        subject_code: subjCode,
        unit_id: qObj.unit_id || '',
        sm_id: smId
      };
    }

    await this.storage.saveFSRSState(fsrsState);
  }

  async switchView(mode, opts = {}) {
    const valid = ['map', 'visual', 'rapid', 'analytics'].includes(mode) ? mode : 'map';
    this.state.view = valid;
    if (valid === 'visual' || valid === 'rapid') {
      this.state.lastStudyMode = valid;
    }

    const tabs = this.doc?.querySelectorAll?.('.os-tabs button[data-view]') || [];
    for (const btn of tabs) {
      const v = btn.dataset?.view || btn.getAttribute?.('data-view');
      btn.classList?.toggle('active', v === valid);
    }

    const rapidBtn = this._el('rapidToggleBtn');
    if (rapidBtn) {
      const isRapid = valid === 'rapid';
      rapidBtn.classList?.toggle('active', isRapid);
      rapidBtn.setAttribute?.('aria-pressed', isRapid ? 'true' : 'false');
    }

    const viewMap = this._el('view-map');
    const viewStudy = this._el('view-study');
    const viewAnalytics = this._el('view-analytics');

    if (viewMap) viewMap.hidden = valid !== 'map';
    if (viewStudy) viewStudy.hidden = valid !== 'visual' && valid !== 'rapid';
    if (viewAnalytics) viewAnalytics.hidden = valid !== 'analytics';

    if (valid === 'map' && viewMap) {
      const catEntry = (this.state.catalog.subjects || []).find((s) => s.slug === this.state.selectedSlug) || null;
      const instMeta = this.state.installedList.find((p) => p.slug === this.state.selectedSlug) || null;
      renderMapView(viewMap, this.state.activePack, {
        selectedCatalogEntry: catEntry,
        installedMeta: instMeta,
        onSelectUnit: (unitId) => {
          this.state.selectedUnitId = unitId || 'ALL';
          this.switchView(this.state.lastStudyMode || 'visual');
        },
        onAnswerMCQ: (q, pick, ok) => this.recordMCQOutcome(q, pick, ok)
      });
    } else if ((valid === 'visual' || valid === 'rapid') && viewStudy) {
      await renderStudyView(viewStudy, this.state.activePack, {
        storage: this.storage,
        rapidMode: valid === 'rapid',
        unitId: this.state.selectedUnitId,
        scrollTarget: opts.scrollTarget,
        onChangeUnit: (uid) => {
          this.state.selectedUnitId = uid || 'ALL';
          this.switchView(this.state.view);
        },
        onAnswerMCQ: (q, pick, ok) => this.recordMCQOutcome(q, pick, ok)
      });
    } else if (valid === 'analytics' && viewAnalytics) {
      await renderAnalyticsView(viewAnalytics, {
        storage: this.storage,
        activePack: this.state.activePack,
        onOpenSubmodule: async (slug, smId) => {
          if (slug && slug !== this.state.selectedSlug) {
            this.state.selectedSlug = slug;
            const picker = this._el('subjectPicker');
            if (picker) picker.value = slug;
            await this.loadSelectedPack();
          }
          this.state.selectedUnitId = 'ALL';
          const anchor = smId ? `#${smId.toLowerCase().replace(/[^a-z0-9]+/g, '')}` : null;
          await this.switchView('visual', { scrollTarget: anchor ? `[data-sm-id="${smId}"]` : null });
        },
        onAnswerMCQ: (q, pick, ok) => this.recordMCQOutcome(q, pick, ok),
        onRateFSRS: (q, rating) => this.rateQuestionFSRS(q, rating)
      });
    }
  }

  async openPackModal() {
    const modal = this._el('packModal');
    if (!modal) return;
    if (typeof modal.showModal === 'function') {
      modal.showModal();
    } else {
      modal.setAttribute?.('open', 'true');
    }
    await this.packManager.renderPackModal(modal, {
      onPackChanged: async ({ action, slug }) => {
        const preferred = action === 'install-tier1' ? slug : this.state.selectedSlug;
        await this.refreshCatalogAndPicker(preferred);
        await this.switchView(this.state.view);
      }
    });
  }

  bindUIEvents() {
    if (this._bound) return;
    this._bound = true;

    const picker = this._el('subjectPicker');
    picker?.addEventListener('change', async (ev) => {
      this.state.selectedSlug = ev.target.value;
      this.state.selectedUnitId = 'ALL';
      await this.loadSelectedPack();
      await this.switchView(this.state.view);
    });

    const tabs = this.doc?.querySelectorAll?.('.os-tabs button[data-view]') || [];
    for (const btn of tabs) {
      btn.addEventListener('click', () => {
        const mode = btn.dataset?.view || btn.getAttribute?.('data-view');
        this.switchView(mode);
      });
    }

    const rapidBtn = this._el('rapidToggleBtn');
    rapidBtn?.addEventListener('click', () => {
      const next = this.state.view === 'rapid' ? 'visual' : 'rapid';
      this.switchView(next);
    });

    const packBtn = this._el('btnPackManager');
    packBtn?.addEventListener('click', () => this.openPackModal());

    // Delegate quick-install & open-pack-manager buttons inside views
    this.doc?.addEventListener?.('click', async (ev) => {
      const targetBtn = ev.target?.closest?.('[data-action]') || (ev.target?.dataset?.action ? ev.target : null);
      if (!targetBtn) return;
      const action = targetBtn.dataset?.action || targetBtn.getAttribute?.('data-action');
      if (action === 'open-pack-manager') {
        await this.openPackModal();
      } else if (action === 'quick-install-tier1') {
        const slug = targetBtn.dataset?.slug || targetBtn.getAttribute?.('data-slug');
        const statusEl = this._el('quickInstallStatus');
        if (!slug) return;
        try {
          await this.packManager.installTier1(slug, (info) => {
            if (statusEl) statusEl.textContent = info.message || `${info.percent || 0}%`;
          });
          await this.refreshCatalogAndPicker(slug);
          await this.switchView(this.state.view);
        } catch (err) {
          if (statusEl) statusEl.textContent = `Install failed: ${err?.message || err}`;
        }
      } else if (action === 'jump-cross-mcq') {
        const subjCode = targetBtn.dataset?.subjectCode || targetBtn.getAttribute?.('data-subject-code');
        const qUid = targetBtn.dataset?.qUid || targetBtn.getAttribute?.('data-q-uid');
        const catEntry = (this.state.catalog.subjects || []).find((s) => s.subject_code === subjCode);
        if (catEntry) {
          const isInst = this.state.installedList.some((p) => p.slug === catEntry.slug);
          if (!isInst) {
            try {
              await this.packManager.installTier1(catEntry.slug);
            } catch (_e) {
              // ignore offline fetch error if pack unavailable
            }
          }
          await this.refreshCatalogAndPicker(catEntry.slug);
          this.state.selectedUnitId = 'ALL';
          await this.switchView('visual', { scrollTarget: qUid ? `.q[data-q-uid="${qUid}"]` : '#selftest' });
        }
      }
    });

    // Global Search binding
    const searchInput = this.doc?.querySelector?.('.os-search');
    const searchDropdown = this._el('searchResults');
    if (searchInput && searchDropdown) {
      this.searchEngine.bind(searchInput, searchDropdown, {
        onSelectResult: async (item) => {
          if (item.source === 'fts5' && !this.state.installedList.some((p) => p.subject_code === item.subject_code)) {
            const catMatch = (this.state.catalog.subjects || []).find((s) => s.subject_code === item.subject_code);
            if (catMatch) {
              this.state.selectedSlug = catMatch.slug;
              await this.refreshCatalogAndPicker(catMatch.slug);
              await this.switchView('map');
            } else {
              await this.openPackModal();
            }
            return;
          }

          if (item.slug && item.slug !== this.state.selectedSlug) {
            this.state.selectedSlug = item.slug;
            const p = this._el('subjectPicker');
            if (p) p.value = item.slug;
            await this.loadSelectedPack();
          }

          this.state.selectedUnitId = item.unit_id || 'ALL';
          let scrollTarget = null;
          if (item.q_uid) scrollTarget = `.q[data-q-uid="${item.q_uid}"]`;
          else if (item.sm_id) scrollTarget = `.sm-section[data-sm-id="${item.sm_id}"]`;

          await this.switchView('visual', { scrollTarget });
        }
      });
    }

    if (typeof this.win?.addEventListener === 'function') {
      this.win.addEventListener('online', () => this.updateOnlineBadge());
      this.win.addEventListener('offline', () => this.updateOnlineBadge());
    }
  }

  async init() {
    await this.storage.init();
    this.updateOnlineBadge();
    this.bindUIEvents();
    await this.registerServiceWorker();
    await this.refreshCatalogAndPicker();
    await this.switchView('map');
    return this;
  }
}

export const MedAtlasApp = new MedAtlasController();

if (
  typeof globalThis.document !== 'undefined' &&
  !globalThis.__MEDATLAS_NO_AUTO_INIT__
) {
  if (globalThis.document.readyState === 'loading') {
    globalThis.document.addEventListener('DOMContentLoaded', () => {
      MedAtlasApp.init();
    });
  } else if (globalThis.document.getElementById?.('subjectPicker')) {
    MedAtlasApp.init();
  }
}

export default MedAtlasApp;
