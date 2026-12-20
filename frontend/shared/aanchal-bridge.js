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

  async function apiRequest(path, options) {
    const opts = options || {};
    const headers = Object.assign({}, opts.headers || {});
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
      const msg = (json && json.error && json.error.message) || 'HTTP ' + res.status;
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

  function updateSyncBadge(online, labelText) {
    const btn = document.getElementById('syncPillBtn') || document.getElementById('ashaSyncBtn');
    const icon = document.getElementById('syncIcon') || document.getElementById('ashaSyncIcon');
    const label = document.getElementById('syncLabel') || document.getElementById('ashaSyncText');
    if (!btn || !icon || !label) return;
    if (online) {
      btn.className = 'inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm border border-light-outline-variant shrink-0';
      icon.className = 'w-2 h-2 rounded-full bg-risk-low inline-block';
      label.textContent = labelText || 'Online • API Synced';
    } else {
      btn.className = 'inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded-full bg-risk-medium-container text-on-risk-medium-container font-label text-label-sm border border-light-outline-variant shrink-0';
      icon.className = 'w-2 h-2 rounded-full bg-risk-medium inline-block';
      label.textContent = labelText || 'Offline • Demo Mode';
    }
  }

  async function syncHealthAndLanguages() {
    try {
      const h = await apiRequest('/api/health');
      updateSyncBadge(h.status === 'ok', h.status === 'ok' ? 'Online • API Synced' : 'Online • Degraded');
    } catch {
      updateSyncBadge(false, 'Offline • Demo Mode');
    }

    const langSelect =
      document.getElementById('langSelect') ||
      document.getElementById('motherLang') ||
      document.getElementById('ashaLang') ||
      document.getElementById('docLang');
    if (langSelect) {
      try {
        const res = await apiRequest('/api/ai/languages');
        if (Array.isArray(res.languages) && res.languages.length > 0) {
          const prev = langSelect.value || 'en';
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

  function wireAuthModal(onAuthenticated) {
    const docForm = document.getElementById('auth-panel-doctor');
    const careCodeBtn = document.querySelector('#auth-panel-mother button[onclick*="Care Card"]');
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
          showAuthStatus('Enter mobile/email and password.', true);
          return;
        }
        try {
          const res = await apiRequest('/api/auth/login', {
            method: 'POST',
            body: { identifier: id.trim(), password: pw },
          });
          setSession(res.accessToken, res.user);
          showAuthStatus('Signed in as ' + res.user.fullName + ' (' + res.user.role + ').', false);
          if (typeof onAuthenticated === 'function') await onAuthenticated(res.user);
          setTimeout(function () {
            const dlg = document.getElementById('authModal');
            if (dlg && dlg.open) dlg.close();
          }, 600);
        } catch (err) {
          showAuthStatus(err.message || 'Sign-in failed.', true);
        }
      };
    }

    if (careCodeBtn) {
      careCodeBtn.onclick = async function () {
        const code = ((document.getElementById('authCareCode') || {}).value || '').trim();
        if (!code) return;
        if (!getToken()) {
          showAuthStatus('Sign in via credentials first to link your Maternal Care Card.', true);
          return;
        }
        try {
          await apiRequest('/api/mothers/claim-care-card', {
            method: 'POST',
            body: { careCardId: code },
          });
          showAuthStatus('Care Card ' + code + ' linked to your account.', false);
          if (typeof onAuthenticated === 'function') await onAuthenticated();
        } catch (err) {
          showAuthStatus(err.message || 'Unable to link Care Card.', true);
        }
      };
    }
  }

  async function initLandingPortal() {
    try {
      const facRes = await apiRequest('/api/facilities?lat=26.8467&lng=80.9462');
      const facs = facRes.facilities || [];
      if (facs.length > 0 && document.getElementById('landingGps')) {
        const nearest = facs[0];
        const d = typeof nearest.distanceKm === 'number' ? nearest.distanceKm + ' km' : 'nearby';
        document.getElementById('landingGps').textContent =
          'GPS 26.8467° N, 80.9462° E · Nearest: ' + nearest.name + ' (' + d + ')';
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
            const badgeCls =
              riskKey === 'high'
                ? 'bg-risk-high-container text-on-risk-high-container'
                : riskKey === 'medium'
                  ? 'bg-risk-medium-container text-on-risk-medium-container'
                  : 'bg-risk-low-container text-on-risk-low-container';
            return (
              '<tr data-risk="' + riskKey + '">' +
              '<td class="py-gutter-sm px-gutter-sm font-title text-title-md text-light-on-surface">' + escapeHtml(m.fullName) + '</td>' +
              '<td class="py-gutter-sm px-gutter-sm font-mono text-mono-sm text-light-on-surface-variant">' + escapeHtml(m.village) + '</td>' +
              '<td class="py-gutter-sm px-gutter-sm font-mono text-mono-sm">' + escapeHtml(preg.gestationalWeeks || '--') + ' wks</td>' +
              '<td class="py-gutter-sm px-gutter-sm"><span class="px-gutter-sm py-gutter-xs rounded-full font-label text-label-sm ' + badgeCls + '">' + escapeHtml(rawRisk) + '</span></td>' +
              '</tr>'
            );
          })
          .join('');
      } catch {
        // Ignore if unauthorized/offline
      }
    };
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
        if (greet) greet.textContent = 'Namaste, ' + activeMother.fullName;

        const [ciRes, histRes] = await Promise.allSettled([
          apiRequest('/api/mothers/' + encodeURIComponent(activeMother.id) + '/care-instructions'),
          apiRequest('/api/checkups/' + encodeURIComponent(activeMother.id) + '/history'),
        ]);
        if (ciRes.status === 'fulfilled' && Array.isArray(ciRes.value.careInstructions) && ciRes.value.careInstructions[0]) {
          const instrEl = document.getElementById('doctorInstruction');
          if (instrEl) instrEl.textContent = ciRes.value.careInstructions[0].instructionText;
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
          const lang = (document.getElementById('motherLang') || {}).value || 'en';
          const reply = await apiRequest('/api/ai/assistant', {
            method: 'POST',
            body: { message: query, languageCode: lang, role: 'mother' },
          });
          const doList = document.getElementById('doList');
          const dontList = document.getElementById('dontList');
          if (doList) {
            doList.innerHTML = '<li>' + escapeHtml(reply.reply || reply.guidance || 'Consult your PHC doctor.') + '</li>';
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
          document.getElementById('nextVisitSummary').textContent = booking.timeSlotLabel || 'Scheduled';
          document.getElementById('nextVisitFacility').textContent = booking.facilityName || facText;
          document.getElementById('nextVisitStatus').textContent = booking.status || 'Confirmed';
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
      btn.className = 'min-h-[44px] w-full rounded-full border border-risk-high text-risk-high font-label text-label-lg';
      btn.textContent = 'Log Live GPS Emergency Alert';
      btn.onclick = async function () {
        if (!getToken()) {
          btn.textContent = 'Sign in first (or tap Call 108 Ambulance above)';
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
          btn.textContent = 'SOS Alert Sent to Nearest PHC';
        } catch (err) {
          btn.textContent = err.message || 'Unable to log SOS; Call 108 immediately';
        }
      };
      sosFooter.insertBefore(btn, sosFooter.lastElementChild);
    }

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

    if (getToken()) {
      try {
        const mRes = await apiRequest('/api/mothers');
        if (mRes.mothers && mRes.mothers[0]) activeMotherId = mRes.mothers[0].id;
      } catch {
        // Ignore
      }
    }

    try {
      const fRes = await apiRequest('/api/facilities?lat=26.8467&lng=80.9462');
      liveFacilities = fRes.facilities || [];
      const listEl = document.getElementById('facilityList');
      if (listEl && liveFacilities.length > 0) {
        selectedFacility = liveFacilities[0];
        const updateBookingHeader = function (f) {
          selectedFacility = f;
          const sub = document.getElementById('bookDoctorSub');
          const badge = document.getElementById('bookAvailBadge');
          const dist = typeof f.distanceKm === 'number' ? ' (' + f.distanceKm + ' km)' : '';
          if (sub) sub.textContent = f.name + dist;
          if (badge) {
            badge.textContent = f.doctorsAvailableCount > 0 ? f.doctorsAvailableCount + ' Doctors' : 'Open';
          }
        };
        updateBookingHeader(selectedFacility);

        listEl.innerHTML = liveFacilities
          .map(function (f, idx) {
            const avail = f.doctorsAvailableCount > 0;
            const near = typeof f.distanceKm === 'number' && f.distanceKm <= 5;
            const bedsInfo = typeof f.totalAvailableBeds === 'number' ? ' · ' + f.totalAvailableBeds + ' Beds' : '';
            const distText = typeof f.distanceKm === 'number' ? f.distanceKm + ' km' : '';
            return (
              '<article data-fac-id="' + escapeHtml(f.id) + '" data-available="' + avail + '" data-near="' + near + '" class="cursor-pointer rounded-md border ' + (idx === 0 ? 'border-light-primary bg-light-primary-soft' : 'border-light-outline-variant bg-light-surface-container-lowest hover:bg-light-surface-container-low') + ' p-gutter-sm flex flex-col gap-gutter-xs">' +
              '<div class="flex items-center justify-between gap-gutter-xs">' +
              '<h2 data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">' + (idx + 1) + '. ' + escapeHtml(f.name) + '</h2>' +
              '<span class="px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm">' + escapeHtml(f.facilityType) + '</span>' +
              '</div>' +
              '<p data-design-text-token="body-md" class="font-body text-body-md text-light-on-surface">' + escapeHtml(f.address) + '</p>' +
              '<p data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">' + escapeHtml(distText + bedsInfo) + '</p>' +
              '</article>'
            );
          })
          .join('');

        listEl.querySelectorAll('article[data-fac-id]').forEach(function (card) {
          card.addEventListener('click', function () {
            const fid = card.getAttribute('data-fac-id');
            const found = liveFacilities.find(function (x) { return x.id === fid; });
            if (found) updateBookingHeader(found);
            listEl.querySelectorAll('article[data-fac-id]').forEach(function (el) {
              el.className = (el === card)
                ? 'cursor-pointer rounded-md border border-light-primary bg-light-primary-soft p-gutter-sm flex flex-col gap-gutter-xs'
                : 'cursor-pointer rounded-md border border-light-outline-variant bg-light-surface-container-lowest hover:bg-light-surface-container-low p-gutter-sm flex flex-col gap-gutter-xs';
            });
          });
        });
      }
    } catch {
      // Preserve static Stitch cards if backend unreachable
    }

    const origConfirmApt = window.confirmAppointment;
    window.confirmAppointment = async function (e) {
      if (e) e.preventDefault();
      if (getToken() && selectedFacility && activeMotherId) {
        try {
          const dateVal = (document.getElementById('aptDate') || {}).value || '2026-12-20';
          const slotVal = (document.getElementById('aptSlot') || {}).value || '10:30 AM';
          const reasonVal = (document.getElementById('aptReason') || {}).value || 'ANC Checkup';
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
          const list = document.getElementById('aptConfirmedList');
          if (list) {
            const card = document.createElement('div');
            card.className = 'bg-light-primary-soft rounded-md p-gutter-sm flex items-center justify-between gap-gutter-sm';
            card.innerHTML =
              '<div><p class="font-label text-label-lg text-light-on-surface">' + escapeHtml(b.facilityName || selectedFacility.name) + '</p>' +
              '<p class="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">' + escapeHtml(dateVal + ' · ' + b.timeSlotLabel + ' · ' + b.bookingToken) + '</p></div>' +
              '<span class="px-gutter-sm py-gutter-xs rounded-full bg-risk-low-container text-on-risk-low-container font-label text-label-sm">' + escapeHtml(b.status) + '</span>';
            list.prepend(card);
          }
          return;
        } catch {
          // Fall through cleanly
        }
      }
      if (typeof origConfirmApt === 'function') origConfirmApt(e);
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
        if (kpiCards[2]) kpiCards[2].textContent = hospitals[0].bloodBankUnits + ' Units';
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

  document.addEventListener('DOMContentLoaded', function () {
    const mapsLink = document.querySelector('a[data-maps-link="true"]');
    if (mapsLink && API_BASE === '') {
      mapsLink.setAttribute('href', '/maps/');
    }
    void syncHealthAndLanguages();
    const portal = detectPortal();
    if (portal === 'landing') void initLandingPortal();
    else if (portal === 'mother') void initMotherPortal();
    else if (portal === 'asha') void initAshaPortal();
    else if (portal === 'doctor') void initDoctorPortal();
    else if (portal === 'booking') void initBookingPortal();
    else if (portal === 'hospital') void initHospitalPortal();
  });
})();
