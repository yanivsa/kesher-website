const fs = require('fs');
const path = require('path');
const vm = require('vm');
const ts = require('typescript');

const ROOT = path.resolve(__dirname, '..');
const FAQS_FILE = path.join(ROOT, 'src/data/faqs.ts');

let cachedFaqs = null;

function loadFaqs() {
  if (cachedFaqs) return cachedFaqs;

  const source = fs.readFileSync(FAQS_FILE, 'utf8');
  const transpiled = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2020,
    },
    fileName: FAQS_FILE,
  }).outputText;

  const sandbox = {
    module: { exports: {} },
    exports: {},
    require,
  };
  sandbox.exports = sandbox.module.exports;

  vm.runInNewContext(transpiled, sandbox, { filename: FAQS_FILE });
  const exported = sandbox.module.exports.default || sandbox.module.exports.faqs || [];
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
