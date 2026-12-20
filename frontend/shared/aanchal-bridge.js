/**
 * Aanchal Shared Backend Integration Bridge for the 6 Original Stitch HTML Portals.
 * Preserves Demo Mode offline behavior while connecting every portal to FastAPI (/api/*).
 */
(function () {
  'use strict';

  const TOKEN_KEY = 'aanchal_portal_token_v1';
  const USER_KEY = 'aanchal_portal_user_v1';
  const QUEUE_KEY = 'aanchal_asha_offline_queue_v1';

  function resolveApiBase() {
    if (typeof window === 'undefined') return '';
    if (typeof window.AANCHAL_API_BASE === 'string') {
      return window.AANCHAL_API_BASE.replace(/\/+$/, '');
    }
    const stored = window.localStorage.getItem('aanchal_api_base');
    if (stored) return stored.replace(/\/+$/, '');
    const host = window.location.hostname;
    const proto = window.location.protocol;
    if (proto === 'file:' || host === 'localhost' || host === '127.0.0.1') {
      return 'http://127.0.0.1:8020';
    }
    return '';
  }

  const API_BASE = resolveApiBase();

  function getToken() {
    return window.localStorage.getItem(TOKEN_KEY) || '';
  }

  function setSession(token, user) {
    if (token) window.localStorage.setItem(TOKEN_KEY, token);
    else window.localStorage.removeItem(TOKEN_KEY);
    if (user) window.localStorage.setItem(USER_KEY, JSON.stringify(user));
    else window.localStorage.removeItem(USER_KEY);
  }

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function getActiveLang() {
    if (typeof window !== 'undefined' && window.AanchalI18n && typeof window.AanchalI18n.getLanguage === 'function') {
      return window.AanchalI18n.getLanguage();
    }
    return (typeof window !== 'undefined' && window.localStorage.getItem('aanchal_preferred_lang_v1')) || 'en';
  }

  function t(key, vars, fallback) {
    if (typeof window !== 'undefined' && window.AanchalI18n && typeof window.AanchalI18n.t === 'function') {
      return window.AanchalI18n.t(key, vars, fallback);
    }
    return fallback || key;
  }

  async function apiRequest(path, options) {
    const opts = options || {};
    const headers = Object.assign({}, opts.headers || {});
    const lang = getActiveLang();
    if (!headers['X-Aanchal-Lang']) headers['X-Aanchal-Lang'] = lang;
    if (!headers['Accept-Language']) headers['Accept-Language'] = lang;
    const token = getToken();
    if (token && !headers.Authorization) {
      headers.Authorization = 'Bearer ' + token;
    }
    if (opts.body !== undefined && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }
    const res = await fetch(API_BASE + path, {
      method: opts.method || 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
    const json = await res.json().catch(function () {
      return {};
    });
    if (!res.ok || json.success === false) {
      const msg = (json && json.error && (json.error.localizedMessage || json.error.message)) || 'HTTP ' + res.status;
      throw new Error(msg);
    }
    return json.data || json;
  }

  function detectPortal() {
    const p = window.location.pathname.toLowerCase();
    if (p.includes('/mother') || p === '/mother') return 'mother';
    if (p.includes('/asha_worker') || p === '/asha') return 'asha';
    if (p.includes('/phc_doctor') || p === '/doctor') return 'doctor';
    if (p.includes('/booking') || p === '/booking') return 'booking';
    if (p.includes('/hospital_operation_portal') || p === '/hospital') return 'hospital';
    return 'landing';
  }

  function updateSyncBadge(online, i18nKey, fallbackText) {
    const btn = document.getElementById('syncPillBtn') || document.getElementById('ashaSyncBtn');
    const icon = document.getElementById('syncIcon') || document.getElementById('ashaSyncIcon');
    const label = document.getElementById('syncLabel') || document.getElementById('ashaSyncText');
    if (!btn || !icon || !label) return;
    if (online) {
      btn.className = 'inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm border border-light-outline-variant shrink-0';
      icon.className = 'w-2 h-2 rounded-full bg-risk-low inline-block';
      label.setAttribute('data-i18n', i18nKey || 'common:onlineApiSynced');
      label.textContent = t(i18nKey || 'common:onlineApiSynced', null, fallbackText || 'Online • API Synced');
    } else {
      btn.className = 'inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-risk-medium-container text-on-risk-medium-container font-label text-label-sm border border-light-outline-variant shrink-0';
      icon.className = 'w-2 h-2 rounded-full bg-risk-medium inline-block';
      label.setAttribute('data-i18n', i18nKey || 'common:offlineDemo');
      label.textContent = t(i18nKey || 'common:offlineDemo', null, fallbackText || 'Offline • Demo Mode');
    }
  }

  async function syncHealthAndLanguages() {
    try {
      const h = await apiRequest('/api/health');
      if (h.status === 'ok') {
        updateSyncBadge(true, 'common:onlineApiSynced', 'Online • API Synced');
      } else {
        updateSyncBadge(true, 'common:onlineDegraded', 'Online • Degraded');
      }
    } catch {
      updateSyncBadge(false, 'common:offlineDemo', 'Offline • Demo Mode');
    }

    if (window.AanchalI18n && typeof window.AanchalI18n.populateSelectors === 'function') {
      window.AanchalI18n.populateSelectors(document);
    } else {
      const langSelect =
        document.getElementById('langSelect') ||
        document.getElementById('motherLang') ||
        document.getElementById('ashaLang') ||
        document.getElementById('docLang') ||
        document.getElementById('bookingLang') ||
        document.getElementById('hospitalLang');
      if (langSelect) {
        try {
          const res = await apiRequest('/api/ai/languages');
          if (Array.isArray(res.languages) && res.languages.length > 0) {
            const prev = langSelect.value || getActiveLang();
            langSelect.innerHTML = res.languages
              .map(function (l) {
                const label = l.nativeName && l.nativeName !== l.name ? l.nativeName + ' (' + l.name + ')' : l.name;
                return '<option value="' + escapeHtml(l.code) + '">' + escapeHtml(label) + '</option>';
              })
              .join('');
            langSelect.value = prev;
          }
        } catch {
          // Keep existing static <option> list untouched when offline
        }
      }
    }
  }

  function wireAuthModal(onAuthenticated) {
    const docForm = document.getElementById('auth-panel-doctor');
    const careCodeBtn = document.querySelector('#auth-panel-mother button[data-i18n="forms:linkCard"], #auth-panel-mother button[onclick*="Care Card"]');
    const statusEl = document.getElementById('authStatusMsg');
    const showAuthStatus = function (msg, isError) {
      if (!statusEl) return;
      statusEl.textContent = msg;
      statusEl.classList.remove('hidden');
      statusEl.className = isError
        ? 'mb-gutter-sm px-gutter-sm py-gutter-xs rounded-md bg-risk-high-container text-on-risk-high-container font-label text-label-sm text-center'
        : 'mb-gutter-sm px-gutter-sm py-gutter-xs rounded-md bg-risk-low-container text-on-risk-low-container font-label text-label-sm text-center';
    };

    if (docForm) {
      docForm.onsubmit = async function (e) {
        e.preventDefault();
        const id = (document.getElementById('authDocId') || {}).value || '';
        const pw = (document.getElementById('authDocPass') || {}).value || '';
        if (!id.trim() || !pw) {
          showAuthStatus(t('errors:enterIdentifierPassword', null, 'Enter mobile/email and password.'), true);
          return;
        }
        try {
          const res = await apiRequest('/api/auth/login', {
            method: 'POST',
            body: { identifier: id.trim(), password: pw },
          });
          setSession(res.accessToken, res.user);
          showAuthStatus(
            t('notifications:signedInAs', { name: res.user.fullName, role: res.user.role }, 'Signed in as ' + res.user.fullName + ' (' + res.user.role + ').'),
            false
          );
          if (typeof onAuthenticated === 'function') await onAuthenticated(res.user);
          setTimeout(function () {
            const dlg = document.getElementById('authModal');
            if (dlg && dlg.open) dlg.close();
          }, 600);
        } catch (err) {
          showAuthStatus(err.message || t('errors:signInFailed', null, 'Sign-in failed.'), true);
        }
      };
    }

    if (careCodeBtn) {
      careCodeBtn.onclick = async function () {
        const code = ((document.getElementById('authCareCode') || {}).value || '').trim();
        if (!code) return;
        if (!getToken()) {
          showAuthStatus(t('errors:signInLinkCareCard', null, 'Sign in via credentials first to link your Maternal Care Card.'), true);
          return;
        }
        try {
          await apiRequest('/api/mothers/claim-care-card', {
            method: 'POST',
            body: { careCardId: code },
          });
          showAuthStatus(t('notifications:careCardLinkedApi', { code: code }, 'Care Card ' + code + ' linked to your account.'), false);
          if (typeof onAuthenticated === 'function') await onAuthenticated();
        } catch (err) {
          showAuthStatus(err.message || t('errors:unableLinkCareCard', null, 'Unable to link Care Card.'), true);
        }
      };
    }
  }

  async function initLandingPortal() {
    let nearestFacility = null;
    const renderNearestGps = function () {
      const gpsEl = document.getElementById('landingGps');
      if (!gpsEl || !nearestFacility) return;
      const d = typeof nearestFacility.distanceKm === 'number'
        ? t('common:kmAway', { km: nearestFacility.distanceKm }, nearestFacility.distanceKm + ' km')
        : t('landing:nearby', null, 'nearby');
      gpsEl.setAttribute('data-i18n', 'landing:gpsNearestFacility');
      gpsEl.setAttribute('data-i18n-vars', JSON.stringify({ name: nearestFacility.name, dist: d }));
      gpsEl.textContent = t('landing:gpsNearestFacility', { name: nearestFacility.name, dist: d }, 'GPS 26.8467° N, 80.9462° E · Nearest: ' + nearestFacility.name + ' (' + d + ')');
    };

    try {
      const facRes = await apiRequest('/api/facilities?lat=26.8467&lng=80.9462');
      const facs = facRes.facilities || [];
      if (facs.length > 0 && document.getElementById('landingGps')) {
        nearestFacility = facs[0];
        renderNearestGps();
      }
    } catch {
      // Preserve static baseline text offline
    }

    const loadCohort = async function () {
      if (!getToken()) return;
      const tbody = document.getElementById('cohortTableBody');
      if (!tbody) return;
      try {
        const res = await apiRequest('/api/mothers');
        const mothers = res.mothers || [];
        if (mothers.length === 0) return;
        tbody.innerHTML = mothers
          .map(function (m) {
            const preg = m.activePregnancy || {};
            const rawRisk = String(preg.currentRiskLevel || 'ROUTINE').toUpperCase();
            const riskKey = rawRisk === 'URGENT' ? 'high' : rawRisk === 'MONITOR' ? 'medium' : 'low';
            const riskI18nKey = riskKey === 'high' ? 'common:highRisk' : riskKey === 'medium' ? 'common:mediumRisk' : 'common:lowRisk';
            const badgeCls =
              riskKey === 'high'
                ? 'bg-risk-high-container text-on-risk-high-container'
                : riskKey === 'medium'
                  ? 'bg-risk-medium-container text-on-risk-medium-container'
                  : 'bg-risk-low-container text-on-risk-low-container';
            const wks = preg.gestationalWeeks || '--';
            return (
              '<tr data-risk="' + riskKey + '">' +
              '<td class="py-gutter-sm px-gutter-sm font-title text-title-md text-light-on-surface">' + escapeHtml(m.fullName) + '</td>' +
              '<td class="py-gutter-sm px-gutter-sm font-mono text-mono-sm text-light-on-surface-variant">' + escapeHtml(m.village) + '</td>' +
              '<td class="py-gutter-sm px-gutter-sm font-mono text-mono-sm"><span data-i18n="common:weekShort" data-i18n-vars=\'' + escapeHtml(JSON.stringify({ weeks: wks })) + '\'>' + escapeHtml(t('common:weekShort', { weeks: wks }, 'Week ' + wks)) + '</span></td>' +
              '<td class="py-gutter-sm px-gutter-sm"><span data-i18n="' + riskI18nKey + '" class="px-gutter-sm py-gutter-xs rounded-full font-label text-label-sm ' + badgeCls + '">' + escapeHtml(t(riskI18nKey, null, rawRisk)) + '</span></td>' +
              '</tr>'
            );
          })
          .join('');
      } catch {
        // Ignore if unauthorized/offline
      }
    };
    window.addEventListener('aanchal:languagechange', renderNearestGps);
    await loadCohort();
    wireAuthModal(loadCohort);
  }

  async function initMotherPortal() {
    let activeMother = null;
    let facilitiesCache = [];

    try {
      const facRes = await apiRequest('/api/facilities?lat=26.8467&lng=80.9462');
      facilitiesCache = facRes.facilities || [];
      const sel = document.getElementById('ancFacilitySelect');
      if (sel && facilitiesCache.length > 0) {
        sel.innerHTML = facilitiesCache
          .map(function (f) {
            const dist = typeof f.distanceKm === 'number' ? ' (' + f.distanceKm + ' km)' : '';
            return '<option value="' + escapeHtml(f.id) + '">' + escapeHtml(f.name + dist) + '</option>';
          })
          .join('');
      }
    } catch {
      // Preserve static options
    }

    const loadMotherData = async function () {
      if (!getToken()) return;
      try {
        const res = await apiRequest('/api/mothers');
        const mothers = res.mothers || [];
        if (mothers.length === 0) return;
        activeMother = mothers[0];
        const greet = document.getElementById('motherGreeting');
        if (greet) {
          greet.setAttribute('data-i18n', 'mother:greeting');
          greet.setAttribute('data-i18n-vars', JSON.stringify({ name: activeMother.fullName }));
          greet.textContent = t('mother:greeting', { name: activeMother.fullName }, 'Namaste, ' + activeMother.fullName);
        }

        const [ciRes, histRes] = await Promise.allSettled([
          apiRequest('/api/mothers/' + encodeURIComponent(activeMother.id) + '/care-instructions'),
          apiRequest('/api/checkups/' + encodeURIComponent(activeMother.id) + '/history'),
        ]);
        if (ciRes.status === 'fulfilled' && Array.isArray(ciRes.value.careInstructions) && ciRes.value.careInstructions[0]) {
          const instrEl = document.getElementById('doctorInstruction');
          if (instrEl) {
            instrEl.removeAttribute('data-i18n');
            instrEl.textContent = ciRes.value.careInstructions[0].instructionText;
          }
        }
        if (histRes.status === 'fulfilled' && Array.isArray(histRes.value.checkups) && histRes.value.checkups.length > 0) {
          const latest = histRes.value.checkups[histRes.value.checkups.length - 1];
          const vitalsPanel = document.getElementById('panel-vitals');
          if (vitalsPanel) {
            const monos = vitalsPanel.querySelectorAll('.font-mono.text-mono-md');
            if (monos[0]) monos[0].textContent = latest.systolicBp + '/' + latest.diastolicBp + ' mmHg';
            if (monos[1]) monos[1].textContent = latest.hemoglobinGdl + ' g/dL';
          }
        }
      } catch {
        // Keep demo view cleanly
      }
    };

    const origAskCustom = window.askCustomProblem;
    window.askCustomProblem = async function (e) {
      if (e) e.preventDefault();
      const input = document.getElementById('problemInput');
      const query = (input && input.value ? input.value : '').trim();
      if (!query) return;
      if (getToken()) {
        try {
          const lang = getActiveLang();
          const reply = await apiRequest('/api/ai/assistant', {
            method: 'POST',
            body: { message: query, languageCode: lang, role: 'mother' },
          });
          const doList = document.getElementById('doList');
          const dontList = document.getElementById('dontList');
          if (doList) {
            doList.innerHTML = '<li>' + escapeHtml(reply.reply || reply.guidance || t('errors:consultPhcDoctor', null, 'Consult your PHC doctor.')) + '</li>';
          }
          if (dontList && reply.clinicalDisclaimer) {
            dontList.innerHTML = '<li>' + escapeHtml(reply.clinicalDisclaimer) + '</li>';
          }
          return;
        } catch {
          // Fall through to local offline guidance
        }
      }
      if (typeof origAskCustom === 'function') origAskCustom(e);
    };

    const origConfirmBooking = window.confirmAncBooking;
    window.confirmAncBooking = async function (e) {
      if (e) e.preventDefault();
      const sel = document.getElementById('ancFacilitySelect');
      const facId = sel ? sel.value : '';
      const facText = sel && sel.selectedOptions[0] ? sel.selectedOptions[0].text : facId;
      if (getToken() && activeMother && facilitiesCache.some(function (f) { return f.id === facId; })) {
        try {
          const bRes = await apiRequest('/api/bookings', {
            method: 'POST',
            body: {
              motherId: activeMother.id,
              facilityId: facId,
              scheduledAt: new Date(Date.now() + 86400000).toISOString(),
              timeSlotLabel: '10:00 AM',
              reason: 'ANC Follow-up Visit',
            },
          });
          const booking = bRes.booking || {};
          document.getElementById('nextVisitSummary').textContent = booking.timeSlotLabel || t('notifications:scheduled', null, 'Scheduled');
          document.getElementById('nextVisitFacility').textContent = booking.facilityName || facText;
          document.getElementById('nextVisitStatus').textContent = booking.status || t('common:confirmed', null, 'Confirmed');
          document.getElementById('ancBookingModal').close();
          return;
        } catch {
          // Fall back cleanly
        }
      }
      if (typeof origConfirmBooking === 'function') origConfirmBooking(e);
    };

    // Wire Emergency SOS API alongside Call 108
    const sosFooter = document.querySelector('#sosModal footer');
    if (sosFooter && !document.getElementById('sosLogBtn')) {
      const btn = document.createElement('button');
      btn.id = 'sosLogBtn';
      btn.type = 'button';
      btn.setAttribute('data-i18n', 'mother:logLiveGpsSos');
      btn.className = 'min-h-[44px] w-full rounded-full border border-risk-high text-risk-high font-label text-label-lg';
      btn.textContent = t('mother:logLiveGpsSos', null, 'Log Live GPS Emergency Alert');
      btn.onclick = async function () {
        if (!getToken()) {
          btn.setAttribute('data-i18n', 'errors:signInFirstSos');
          btn.textContent = t('errors:signInFirstSos', null, 'Sign in first (or tap Call 108 Ambulance above)');
          return;
        }
        try {
          await apiRequest('/api/sos', {
            method: 'POST',
            body: {
              motherId: activeMother ? activeMother.id : null,
              latitude: 26.8467,
              longitude: 80.9462,
              symptoms: ['Emergency SOS from Mother Portal'],
            },
          });
          btn.setAttribute('data-i18n', 'notifications:sosAlertSent');
          btn.textContent = t('notifications:sosAlertSent', null, 'SOS Alert Sent to Nearest PHC');
        } catch (err) {
          btn.removeAttribute('data-i18n');
          btn.textContent = err.message || t('errors:unableLogSos', null, 'Unable to log SOS; Call 108 immediately');
        }
      };
      sosFooter.insertBefore(btn, sosFooter.lastElementChild);
    }

    window.addEventListener('aanchal:languagechange', function (ev) {
      if (getToken() && activeMother && activeMother.id && ev && ev.detail && ev.detail.lang) {
        apiRequest('/api/mothers/' + encodeURIComponent(activeMother.id), {
          method: 'PATCH',
          body: { preferredLanguage: ev.detail.lang },
        }).catch(function () {});
      }
    });

    await loadMotherData();
    wireAuthModal(loadMotherData);
  }

  async function initAshaPortal() {
    let mothersCache = [];

    const loadAshaData = async function () {
      if (!getToken()) return;
      try {
        const res = await apiRequest('/api/mothers');
        mothersCache = res.mothers || [];
        if (mothersCache.length === 0) return;

        const mSelect = document.getElementById('motherSelect');
        if (mSelect) {
          mSelect.innerHTML = mothersCache
            .map(function (m) {
              const wks = m.activePregnancy ? m.activePregnancy.gestationalWeeks : '--';
              return '<option value="' + escapeHtml(m.id) + '">' + escapeHtml(m.fullName + ' (Week ' + wks + ')') + '</option>';
            })
            .join('');
        }
      } catch {
        // Ignore if not signed in as staff
      }
    };

    const origSubmitCheckup = window.submitCheckup;
    window.submitCheckup = async function (e) {
      if (e) e.preventDefault();
      const motherId = (document.getElementById('motherSelect') || {}).value || '';
      const sys = Number((document.getElementById('sysBp') || {}).value || 0);
      const dia = Number((document.getElementById('diaBp') || {}).value || 0);
      const hb = Number((document.getElementById('hbVal') || {}).value || 12);
      const wt = Number((document.getElementById('wtVal') || {}).value || 60);
      const isUuidMatched = mothersCache.some(function (m) { return m.id === motherId; });

      if (getToken() && isUuidMatched) {
        const mother = mothersCache.find(function (m) { return m.id === motherId; });
        const weeks = Number((mother && mother.activePregnancy && mother.activePregnancy.gestationalWeeks) || 28);
        const payload = {
          motherId: motherId,
          gestationalWeeks: weeks,
          systolicBp: sys,
          diastolicBp: dia,
          hemoglobinGdl: hb,
          weightKg: wt,
          idempotencyKey: 'asha-' + motherId + '-' + Date.now(),
        };
        try {
          await apiRequest('/api/checkups', { method: 'POST', body: payload });
          if (typeof window.switchAshaTab === 'function') window.switchAshaTab('roster');
          return;
        } catch {
          const q = JSON.parse(window.localStorage.getItem(QUEUE_KEY) || '[]');
          q.push({ clientMutationId: payload.idempotencyKey, entityType: 'checkup', payload: payload });
          window.localStorage.setItem(QUEUE_KEY, JSON.stringify(q));
          const qEl = document.getElementById('queueCount');
          if (qEl) qEl.textContent = String(q.length);
          if (typeof window.switchAshaTab === 'function') window.switchAshaTab('roster');
          return;
        }
      }
      if (typeof origSubmitCheckup === 'function') origSubmitCheckup(e);
    };

    const origGenCard = window.generateCareCard;
    window.generateCareCard = async function (e) {
      if (e) e.preventDefault();
      if (getToken()) {
        try {
          const created = await apiRequest('/api/mothers', {
            method: 'POST',
            body: {
              fullName: ((document.getElementById('regName') || {}).value || '').trim(),
              ageYears: Number((document.getElementById('regAge') || {}).value || 25),
              village: ((document.getElementById('regVillage') || {}).value || '').trim(),
              mobileNumber: ((document.getElementById('regPhone') || {}).value || '').trim(),
              abhaId: ((document.getElementById('regAbha') || {}).value || '').trim() || null,
            },
          });
          const mom = created.mother || {};
          document.getElementById('cardMotherName').textContent = mom.fullName + ' (' + mom.ageYears + 'y)';
          document.getElementById('cardMotherMeta').textContent = mom.village;
          document.getElementById('cardUniqueCode').textContent = mom.careCardId || mom.id;
          document.getElementById('generatedCareCard').classList.remove('hidden');
          await loadAshaData();
          return;
        } catch {
          // Fall back cleanly
        }
      }
      if (typeof origGenCard === 'function') origGenCard(e);
    };

    await loadAshaData();
    wireAuthModal(loadAshaData);
  }

  async function initDoctorPortal() {
    let referralsCache = [];
    let selectedReferral = null;

    const loadDoctorData = async function () {
      try {
        const bedsRes = await apiRequest('/api/beds');
        const beds = bedsRes.beds || [];
        if (beds.length > 0) {
          const free = beds.reduce(function (s, b) { return s + Number(b.availableBeds || 0); }, 0);
          const total = beds.reduce(function (s, b) { return s + Number(b.totalBeds || 0); }, 0);
          const statCards = document.querySelectorAll('main section.grid div span.font-headline.text-headline-lg');
          if (statCards[2]) statCards[2].textContent = free + ' / ' + total;
        }
      } catch {
        // Ignore
      }

      if (!getToken()) return;
      try {
        const rRes = await apiRequest('/api/referrals');
        referralsCache = rRes.referrals || [];
        const pending = referralsCache.filter(function (r) { return r.status === 'PENDING'; }).length;
        const acked = referralsCache.filter(function (r) { return r.status !== 'PENDING'; }).length;
        const pEl = document.getElementById('pendingCount');
        const aEl = document.getElementById('ackCount');
        if (pEl) pEl.textContent = String(pending);
        if (aEl) aEl.textContent = String(acked);
        if (referralsCache[0]) selectedReferral = referralsCache[0];
      } catch {
        // Keep static preview
      }
    };

    const origSendCare = window.sendCarePlan;
    window.sendCarePlan = async function (e) {
      if (e) e.preventDefault();
      if (getToken() && selectedReferral) {
        const text = ((document.getElementById('careInstructions') || {}).value || '').trim();
        if (text) {
          try {
            await apiRequest('/api/referrals/' + encodeURIComponent(selectedReferral.id) + '/instructions', {
              method: 'POST',
              body: { instructionText: text, followUpWithinHours: 24 },
            });
            await apiRequest('/api/referrals/' + encodeURIComponent(selectedReferral.id), {
              method: 'PATCH',
              body: { status: 'ACKNOWLEDGED' },
            });
            const fb = document.getElementById('ackFeedback');
            if (fb) fb.classList.remove('hidden');
            await loadDoctorData();
            return;
          } catch {
            // Fall through
          }
        }
      }
      if (typeof origSendCare === 'function') origSendCare(e);
    };

    await loadDoctorData();
    wireAuthModal(loadDoctorData);
  }

  async function initBookingPortal() {
    let liveFacilities = [];
    let selectedFacility = null;
    let activeMotherId = null;
    let activeFilter = 'all';
    let userCoords = null;

    let leafletMap = null;
    let tileLayer = null;
    let markersLayer = null;
    let userMarker = null;
    const markerById = {};
    let tileErrorReported = false;

    const getFacilityStyle = function (facilityType) {
      const map = {
        GOV_HOSPITAL: { code: 'G', labelKey: 'booking:typeGovHospital', fallback: 'Government Hospital', color: '#00514D' },
        PHC: { code: 'P', labelKey: 'booking:typePhc', fallback: 'Primary Health Centre (PHC)', color: '#047857' },
        CHC: { code: 'C', labelKey: 'booking:typeChc', fallback: 'Community Health Centre (CHC)', color: '#0F766E' },
        PRIVATE_HOSPITAL: { code: 'H', labelKey: 'booking:typePrivate', fallback: 'Private Hospital / Clinic', color: '#1D4ED8' },
        EMERGENCY: { code: 'E', labelKey: 'booking:typeEmergency', fallback: 'Emergency Unit', color: '#B91C1C' },
      };
      const meta = map[facilityType] || { code: 'C', labelKey: '', fallback: facilityType || 'Clinic', color: '#0F766E' };
      return {
        code: meta.code,
        color: meta.color,
        label: meta.labelKey ? t(meta.labelKey, null, meta.fallback) : meta.fallback,
      };
    };

    const setFormMsg = function (msg, isError) {
      const box = document.getElementById('bookingFormMsg');
      if (!box) return;
      if (!msg) {
        box.classList.add('hidden');
        box.textContent = '';
        return;
      }
      box.textContent = msg;
      box.classList.remove('hidden');
      box.className = isError
        ? 'rounded-md px-gutter-sm py-gutter-xs font-label text-label-sm bg-risk-high-container text-on-risk-high-container'
        : 'rounded-md px-gutter-sm py-gutter-xs font-label text-label-sm bg-risk-low-container text-on-risk-low-container';
    };

    const renderConfirmedBookings = async function () {
      const list = document.getElementById('aptConfirmedList');
      if (!list || !getToken()) return;
      try {
        const res = await apiRequest('/api/bookings');
        const items = res.bookings || [];
        if (items.length === 0) {
          list.innerHTML = '<p data-i18n="booking:noBookingsYet" class="font-body text-body-md text-light-on-surface-variant">' + escapeHtml(t('booking:noBookingsYet', null, 'No appointments booked yet.')) + '</p>';
          return;
        }
        list.innerHTML = items
          .map(function (b) {
            return (
              '<div class="bg-light-primary-soft rounded-md p-gutter-sm flex items-center justify-between gap-gutter-sm">' +
              '<div>' +
              '<p class="font-label text-label-lg text-light-on-surface">' + escapeHtml(b.facilityName || t('booking:typePrivate', null, 'Healthcare Facility')) + '</p>' +
              '<p class="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">' +
              escapeHtml((b.scheduledAt || '').slice(0, 10) + ' · ' + b.timeSlotLabel + ' · ' + b.bookingToken) +
              '</p>' +
              '</div>' +
              '<span class="px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm">' +
              escapeHtml(b.status) +
              '</span></div>'
            );
          })
          .join('');
      } catch {
        // Ignore if endpoint unavailable
      }
    };

    if (getToken()) {
      try {
        const mRes = await apiRequest('/api/mothers');
        if (mRes.mothers && mRes.mothers[0]) {
          activeMotherId = mRes.mothers[0].id;
          const aptPatient = document.getElementById('aptPatient');
          if (aptPatient && !aptPatient.value) {
            aptPatient.value = mRes.mothers[0].fullName;
          }
        }
      } catch {
        // Ignore
      }
      await renderConfirmedBookings();
    }

    const buildFacilityIcon = function (facility, isSelected) {
      const meta = getFacilityStyle(facility.facilityType);
      const ring = isSelected ? 'box-shadow:0 0 0 5px rgba(0,81,77,0.35),0 2px 8px rgba(0,0,0,0.35);transform:scale(1.12);' : 'box-shadow:0 2px 6px rgba(0,0,0,0.28);';
      return window.L.divIcon({
        className: 'aanchal-facility-div-icon',
        html:
          '<div style="width:30px;height:30px;border-radius:9999px;background:' +
          meta.color +
          ';color:#fff;border:2.5px solid #fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;font-family:DM Sans,sans-serif;' +
          ring +
          '">' +
          escapeHtml(meta.code) +
          '</div>',
        iconSize: [30, 30],
        iconAnchor: [15, 15],
        popupAnchor: [0, -14],
      });
    };

    const buildPopupHtml = function (f) {
      const meta = getFacilityStyle(f.facilityType);
      const servicesList = Array.isArray(f.services) && f.services.length > 0 ? f.services.join(', ') : t('booking:generalMaternalCare', null, 'General Maternal Care');
      const distLine = typeof f.distanceKm === 'number'
        ? '<p style="margin:3px 0;font-size:12px;color:#00514D;font-weight:600;">' + escapeHtml(t('booking:popupDistance', null, 'Distance')) + ': ' + escapeHtml(t('common:kmAway', { km: f.distanceKm }, f.distanceKm + ' km')) + '</p>'
        : '';
      const bedsLine = typeof f.totalAvailableBeds === 'number'
        ? '<p style="margin:3px 0;font-size:12px;">' + escapeHtml(t('booking:popupAvailableBeds', null, 'Available Beds')) + ': ' + escapeHtml(f.totalAvailableBeds) + '</p>'
        : '';
      const emgPhone = f.emergencyPhone ? ' · ' + escapeHtml(t('booking:popupEmergency', null, 'Emergency')) + ': ' + escapeHtml(f.emergencyPhone) : '';
      return (
        '<div style="min-width:210px;max-width:260px;font-family:DM Sans,Noto Sans,sans-serif;color:#181C1C;">' +
        '<div style="font-size:11px;font-weight:700;color:#00514D;text-transform:uppercase;margin-bottom:2px;">' + escapeHtml(meta.label) + '</div>' +
        '<strong style="font-size:14px;display:block;margin-bottom:4px;">' + escapeHtml(f.name) + '</strong>' +
        '<p style="margin:3px 0;font-size:12px;color:#3F4947;">' + escapeHtml(f.address) + '</p>' +
        '<p style="margin:3px 0;font-size:12px;">' + escapeHtml(t('booking:popupPhone', null, 'Phone')) + ': ' + escapeHtml(f.contactPhone || 'N/A') + emgPhone + '</p>' +
        '<p style="margin:3px 0;font-size:12px;">' + escapeHtml(t('booking:popupServices', null, 'Services')) + ': ' + escapeHtml(servicesList) + '</p>' +
        distLine +
        bedsLine +
        '</div>'
      );
    };

    const ensureLeafletMap = function () {
      const mapEl = document.getElementById('bookingMap');
      if (!mapEl || typeof window.L === 'undefined') return null;
      if (leafletMap) return leafletMap;
      if (mapEl._leaflet_id && window.__aanchalBookingMap && window.__aanchalBookingMap.map) {
        leafletMap = window.__aanchalBookingMap.map;
        tileLayer = window.__aanchalBookingMap.tileLayer;
        markersLayer = window.__aanchalBookingMap.markersLayer;
        return leafletMap;
      }
      if (mapEl._leaflet_id) {
        try {
          delete mapEl._leaflet_id;
        } catch {
          mapEl._leaflet_id = null;
        }
        mapEl.innerHTML = '';
      }

      leafletMap = window.L.map(mapEl, {
        center: [26.8467, 80.9462],
        zoom: 12,
        zoomControl: true,
        scrollWheelZoom: true,
        dragging: true,
        touchZoom: true,
        doubleClickZoom: true,
      });

      const attachOsmTiles = function () {
        if (tileLayer && leafletMap.hasLayer(tileLayer)) {
          leafletMap.removeLayer(tileLayer);
        }
        tileErrorReported = false;
        tileLayer = window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors',
          maxZoom: 19,
          detectRetina: false,
        });
        tileLayer.on('tileerror', function () {
          if (tileErrorReported) return;
          tileErrorReported = true;
          const alertBox = document.getElementById('bookingTileAlert');
          if (alertBox) alertBox.classList.remove('hidden');
        });
        tileLayer.on('tileload', function () {
          if (!tileErrorReported) return;
          tileErrorReported = false;
          const alertBox = document.getElementById('bookingTileAlert');
          if (alertBox) alertBox.classList.add('hidden');
        });
        tileLayer.addTo(leafletMap);
      };

      attachOsmTiles();
      const retryBtn = document.getElementById('bookingTileRetryBtn');
      if (retryBtn) {
        retryBtn.onclick = function () {
          const alertBox = document.getElementById('bookingTileAlert');
          if (alertBox) alertBox.classList.add('hidden');
          attachOsmTiles();
        };
      }

      markersLayer = window.L.layerGroup().addTo(leafletMap);
      window.__aanchalBookingMap = {
        map: leafletMap,
        tileLayer: tileLayer,
        markersLayer: markersLayer,
      };
      setTimeout(function () {
        if (leafletMap) leafletMap.invalidateSize();
      }, 150);
      return leafletMap;
    };

    const getFilteredFacilities = function () {
      return liveFacilities.filter(function (f) {
        if (activeFilter === 'available') return Number(f.doctorsAvailableCount || 0) > 0;
        if (activeFilter === 'near') return typeof f.distanceKm === 'number' && f.distanceKm <= 5.0;
        return true;
      });
    };

    const updateBookingHeader = function (f) {
      selectedFacility = f;
      const titleEl = document.getElementById('bookFacilityTitle');
      const sub = document.getElementById('bookDoctorSub');
      const badge = document.getElementById('bookAvailBadge');
      if (!f) {
        if (titleEl) titleEl.textContent = t('booking:bookTitleDefault', null, 'Book Doctor Appointment');
        if (sub) sub.textContent = t('booking:bookSubDefault', null, 'Select a healthcare facility on the map or list');
        if (badge) {
          badge.textContent = t('booking:mapStatusUnavailable', null, 'Unavailable');
          badge.className = 'px-gutter-sm py-gutter-xs rounded-full bg-light-surface-container-low text-light-on-surface-variant font-label text-label-sm shrink-0';
        }
        return;
      }
      const dist = typeof f.distanceKm === 'number' ? ' · ' + t('common:kmAway', { km: f.distanceKm }, f.distanceKm + ' km') : '';
      if (titleEl) titleEl.textContent = t('booking:bookTitleFacility', { name: f.name }, 'Book at ' + f.name);
      if (sub) sub.textContent = f.address + dist;
      if (badge) {
        const docs = Number(f.doctorsAvailableCount || 0);
        badge.textContent = docs > 0
          ? t('booking:doctorsAvailableCount', { count: docs }, docs + ' Doctors Available')
          : (f.is24x7 ? t('booking:open24x7', null, 'Open 24x7') : t('booking:openNow', null, 'Open'));
        badge.className = 'px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm shrink-0';
      }
    };

    const selectBookingFacility = function (facilityId, options) {
      const opts = options || {};
      const found = liveFacilities.find(function (x) { return x.id === facilityId; });
      if (!found) return;
      updateBookingHeader(found);

      const listEl = document.getElementById('facilityList');
      if (listEl) {
        listEl.querySelectorAll('article[data-fac-id]').forEach(function (el) {
          const isMatch = el.getAttribute('data-fac-id') === found.id;
          el.className = isMatch
            ? 'cursor-pointer rounded-md border border-light-primary bg-light-primary-soft p-gutter-sm flex flex-col gap-gutter-xs'
            : 'cursor-pointer rounded-md border border-light-outline-variant bg-light-surface-container-lowest hover:bg-light-surface-container-low p-gutter-sm flex flex-col gap-gutter-xs';
        });
      }

      Object.keys(markerById).forEach(function (id) {
        const item = markerById[id];
        item.marker.setIcon(buildFacilityIcon(item.facility, id === found.id));
      });

      const activeMarkerObj = markerById[found.id];
      if (leafletMap && typeof found.latitude === 'number' && typeof found.longitude === 'number') {
        if (opts.centerMap !== false) {
          leafletMap.setView([found.latitude, found.longitude], Math.max(leafletMap.getZoom(), 13), { animate: true });
        }
        if (opts.openPopup && activeMarkerObj) {
          activeMarkerObj.marker.openPopup();
        }
      }
    };

    const renderFacilitiesAndMarkers = function (fitBoundsOnMap) {
      const map = ensureLeafletMap();
      const filtered = getFilteredFacilities();
      const allBtn = document.getElementById('filterAllBtn');
      if (allBtn) {
        allBtn.textContent = t('common:allCount', { count: liveFacilities.length }, 'All (' + liveFacilities.length + ')');
      }

      const noticeEl = document.getElementById('bookingFilterNotice');
      if (noticeEl) {
        if (activeFilter === 'near' && !userCoords) {
          noticeEl.textContent = t('booking:nearNoticeNeedLocation', null, 'Tap "Locate Me" above to measure facilities within 5 km of your actual location.');
          noticeEl.classList.remove('hidden');
        } else {
          noticeEl.classList.add('hidden');
          noticeEl.textContent = '';
        }
      }

      if (map && markersLayer) {
        markersLayer.clearLayers();
        Object.keys(markerById).forEach(function (k) { delete markerById[k]; });
        const latLngs = [];

        if (userCoords) {
          latLngs.push([userCoords.lat, userCoords.lng]);
        }

        filtered.forEach(function (f) {
          if (typeof f.latitude !== 'number' || typeof f.longitude !== 'number') return;
          const isSel = selectedFacility && selectedFacility.id === f.id;
          const m = window.L.marker([f.latitude, f.longitude], {
            icon: buildFacilityIcon(f, Boolean(isSel)),
            title: f.name,
          });
          m.bindPopup(buildPopupHtml(f));
          m.on('click', function () {
            selectBookingFacility(f.id, { centerMap: true, openPopup: true });
          });
          m.addTo(markersLayer);
          markerById[f.id] = { marker: m, facility: f };
          latLngs.push([f.latitude, f.longitude]);
        });

        if (fitBoundsOnMap && latLngs.length > 0) {
          if (latLngs.length === 1) {
            map.setView(latLngs[0], 13);
          } else {
            map.fitBounds(window.L.latLngBounds(latLngs), { padding: [36, 36], maxZoom: 14 });
          }
        }
      }

      const mapStatus = document.getElementById('bookingMapStatus');
      if (mapStatus) {
        mapStatus.textContent = t('booking:mapStatusCount', { shown: filtered.length, total: liveFacilities.length }, 'OpenStreetMap · ' + filtered.length + ' of ' + liveFacilities.length + ' Facilities Shown');
      }

      const listEl = document.getElementById('facilityList');
      if (!listEl) return;
      if (filtered.length === 0) {
        const emptyMsg = liveFacilities.length === 0
          ? t('booking:emptyDatabase', null, 'No healthcare facilities are currently registered in the database.')
          : t('booking:emptyFilter', null, 'No healthcare facilities match this filter.');
        listEl.innerHTML =
          '<div class="col-span-full rounded-md border border-light-outline-variant bg-light-surface-container-low p-gutter-md font-body text-body-md text-light-on-surface-variant">' +
          escapeHtml(emptyMsg) +
          '</div>';
        return;
      }

      listEl.innerHTML = filtered
        .map(function (f, idx) {
          const isSel = selectedFacility && selectedFacility.id === f.id;
          const style = getFacilityStyle(f.facilityType);
          const bedsInfo = typeof f.totalAvailableBeds === 'number'
            ? ' · ' + t('booking:bedsFree', { count: f.totalAvailableBeds }, f.totalAvailableBeds + ' Beds Free')
            : '';
          const distText = typeof f.distanceKm === 'number'
            ? t('common:kmAway', { km: f.distanceKm }, f.distanceKm + ' km')
            : (f.district || f.villageOrCity || '');
          const docsInfo = Number(f.doctorsAvailableCount || 0) > 0
            ? ' · ' + t('booking:doctorsCount', { count: f.doctorsAvailableCount }, f.doctorsAvailableCount + ' Doctors')
            : '';
          return (
            '<article data-fac-id="' + escapeHtml(f.id) + '" class="cursor-pointer rounded-md border ' +
            (isSel ? 'border-light-primary bg-light-primary-soft' : 'border-light-outline-variant bg-light-surface-container-lowest hover:bg-light-surface-container-low') +
            ' p-gutter-sm flex flex-col gap-gutter-xs">' +
            '<div class="flex items-center justify-between gap-gutter-xs">' +
            '<h2 data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">' + (idx + 1) + '. ' + escapeHtml(f.name) + '</h2>' +
            '<span class="px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm shrink-0">' + escapeHtml(style.label) + '</span>' +
            '</div>' +
            '<p data-design-text-token="body-md" class="font-body text-body-md text-light-on-surface">' + escapeHtml(f.address) + '</p>' +
            '<p data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">' + escapeHtml(distText + docsInfo + bedsInfo) + '</p>' +
            '</article>'
          );
        })
        .join('');

      listEl.querySelectorAll('article[data-fac-id]').forEach(function (card) {
        card.addEventListener('click', function () {
          selectBookingFacility(card.getAttribute('data-fac-id'), { centerMap: true, openPopup: true });
        });
      });
    };

    const loadFacilitiesFromApi = async function (coords, fitBounds) {
      const originText = document.getElementById('bookingOriginText');
      const originStats = document.getElementById('bookingOriginStats');
      const listEl = document.getElementById('facilityList');
      try {
        const query = coords
          ? '?lat=' + encodeURIComponent(coords.lat) + '&lng=' + encodeURIComponent(coords.lng)
          : '';
        const fRes = await apiRequest('/api/facilities' + query);
        liveFacilities = fRes.facilities || [];
        if (liveFacilities.length > 0 && (!selectedFacility || !liveFacilities.some(function (f) { return f.id === selectedFacility.id; }))) {
          selectedFacility = liveFacilities[0];
        }
        updateBookingHeader(selectedFacility);
        renderFacilitiesAndMarkers(fitBounds);

        if (originStats) {
          originStats.textContent = coords
            ? t('booking:originShowingCoords', { lat: coords.lat.toFixed(4), lng: coords.lng.toFixed(4), count: liveFacilities.length }, coords.lat.toFixed(4) + '°, ' + coords.lng.toFixed(4) + '° · ' + liveFacilities.length + ' Facilities')
            : t('booking:originRegisteredCount', { count: liveFacilities.length }, liveFacilities.length + ' Registered Facilities');
        }
        if (originText && !coords) {
          originText.textContent = t('booking:originShowingHint', null, 'Showing registered healthcare facilities (allow location for live distance sorting)');
        }
      } catch (err) {
        liveFacilities = [];
        updateBookingHeader(null);
        renderFacilitiesAndMarkers(false);
        const mapStatus = document.getElementById('bookingMapStatus');
        if (mapStatus) mapStatus.textContent = t('booking:mapStatusUnavailable', null, 'OpenStreetMap · Facilities Unavailable');
        if (listEl) {
          listEl.innerHTML =
            '<div class="col-span-full rounded-md border border-risk-high bg-risk-high-container text-on-risk-high-container p-gutter-md font-body text-body-md">' +
            escapeHtml(t('errors:unableLoadFacilities', { message: err.message || t('errors:serverUnreachable', null, 'Server unreachable') }, 'Unable to load healthcare facilities from backend: ' + (err.message || 'Server unreachable'))) +
            '</div>';
        }
        if (originStats) originStats.textContent = t('booking:originUnavailable', null, 'Facilities unavailable');
      }
    };

    const updateUserLocationMarker = function (coords) {
      const map = ensureLeafletMap();
      if (!map || typeof window.L === 'undefined') return;
      if (userMarker && map.hasLayer(userMarker)) {
        map.removeLayer(userMarker);
      }
      const userLocLabel = t('booking:yourCurrentLocation', null, 'Your Current Location');
      userMarker = window.L.marker([coords.lat, coords.lng], {
        icon: window.L.divIcon({
          className: 'aanchal-user-loc-icon',
          html: '<div style="width:18px;height:18px;border-radius:9999px;background:#A23E18;border:3px solid #fff;box-shadow:0 0 0 5px rgba(162,62,24,0.28);"></div>',
          iconSize: [18, 18],
          iconAnchor: [9, 9],
        }),
        title: userLocLabel,
      })
        .bindPopup('<strong>' + escapeHtml(userLocLabel) + '</strong>')
        .addTo(map);
    };

    const requestBrowserLocation = function (recenterAfter) {
      const statusEl = document.getElementById('bookingLocationStatus');
      const originText = document.getElementById('bookingOriginText');
      if (typeof navigator === 'undefined' || !navigator.geolocation) {
        if (statusEl) statusEl.textContent = t('errors:geolocationUnsupported', null, 'Geolocation Unsupported');
        return;
      }
      if (statusEl) statusEl.textContent = t('common:loading', null, 'Locating...');
      navigator.geolocation.getCurrentPosition(
        function (pos) {
          userCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
          updateUserLocationMarker(userCoords);
          if (statusEl) statusEl.textContent = t('booking:statusGpsActive', null, 'GPS Active');
          if (originText) {
            originText.textContent = t('booking:originLiveGps', null, 'Using your browser GPS location for distance sorting');
          }
          void loadFacilitiesFromApi(userCoords, recenterAfter);
          if (recenterAfter && leafletMap) {
            leafletMap.setView([userCoords.lat, userCoords.lng], 13, { animate: true });
          }
        },
        function (geoErr) {
          const denied = geoErr && geoErr.code === 1;
          if (statusEl) {
            statusEl.textContent = denied
              ? t('errors:geolocationDeniedStatus', null, 'Location Permission Denied')
              : t('errors:geolocationUnavailableStatus', null, 'Location Unavailable');
          }
          if (originText) {
            originText.textContent = denied
              ? t('errors:geolocationDeniedOrigin', null, 'Location access denied — showing registered facilities (tap Locate Me to retry)')
              : t('errors:geolocationUnavailableOrigin', null, 'Location unavailable — showing registered healthcare facilities');
          }
        },
        { enableHighAccuracy: false, timeout: 8000, maximumAge: 60000 }
      );
    };

    window.filterMap = function (mode) {
      activeFilter = mode || 'all';
      document.querySelectorAll('.map-filter').forEach(function (btn) {
        btn.className = (btn.dataset.filter === activeFilter)
          ? 'map-filter px-gutter-md py-gutter-xs rounded-full bg-light-primary text-light-on-primary font-label text-label-sm'
          : 'map-filter px-gutter-md py-gutter-xs rounded-full bg-light-surface-container-low text-light-on-surface-variant font-label text-label-sm';
      });
      renderFacilitiesAndMarkers(true);
    };

    const locateBtn = document.getElementById('bookingLocateBtn');
    if (locateBtn) {
      locateBtn.onclick = function () {
        requestBrowserLocation(true);
      };
    }

    window.addEventListener('aanchal:languagechange', function () {
      if (userCoords) updateUserLocationMarker(userCoords);
      updateBookingHeader(selectedFacility);
      renderFacilitiesAndMarkers(false);
    });

    ensureLeafletMap();
    await loadFacilitiesFromApi(null, true);
    requestBrowserLocation(false);

    window.confirmAppointment = async function (e) {
      if (e) e.preventDefault();
      setFormMsg('', false);
      if (!selectedFacility) {
        setFormMsg(t('errors:selectFacilityFirst', null, 'Select a healthcare facility from the map or list first.'), true);
        return;
      }
      if (!getToken()) {
        setFormMsg(t('errors:signInBookAppointment', null, 'Please sign in via Role Portal (Mother or ASHA account) to book an appointment.'), true);
        return;
      }
      if (!activeMotherId) {
        setFormMsg(t('errors:noMotherProfile', null, 'No mother profile found for the signed-in account. Register or claim a Care Card first.'), true);
        return;
      }
      try {
        const dateVal = (document.getElementById('aptDate') || {}).value || '2026-12-21';
        const slotVal = (document.getElementById('aptSlot') || {}).value || '10:30 AM';
        const reasonVal = (document.getElementById('aptReason') || {}).value || 'Routine ANC Checkup';
        const bRes = await apiRequest('/api/bookings', {
          method: 'POST',
          body: {
            motherId: activeMotherId,
            facilityId: selectedFacility.id,
            scheduledAt: new Date(dateVal + 'T10:30:00Z').toISOString(),
            timeSlotLabel: slotVal,
            reason: reasonVal,
          },
        });
        const b = bRes.booking || {};
        setFormMsg(
          t(
            'notifications:appointmentConfirmed',
            { facility: b.facilityName || selectedFacility.name, token: b.bookingToken || t('booking:bookedToken', null, 'Booked') },
            'Appointment confirmed at ' + (b.facilityName || selectedFacility.name) + ' (' + (b.bookingToken || 'Booked') + ').'
          ),
          false
        );
        await renderConfirmedBookings();
      } catch (err) {
        setFormMsg(err.message || t('errors:unableConfirmAppointment', null, 'Unable to confirm appointment.'), true);
      }
    };
  }

  async function initHospitalPortal() {
    let primaryBed = null;
    try {
      const [hRes, bRes] = await Promise.all([apiRequest('/api/hospitals'), apiRequest('/api/beds')]);
      const hospitals = hRes.hospitals || [];
      const beds = bRes.beds || [];
      if (beds[0]) {
        primaryBed = beds[0];
        const freeEl = document.getElementById('bedsFree');
        if (freeEl) freeEl.textContent = primaryBed.availableBeds + ' / ' + primaryBed.totalBeds;
      }
      if (hospitals[0]) {
        const kpiCards = document.querySelectorAll('main > section.grid span.font-headline.text-headline-lg');
        if (kpiCards[2]) {
          kpiCards[2].setAttribute('data-i18n', 'hospital:units');
          kpiCards[2].setAttribute('data-i18n-vars', JSON.stringify({ count: hospitals[0].bloodBankUnits }));
          kpiCards[2].textContent = t('hospital:units', { count: hospitals[0].bloodBankUnits }, hospitals[0].bloodBankUnits + ' Units');
        }
      }
    } catch {
      // Preserve static Stitch capacity preview offline
    }

    const origAdjust = window.adjustBeds;
    window.adjustBeds = async function (delta) {
      if (getToken() && primaryBed) {
        const nextAvail = Math.max(0, Math.min(primaryBed.totalBeds, primaryBed.availableBeds + delta));
        try {
          const updated = await apiRequest('/api/beds/' + encodeURIComponent(primaryBed.id), {
            method: 'PATCH',
            body: { availableBeds: nextAvail },
          });
          if (updated.bed) {
            primaryBed = updated.bed;
            const freeEl = document.getElementById('bedsFree');
            if (freeEl) freeEl.textContent = primaryBed.availableBeds + ' / ' + primaryBed.totalBeds;
            return;
          }
        } catch {
          // Fall through cleanly
        }
      }
      if (typeof origAdjust === 'function') origAdjust(delta);
    };
  }

  let portalBooted = false;
  async function bootAanchalPortal() {
    if (portalBooted) return;
    portalBooted = true;
    if (window.AanchalI18n && window.AanchalI18n.ready) {
      await Promise.race([
        window.AanchalI18n.ready,
        new Promise(function (resolve) { setTimeout(resolve, 1500); }),
      ]);
    }
    void syncHealthAndLanguages();
    const portal = detectPortal();
    if (portal === 'landing') void initLandingPortal();
    else if (portal === 'mother') void initMotherPortal();
    else if (portal === 'asha') void initAshaPortal();
    else if (portal === 'doctor') void initDoctorPortal();
    else if (portal === 'booking') void initBookingPortal();
    else if (portal === 'hospital') void initHospitalPortal();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootAanchalPortal);
  } else {
    bootAanchalPortal();
  }
})();
