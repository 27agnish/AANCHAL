import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendDir = path.dirname(fileURLToPath(import.meta.url));
const localesDir = path.join(frontendDir, 'shared', 'locales');
const bundlesDir = path.join(localesDir, 'bundles');

// Authoritative list synced with ai_engine/app/constants.py (SUPPORTED_LANGUAGES)
export const LANGUAGES = [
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

export const MODULES = [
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

function extractPlaceholders(str) {
  return [...String(str).matchAll(/\{\{([^}]+)\}\}/g)].map((m) => m[1].trim()).sort();
}

function copyI18nextVendor() {
  const src = path.join(frontendDir, 'node_modules', 'i18next', 'dist', 'umd', 'i18next.min.js');
  const dest = path.join(frontendDir, 'shared', 'i18next.min.js');
  if (fs.existsSync(src)) {
    fs.copyFileSync(src, dest);
  } else if (!fs.existsSync(dest)) {
    throw new Error(`Missing i18next UMD bundle at ${src} and ${dest}`);
  }
}

function buildBundles() {
  copyI18nextVendor();
  fs.mkdirSync(bundlesDir, { recursive: true });

  const enModules = {};
  let expectedKeys = 0;
  for (const mod of MODULES) {
    const file = path.join(localesDir, 'en', `${mod}.json`);
    enModules[mod] = JSON.parse(fs.readFileSync(file, 'utf8'));
    expectedKeys += Object.keys(enModules[mod]).length;
  }

  const coverage = [];
  for (const lang of LANGUAGES) {
    const modules = {};
    let totalKeys = 0;
    for (const mod of MODULES) {
      const file = path.join(localesDir, lang.code, `${mod}.json`);
      if (!fs.existsSync(file)) {
        throw new Error(`Missing translation file: ${file}`);
      }
      const data = JSON.parse(fs.readFileSync(file, 'utf8'));
      const enKeys = Object.keys(enModules[mod]);
      const trKeys = Object.keys(data);
      const missing = enKeys.filter((k) => !(k in data));
      const extra = trKeys.filter((k) => !(k in enModules[mod]));
      if (missing.length || extra.length) {
        throw new Error(
          `[${lang.code}/${mod}] key mismatch: missing=[${missing.join(',')}], extra=[${extra.join(',')}]`,
        );
      }
      for (const k of enKeys) {
        const val = data[k];
        if (typeof val !== 'string' || !val.trim()) {
          throw new Error(`[${lang.code}/${mod}.${k}] empty or invalid translation`);
        }
        const enPh = extractPlaceholders(enModules[mod][k]);
        const trPh = extractPlaceholders(val);
        if (JSON.stringify(enPh) !== JSON.stringify(trPh)) {
          throw new Error(
            `[${lang.code}/${mod}.${k}] placeholder mismatch: expected [${enPh.join(',')}], got [${trPh.join(',')}]`,
          );
        }
        totalKeys += 1;
      }
      modules[mod] = data;
    }

    const bundle = {
      code: lang.code,
      name: lang.name,
      nativeName: lang.nativeName,
      rtl: lang.rtl,
      modules,
    };
    fs.writeFileSync(
      path.join(bundlesDir, `${lang.code}.bundle.json`),
      `${JSON.stringify(bundle)}\n`,
      'utf8',
    );
    coverage.push({ code: lang.code, name: lang.name, nativeName: lang.nativeName, keys: totalKeys });
  }

  const manifest = {
    version: '1.0.0',
    totalLanguages: LANGUAGES.length,
    totalModules: MODULES.length,
    keysPerLanguage: expectedKeys,
    modules: MODULES,
    languages: LANGUAGES,
  };
  fs.writeFileSync(
    path.join(localesDir, 'manifest.json'),
    `${JSON.stringify(manifest, null, 2)}\n`,
    'utf8',
  );
  console.log(
    `[i18n] Validated & bundled ${LANGUAGES.length} languages x ${MODULES.length} modules (${expectedKeys} keys/lang = ${expectedKeys * LANGUAGES.length} entries).`,
  );
}

buildBundles();
