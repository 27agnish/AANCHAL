(function (global) {
  'use strict';

  var STORAGE_KEY = 'aanchal_preferred_lang_v1';
  var LEGACY_KEYS = ['aanchal_lang', 'aanchal_mother_lang', 'aanchal_asha_lang', 'aanchal_doc_lang'];

  var LANGUAGES = [
    { code: 'en', name: 'English', nativeName: 'English', rtl: false },
    { code: 'as', name: 'Assamese', nativeName: 'অসমীয়া', rtl: false },
    { code: 'bn', name: 'Bengali', nativeName: 'বাংলা', rtl: false },
    { code: 'brx', name: 'Bodo', nativeName: 'बड़ो', rtl: false },
    { code: 'doi', name: 'Dogri', nativeName: 'डोगरी', rtl: false },
    { code: 'gu', name: 'Gujarati', nativeName: 'ગુજરાતી', rtl: false },
    { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी', rtl: false },
    { code: 'kn', name: 'Kannada', nativeName: 'ಕನ್ನಡ', rtl: false },
    { code: 'ks', name: 'Kashmiri', nativeName: 'कॉशुर', rtl: false },
    { code: 'kok', name: 'Konkani', nativeName: 'कोंकणी', rtl: false },
    { code: 'mai', name: 'Maithili', nativeName: 'मैथिली', rtl: false },
    { code: 'ml', name: 'Malayalam', nativeName: 'മലയാളം', rtl: false },
    { code: 'mni', name: 'Manipuri', nativeName: 'মৈতৈলোন্', rtl: false },
    { code: 'mr', name: 'Marathi', nativeName: 'मराठी', rtl: false },
    { code: 'ne', name: 'Nepali', nativeName: 'नेपाली', rtl: false },
    { code: 'or', name: 'Odia', nativeName: 'ଓଡ଼ିଆ', rtl: false },
    { code: 'pa', name: 'Punjabi', nativeName: 'ਪੰਜਾਬੀ', rtl: false },
    { code: 'sa', name: 'Sanskrit', nativeName: 'संस्कृतम्', rtl: false },
    { code: 'sat', name: 'Santali', nativeName: 'ᱥᱟᱱᱛᱟᱲᱤ', rtl: false },
    { code: 'sd', name: 'Sindhi', nativeName: 'सिन्धी', rtl: false },
    { code: 'ta', name: 'Tamil', nativeName: 'தமிழ்', rtl: false },
    { code: 'te', name: 'Telugu', nativeName: 'తెలుగు', rtl: false },
    { code: 'ur', name: 'Urdu', nativeName: 'اردو', rtl: true },
  ];

  var MODULES = [
    'common',
    'landing',
    'mother',
    'asha',
    'booking',
    'hospital',
    'phc_doctor',
    'notifications',
    'forms',
    'errors',
    'ai_assistant',
  ];

  var LANG_MAP = Object.create(null);
  LANGUAGES.forEach(function (item) {
    LANG_MAP[item.code] = item;
  });

  var ALIASES = {
    english: 'en', eng: 'en',
    assamese: 'as', asm: 'as',
    bengali: 'bn', bangla: 'bn', ben: 'bn',
    bodo: 'brx',
    dogri: 'doi',
    gujarati: 'gu', guj: 'gu',
    hindi: 'hi', hin: 'hi',
    kannada: 'kn', kan: 'kn',
    kashmiri: 'ks', kas: 'ks',
    konkani: 'kok',
    maithili: 'mai',
    malayalam: 'ml', mal: 'ml',
    manipuri: 'mni', meitei: 'mni',
    marathi: 'mr', mar: 'mr',
    nepali: 'ne', nep: 'ne',
    odia: 'or', oriya: 'or', ori: 'or',
    punjabi: 'pa', panjabi: 'pa', pan: 'pa',
    sanskrit: 'sa', san: 'sa',
    santali: 'sat', santhali: 'sat',
    sindhi: 'sd', snd: 'sd',
    tamil: 'ta', tam: 'ta',
    telugu: 'te', tel: 'te',
    urdu: 'ur', urd: 'ur',
  };

  var SCRIPT_BASE = (function () {
    try {
      if (document.currentScript && document.currentScript.src) {
        return new URL('.', document.currentScript.src).href;
      }
    } catch (_e) {}
    return '../shared/';
  })();

  var loadedBundles = Object.create(null);
  var pendingLoads = Object.create(null);
  var missingKeys = [];
  var i18nextReady = false;

  function normalizeCode(raw) {
    if (!raw) return 'en';
    var cleaned = String(raw).trim().toLowerCase().replace('_', '-');
    var primary = cleaned.split('-')[0];
    if (LANG_MAP[cleaned]) return cleaned;
    if (LANG_MAP[primary]) return primary;
    if (ALIASES[cleaned]) return ALIASES[cleaned];
    if (ALIASES[primary]) return ALIASES[primary];
    return 'en';
  }

  function readInitialLang() {
    try {
      var params = new URLSearchParams(global.location.search || '');
      var urlLang = params.get('lang');
      if (urlLang) {
        var normUrl = normalizeCode(urlLang);
        if (LANG_MAP[normUrl]) return normUrl;
      }
    } catch (_e) {}

    try {
      var stored = global.localStorage.getItem(STORAGE_KEY);
      if (stored && LANG_MAP[normalizeCode(stored)]) return normalizeCode(stored);
      for (var i = 0; i < LEGACY_KEYS.length; i++) {
        var legacy = global.localStorage.getItem(LEGACY_KEYS[i]);
        if (legacy && LANG_MAP[normalizeCode(legacy)]) return normalizeCode(legacy);
      }
    } catch (_e) {}

    return 'en';
  }

  var activeLang = readInitialLang();

  function persistLang(code) {
    try {
      global.localStorage.setItem(STORAGE_KEY, code);
      global.localStorage.setItem('aanchal_lang', code);
      LEGACY_KEYS.forEach(function (k) {
        global.localStorage.setItem(k, code);
      });
    } catch (_e) {}
  }

  function getLanguageMeta(code) {
    return LANG_MAP[normalizeCode(code)] || LANG_MAP.en;
  }

  function interpolate(text, vars) {
    if (!vars || typeof text !== 'string') return text;
    return text.replace(/\{\{\s*([^}]+?)\s*\}\}/g, function (_, name) {
      return Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : '';
    });
  }

  function getBundleUrl(code) {
    return new URL('locales/bundles/' + code + '.bundle.json', SCRIPT_BASE).href;
  }

  function loadBundle(code) {
    var norm = normalizeCode(code);
    if (loadedBundles[norm]) return Promise.resolve(loadedBundles[norm]);
    if (pendingLoads[norm]) return pendingLoads[norm];

    var url = getBundleUrl(norm);
    var p = fetch(url, { cache: 'default' })
      .then(function (resp) {
        if (!resp.ok) throw new Error('Failed to load language bundle ' + norm + ' (' + resp.status + ')');
        return resp.json();
      })
      .then(function (bundle) {
        loadedBundles[norm] = bundle;
        delete pendingLoads[norm];
        return bundle;
      })
      .catch(function (err) {
        delete pendingLoads[norm];
        throw err;
      });

    pendingLoads[norm] = p;
    return p;
  }

  function addResourcesToI18next(code, bundle) {
    if (!global.i18next || !bundle || !bundle.modules) return;
    Object.keys(bundle.modules).forEach(function (ns) {
      global.i18next.addResourceBundle(code, ns, bundle.modules[ns], true, true);
    });
  }

  function initI18nextWithBundle(code, bundle) {
    var resources = {};
    resources[code] = bundle.modules;

    if (!global.i18next) {
      loadedBundles[code] = bundle;
      i18nextReady = true;
      return Promise.resolve();
    }

    if (i18nextReady) {
      addResourcesToI18next(code, bundle);
      return global.i18next.changeLanguage(code);
    }

    return global.i18next.init({
      lng: code,
      fallbackLng: false,
      ns: MODULES,
      defaultNS: 'common',
      resources: resources,
      interpolation: { escapeValue: false },
      saveMissing: true,
      missingKeyHandler: function (lngs, ns, key) {
        var entry = String(lngs) + '/' + ns + ':' + key;
        if (missingKeys.indexOf(entry) === -1) {
          missingKeys.push(entry);
          if (global.console && global.console.warn) {
            global.console.warn('[AanchalI18n] Missing translation:', entry);
          }
        }
      },
    }).then(function () {
      i18nextReady = true;
    });
  }

  function t(fullKey, varsOrFallback, maybeFallback) {
    var vars = null;
    var inlineFallback = '';
    if (typeof varsOrFallback === 'string') {
      inlineFallback = varsOrFallback;
    } else if (varsOrFallback && typeof varsOrFallback === 'object') {
      vars = varsOrFallback;
      if (typeof maybeFallback === 'string') inlineFallback = maybeFallback;
    }

    var colonIdx = String(fullKey).indexOf(':');
    var ns = colonIdx > 0 ? fullKey.slice(0, colonIdx) : 'common';
    var key = colonIdx > 0 ? fullKey.slice(colonIdx + 1) : fullKey;

    if (i18nextReady && global.i18next && global.i18next.exists(key, { ns: ns, lng: activeLang })) {
      return global.i18next.t(key, Object.assign({ ns: ns, lng: activeLang }, vars || {}));
    }

    var bundle = loadedBundles[activeLang];
    if (bundle && bundle.modules && bundle.modules[ns] && Object.prototype.hasOwnProperty.call(bundle.modules[ns], key)) {
      return interpolate(bundle.modules[ns][key], vars);
    }

    if (i18nextReady) {
      var missingTag = activeLang + '/' + ns + ':' + key;
      if (missingKeys.indexOf(missingTag) === -1) missingKeys.push(missingTag);
    }

    return inlineFallback ? interpolate(inlineFallback, vars) : key;
  }

  function formatOptionLabel(lang) {
    return lang.code === 'en' ? 'English' : lang.nativeName + ' (' + lang.name + ')';
  }

  function isLanguageSelect(el) {
    if (!el || el.tagName !== 'SELECT') return false;
    var id = el.id || '';
    return (
      id === 'langSelect' ||
      id === 'motherLang' ||
      id === 'ashaLang' ||
      id === 'docLang' ||
      id === 'bookingLang' ||
      id === 'hospitalLang' ||
      el.hasAttribute('data-aanchal-lang-select')
    );
  }

  function populateSelectors(root) {
    var scope = root || document;
    var selects = scope.querySelectorAll('select');
    selects.forEach(function (sel) {
      if (!isLanguageSelect(sel)) return;
      if (!sel.dataset.aanchalLangPopulated) {
        sel.innerHTML = '';
        LANGUAGES.forEach(function (lang) {
          var opt = document.createElement('option');
          opt.value = lang.code;
          opt.textContent = formatOptionLabel(lang);
          opt.setAttribute('data-native-name', lang.nativeName);
          sel.appendChild(opt);
        });
        sel.dataset.aanchalLangPopulated = '1';
      }
      if (!sel.dataset.aanchalLangBound) {
        sel.addEventListener('change', function () {
          setLanguage(sel.value);
        });
        sel.dataset.aanchalLangBound = '1';
      }
      sel.value = activeLang;
    });
  }

  function updateDocumentMeta(code) {
    var meta = getLanguageMeta(code);
    document.documentElement.lang = meta.code;
    document.documentElement.dir = meta.rtl ? 'rtl' : 'ltr';
    var titleEl = document.querySelector('title[data-i18n]');
    if (titleEl) {
      var titleKey = titleEl.getAttribute('data-i18n');
      if (titleKey && hasKey(titleKey)) {
        document.title = t(titleKey);
      }
    } else if (document.documentElement.dataset.pageTitleKey && hasKey(document.documentElement.dataset.pageTitleKey)) {
      document.title = t(document.documentElement.dataset.pageTitleKey);
    }
  }

  function hasKey(fullKey) {
    var colonIdx = String(fullKey).indexOf(':');
    var ns = colonIdx > 0 ? fullKey.slice(0, colonIdx) : 'common';
    var key = colonIdx > 0 ? fullKey.slice(colonIdx + 1) : fullKey;
    var bundle = loadedBundles[activeLang];
    return Boolean(bundle && bundle.modules && bundle.modules[ns] && Object.prototype.hasOwnProperty.call(bundle.modules[ns], key));
  }

  function parseVars(el) {
    var raw = el.getAttribute('data-i18n-vars');
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch (_e) {
      return null;
    }
  }

  function applyDomTranslations(root) {
    var scope = root || document;
    populateSelectors(scope);
    if (!loadedBundles[activeLang]) return;

    scope.querySelectorAll('[data-i18n]').forEach(function (el) {
      var key = el.getAttribute('data-i18n');
      if (!key) return;
      if (el.tagName === 'TITLE') {
        document.title = t(key, parseVars(el));
        return;
      }
      el.textContent = t(key, parseVars(el));
    });

    scope.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-placeholder');
      if (key) el.setAttribute('placeholder', t(key, parseVars(el)));
    });

    scope.querySelectorAll('[data-i18n-aria]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-aria');
      if (key) el.setAttribute('aria-label', t(key, parseVars(el)));
    });

    scope.querySelectorAll('[data-i18n-alt]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-alt');
      if (key) el.setAttribute('alt', t(key, parseVars(el)));
    });

    scope.querySelectorAll('[data-i18n-title]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-title');
      if (key) el.setAttribute('title', t(key, parseVars(el)));
    });

    scope.querySelectorAll('option[data-i18n-opt]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-opt');
      if (key) el.textContent = t(key, parseVars(el));
    });

    updateDocumentMeta(activeLang);
    decoratePortalLinks(scope);
  }

  function decoratePortalLinks(root) {
    var scope = root || document;
    var links = scope.querySelectorAll('a[href]');
    links.forEach(function (a) {
      var href = a.getAttribute('href');
      if (!href || href.startsWith('#') || href.startsWith('http') || href.startsWith('tel:') || href.startsWith('mailto:')) {
        return;
      }
      if (!/(code\.html|mother|asha|doctor|booking|hospital|maps)/.test(href)) return;
      try {
        var parsed = new URL(href, global.location.href);
        parsed.searchParams.set('lang', activeLang);
        if (href.startsWith('/')) {
          a.setAttribute('href', parsed.pathname + parsed.search + parsed.hash);
        } else {
          // Preserve relative path structure while updating query param
          var basePart = href.split('?')[0].split('#')[0];
          var hashPart = href.indexOf('#') !== -1 ? '#' + href.split('#')[1] : '';
          a.setAttribute('href', basePart + '?lang=' + encodeURIComponent(activeLang) + hashPart);
        }
      } catch (_e) {}
    });
  }

  function emitLanguageChange(code) {
    var meta = getLanguageMeta(code);
    try {
      global.dispatchEvent(new CustomEvent('aanchal:languagechange', {
        detail: { lang: code, meta: meta },
      }));
    } catch (_e) {}
  }

  function setLanguage(code) {
    var norm = normalizeCode(code);
    activeLang = norm;
    persistLang(norm);
    return loadBundle(norm)
      .then(function (bundle) {
        return initI18nextWithBundle(norm, bundle);
      })
      .then(function () {
        applyDomTranslations(document);
        emitLanguageChange(norm);
        return norm;
      });
  }

  // Expose legacy helper names safely so existing inline handlers work seamlessly
  global.addEventListener('storage', function (ev) {
    if (ev.key === STORAGE_KEY && ev.newValue) {
      var next = normalizeCode(ev.newValue);
      if (next !== activeLang) {
        setLanguage(next);
      }
    }
  });

  var readyPromise = new Promise(function (resolve) {
    function bootstrap() {
      populateSelectors(document);
      setLanguage(activeLang)
        .then(function (lang) {
          resolve(lang);
        })
        .catch(function (err) {
          if (global.console && global.console.error) {
            global.console.error('[AanchalI18n] Initialization error:', err);
          }
          resolve(activeLang);
        });
    }

    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', bootstrap, { once: true });
    } else {
      bootstrap();
    }
  });

  global.AanchalI18n = {
    LANGUAGES: LANGUAGES,
    MODULES: MODULES,
    ready: readyPromise,
    normalizeCode: normalizeCode,
    getLanguage: function () { return activeLang; },
    getLanguageMeta: getLanguageMeta,
    setLanguage: setLanguage,
    t: t,
    hasKey: hasKey,
    applyDomTranslations: applyDomTranslations,
    populateSelectors: populateSelectors,
    getLoadedBundle: function (code) { return loadedBundles[normalizeCode(code || activeLang)] || null; },
    getMissingKeys: function () { return missingKeys.slice(); },
    // Helper for inline/unit tests to preload bundle synchronously if provided
    _registerBundleForTest: function (code, bundle) {
      var norm = normalizeCode(code);
      loadedBundles[norm] = bundle;
      return initI18nextWithBundle(norm, bundle);
    },
  };
})(typeof window !== 'undefined' ? window : globalThis);
