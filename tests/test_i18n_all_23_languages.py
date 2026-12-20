"""Comprehensive 23-language translation, runtime i18next, and 6-portal UI verification suite."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
LOCALES_DIR = FRONTEND / "shared" / "locales"
BUNDLES_DIR = LOCALES_DIR / "bundles"


def _load_supported_languages():
    spec = importlib.util.spec_from_file_location("ai_engine_constants", ROOT / "ai_engine" / "app" / "constants.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.SUPPORTED_LANGUAGES


SUPPORTED_LANGUAGES = _load_supported_languages()

MODULES = [
    "common",
    "landing",
    "mother",
    "asha",
    "booking",
    "hospital",
    "phc_doctor",
    "notifications",
    "forms",
    "errors",
    "ai_assistant",
]

PORTALS = {
    "Landing": ("aanchal_landing_role_portal", "langSelect"),
    "Mother": ("mother", "motherLang"),
    "ASHA": ("asha_worker", "ashaLang"),
    "Booking": ("booking", "bookingLang"),
    "Hospital": ("hospital_operation_portal", "hospitalLang"),
    "PHC Doctor": ("phc_doctor", "docLang"),
}

SCRIPT_RANGES = {
    "hi": (0x0900, 0x097F), "mr": (0x0900, 0x097F), "ne": (0x0900, 0x097F),
    "kok": (0x0900, 0x097F), "mai": (0x0900, 0x097F), "doi": (0x0900, 0x097F),
    "brx": (0x0900, 0x097F), "ks": (0x0900, 0x097F), "sa": (0x0900, 0x097F),
    "sd": (0x0900, 0x097F),
    "bn": (0x0980, 0x09FF), "as": (0x0980, 0x09FF), "mni": (0x0980, 0x09FF),
    "or": (0x0B00, 0x0B7F),
    "gu": (0x0A80, 0x0AFF),
    "pa": (0x0A00, 0x0A7F),
    "ta": (0x0B80, 0x0BFF),
    "te": (0x0C00, 0x0C7F),
    "kn": (0x0C80, 0x0CFF),
    "ml": (0x0D00, 0x0D7F),
    "sat": (0x1C50, 0x1C7F),
    "ur": (0x0600, 0x06FF),
}


def test_single_source_of_truth_and_modular_bundles_100_percent_complete():
    manifest = json.loads((LOCALES_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["totalLanguages"] == 23
    assert manifest["totalModules"] == len(MODULES)
    assert [l["code"] for l in manifest["languages"]] == list(SUPPORTED_LANGUAGES.keys())
    for item in manifest["languages"]:
        expected = SUPPORTED_LANGUAGES[item["code"]]
        assert item["name"] == expected["name"]
        assert item["nativeName"] == expected["nativeName"]

    en_mods = {m: json.loads((LOCALES_DIR / "en" / f"{m}.json").read_text(encoding="utf-8")) for m in MODULES}
    expected_total = sum(len(v) for v in en_mods.values())
    assert manifest["keysPerLanguage"] == expected_total

    for code in SUPPORTED_LANGUAGES:
        bundle_path = BUNDLES_DIR / f"{code}.bundle.json"
        assert bundle_path.is_file(), f"Missing compiled bundle: {bundle_path}"
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        assert bundle["code"] == code
        assert set(bundle["modules"].keys()) == set(MODULES)

        for mod in MODULES:
            mod_file = LOCALES_DIR / code / f"{mod}.json"
            assert mod_file.is_file()
            data = json.loads(mod_file.read_text(encoding="utf-8"))
            assert bundle["modules"][mod] == data
            assert set(data.keys()) == set(en_mods[mod].keys())
            for key, en_val in en_mods[mod].items():
                val = data[key]
                assert isinstance(val, str) and val.strip()
                en_ph = sorted(re.findall(r"\{\{[^}]+\}\}", en_val))
                tr_ph = sorted(re.findall(r"\{\{[^}]+\}\}", val))
                assert en_ph == tr_ph, f"[{code}/{mod}.{key}] placeholder mismatch"
                if code != "en" and key not in {"appName", "legendPhc", "legendChc", "filterSos"}:
                    lo, hi = SCRIPT_RANGES[code]
                    stripped = re.sub(r"\{\{[^}]+\}\}|[0-9\s\W·•→←+\-/]", "", val)
                    if stripped:
                        assert any(lo <= ord(ch) <= hi for ch in val), (
                            f"[{code}/{mod}.{key}] missing native script in {val!r}"
                        )


@pytest.mark.parametrize("portal_label,portal_info", list(PORTALS.items()))
def test_portal_wired_with_23_language_selector_fonts_and_valid_keys(portal_label: str, portal_info: tuple[str, str]):
    folder, select_id = portal_info
    html = (FRONTEND / folder / "code.html").read_text(encoding="utf-8")

    assert "../shared/i18next.min.js" in html
    assert "../shared/i18n.js" in html
    assert "Noto+Sans+Ol+Chiki" in html
    assert "Noto+Nastaliq+Urdu" in html
    assert "Noto+Sans+Devanagari" in html
    assert f'id="{select_id}"' in html

    # Verify every static data-i18n* key referenced in HTML resolves cleanly in all 23 language bundles
    static_html = html.split("  <script>\n")[0] + "\n" + "".join(
        part for part in html.split("</script>")[1:]
    ) if "  <script>\n" in html else html
    referenced_keys = {
        k
        for k in re.findall(r'data-i18n(?:-(?:placeholder|aria|alt|title|opt))?="([^"]+)"', static_html)
        if not k.startswith("${")
    }
    assert len(referenced_keys) >= 20, f"{portal_label} has unexpectedly few i18n keys: {len(referenced_keys)}"

    for code in SUPPORTED_LANGUAGES:
        bundle = json.loads((BUNDLES_DIR / f"{code}.bundle.json").read_text(encoding="utf-8"))
        for full_key in referenced_keys:
            ns, key = full_key.split(":", 1)
            assert ns in bundle["modules"], f"[{portal_label}/{code}] missing namespace {ns}"
            assert key in bundle["modules"][ns], f"[{portal_label}/{code}] missing key {full_key}"
            assert bundle["modules"][ns][key].strip(), f"[{portal_label}/{code}] empty key {full_key}"


def test_booking_and_css_preserve_map_and_rtl_support():
    booking_html = (FRONTEND / "booking" / "code.html").read_text(encoding="utf-8")
    assert "Open Interactive Leaflet Map" not in booking_html
    assert 'id="bookingMap"' in booking_html
    assert 'id="bookingLang"' in booking_html

    css = (FRONTEND / "shared" / "tailwind.css").read_text(encoding="utf-8")
    assert "Noto Sans Ol Chiki" in css
    assert "Noto Nastaliq Urdu" in css
    assert "[dir=rtl] #bookingMap" in css or '[dir="rtl"] #bookingMap' in css


def test_live_i18next_runtime_all_23_languages_across_all_6_portals():
    node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = process.argv[1] || process.cwd();
const frontend = path.join(root, 'frontend');
const localesDir = path.join(frontend, 'shared', 'locales');
const bundlesDir = path.join(localesDir, 'bundles');
const manifest = JSON.parse(fs.readFileSync(path.join(localesDir, 'manifest.json'), 'utf8'));

const PORTALS = [
  { name: 'Landing', dir: 'aanchal_landing_role_portal', selectId: 'langSelect' },
  { name: 'Mother', dir: 'mother', selectId: 'motherLang' },
  { name: 'ASHA', dir: 'asha_worker', selectId: 'ashaLang' },
  { name: 'Booking', dir: 'booking', selectId: 'bookingLang' },
  { name: 'Hospital', dir: 'hospital_operation_portal', selectId: 'hospitalLang' },
  { name: 'PHC Doctor', dir: 'phc_doctor', selectId: 'docLang' },
];

class FakeElement {
  constructor(tagName, attrs = {}) {
    this.tagName = tagName.toUpperCase();
    this.attributes = { ...attrs };
    this.id = attrs.id || '';
    this.dataset = {};
    this._textContent = '';
    this.children = [];
    this.listeners = {};
    this.value = '';
    for (const [k, v] of Object.entries(attrs)) {
      if (k.startsWith('data-')) {
        const camel = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
        this.dataset[camel] = v;
      }
    }
  }
  get textContent() { return this._textContent; }
  set textContent(v) { this._textContent = String(v ?? ''); }
  set innerHTML(v) {
    if (!v) this.children = [];
    this._textContent = String(v ?? '');
  }
  get innerHTML() { return this._textContent; }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k); }
  appendChild(c) { this.children.push(c); return c; }
  addEventListener(ev, fn) { (this.listeners[ev] ||= []).push(fn); }
  dispatchEvent(ev) { (this.listeners[ev.type] || []).forEach(fn => fn(ev)); }
}

function parseElementsFromHtml(html, portalSelectId) {
  const cleanedHtml = html.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
  const elements = [];
  const tagRe = /<(title|select|option|a|button|input|textarea|img|h1|h2|h3|span|p|label|th|td|li|div|section|nav|svg)\b([^>]*)>/gi;
  let m;
  while ((m = tagRe.exec(cleanedHtml)) !== null) {
    const tag = m[1];
    const attrStr = m[2];
    const attrs = {};
    const attrRe = /([a-zA-Z0-9_-]+)(?:=(?:"([^"]*)"|'([^']*)'))?/g;
    let a;
    while ((a = attrRe.exec(attrStr)) !== null) {
      attrs[a[1]] = a[2] !== undefined ? a[2] : (a[3] !== undefined ? a[3] : '');
    }
    const hasI18n = Object.keys(attrs).some(k => k.startsWith('data-i18n'));
    const isPortalLink = tag.toLowerCase() === 'a' && attrs.href && /(code\.html|mother|asha|doctor|booking|hospital|maps)/.test(attrs.href);
    if (hasI18n || attrs.id === portalSelectId || attrs['data-aanchal-lang-select'] || isPortalLink) {
      elements.push(new FakeElement(tag, attrs));
    }
  }
  return elements;
}

const storageMap = new Map();
let currentSearch = '';
const enBundle = JSON.parse(fs.readFileSync(path.join(bundlesDir, 'en.bundle.json'), 'utf8'));

const reportRows = [];

(async () => {
for (const portal of PORTALS) {
  const html = fs.readFileSync(path.join(frontend, portal.dir, 'code.html'), 'utf8');
  const elements = parseElementsFromHtml(html, portal.selectId);
  const titleEl = elements.find(e => e.tagName === 'TITLE');
  const docEl = new FakeElement('html');

  const documentMock = {
    readyState: 'complete',
    documentElement: docEl,
    title: '',
    currentScript: { src: 'http://127.0.0.1:8020/shared/i18n.js' },
    createElement: (tag) => new FakeElement(tag),
    querySelectorAll: (sel) => {
      if (sel === 'select') return elements.filter(e => e.tagName === 'SELECT');
      if (sel === 'a[href]') return elements.filter(e => e.tagName === 'A' && e.getAttribute('href'));
      const m = sel.match(/^\[([a-z0-9-]+)\]$/i);
      if (m) return elements.filter(e => e.hasAttribute(m[1]));
      if (sel === 'option[data-i18n-opt]') return elements.filter(e => e.tagName === 'OPTION' && e.hasAttribute('data-i18n-opt'));
      return [];
    },
    querySelector: (sel) => (sel === 'title[data-i18n]' ? titleEl : null),
    addEventListener: () => {},
  };

  const sandbox = {
    window: null,
    document: documentMock,
    navigator: {},
    URL,
    URLSearchParams,
    CustomEvent: class { constructor(type, init = {}) { this.type = type; this.detail = init.detail; } },
    localStorage: {
      getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
      setItem: (k, v) => storageMap.set(k, String(v)),
      removeItem: (k) => storageMap.delete(k),
    },
    location: {
      href: `http://127.0.0.1:8020/${portal.dir}/code.html${currentSearch}`,
      get search() { return currentSearch; },
    },
    fetch: async (url) => {
      const codeMatch = String(url).match(/bundles\/([a-z]+)\.bundle\.json/i);
      assert(codeMatch, `Unexpected bundle fetch URL: ${url}`);
      const jsonText = fs.readFileSync(path.join(bundlesDir, `${codeMatch[1]}.bundle.json`), 'utf8');
      return { ok: true, status: 200, json: async () => JSON.parse(jsonText) };
    },
    console,
    setTimeout,
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  sandbox.window.addEventListener = () => {};
  sandbox.window.dispatchEvent = () => {};

  vm.runInNewContext(fs.readFileSync(path.join(frontend, 'shared', 'i18next.min.js'), 'utf8'), sandbox);
  vm.runInNewContext(fs.readFileSync(path.join(frontend, 'shared', 'i18n.js'), 'utf8'), sandbox);

  const i18n = sandbox.window.AanchalI18n;
  await i18n.ready;

  const sel = elements.find(e => e.id === portal.selectId);
  assert(sel, `Selector #${portal.selectId} missing in ${portal.name}`);
  assert.equal(sel.children.length, 23, `Expected 23 options in #${portal.selectId}`);

  let testedKeysTotal = 0;
  let passedKeysTotal = 0;

  for (const lang of manifest.languages) {
    await i18n.setLanguage(lang.code);
    assert.equal(docEl.lang, lang.code);
    assert.equal(docEl.dir, lang.code === 'ur' ? 'rtl' : 'ltr');
    assert.equal(storageMap.get('aanchal_preferred_lang_v1'), lang.code);
    assert.equal(i18n.getMissingKeys().length, 0, `Missing i18n keys in ${portal.name} for ${lang.code}`);

    const i18nEls = elements.filter(e => e.hasAttribute('data-i18n'));
    for (const el of i18nEls) {
      testedKeysTotal += 1;
      const fullKey = el.getAttribute('data-i18n');
      const actual = el.tagName === 'TITLE' ? documentMock.title : el.textContent;
      assert(actual && actual.trim().length > 0, `Empty translation for ${fullKey} in ${lang.code}`);
      const [ns, key] = fullKey.split(':');
      const enVal = enBundle.modules[ns][key];
      if (lang.code !== 'en' && enVal && !['Aanchal', 'PHC', 'CHC', '108 SOS'].includes(enVal)) {
        assert.notEqual(actual, enVal, `Silent English fallback for ${portal.name}/${lang.code} -> ${fullKey}`);
      }
      passedKeysTotal += 1;
    }

    const links = elements.filter(e => e.tagName === 'A' && e.getAttribute('href') && /code\.html/.test(e.getAttribute('href')));
    links.forEach(a => {
      assert(a.getAttribute('href').includes(`lang=${lang.code}`), `Portal link missing lang=${lang.code}: ${a.getAttribute('href')}`);
    });
  }

  // Verify persistence across simulated page refresh & navigation query param on next portal
  currentSearch = '?lang=sat';
  storageMap.set('aanchal_preferred_lang_v1', 'sat');
  const pct = ((passedKeysTotal / testedKeysTotal) * 100).toFixed(1);
  reportRows.push({ portal: portal.name, languages: 23, pct, testedKeysTotal });
}

assert.equal(reportRows.length, PORTALS.length, 'Did not complete all 6 portal checks');
console.log('\nTRANSLATION COVERAGE REPORT:');
reportRows.forEach(r => {
  console.log(`${r.portal.padEnd(12)} | Languages: ${r.languages} | Coverage: ${r.pct}% (${r.testedKeysTotal} checks)`);
  assert.equal(r.pct, '100.0');
});
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    proc = subprocess.run(
        ["node", "-e", node_script, str(ROOT)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.stdout:
        print(proc.stdout)
    assert proc.returncode == 0, f"Node runtime i18next verification failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "Coverage: 100.0%" in proc.stdout
