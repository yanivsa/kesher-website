const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..');
const FAQS_FILE = path.join(ROOT, 'src/data/faqs.ts');

let cachedFaqs = null;

function loadFaqs() {
  if (cachedFaqs) return cachedFaqs;

  const source = fs.readFileSync(FAQS_FILE, 'utf8');
  const startMatch = /const\s+faqs(?:\s*:\s*[^=]+)?\s*=\s*/.exec(source);
  if (!startMatch) {
    throw new Error(`Could not locate faqs array in ${FAQS_FILE}`);
  }
  const body = source
    .slice(startMatch.index + startMatch[0].length)
    .replace(/\bexport\s+default\s+faqs\s*;?\s*$/, '')
    .trim()
    .replace(/;\s*$/, '');

  const exported = vm.runInNewContext(`(${body})`, {}, { filename: FAQS_FILE });
  if (!Array.isArray(exported) || exported.length === 0) {
    throw new Error(`Failed to load FAQs from ${FAQS_FILE}`);
  }
  cachedFaqs = exported;
  return cachedFaqs;
}

function getFaqRoutes() {
  return loadFaqs()
    .filter((item) => item && typeof item.slug === 'string' && item.slug.trim().length > 0)
    .map((item) => `/faq/${item.slug.trim()}`);
}

module.exports = { loadFaqs, getFaqRoutes };
