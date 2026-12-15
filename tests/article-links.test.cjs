const assert = require('node:assert/strict');
const { validateArticleLinks } = require('../scripts/validate-article-links.cjs');

const published = [
  { id: 'target', content: '<p>Target</p>' },
  { id: 'source', content: '<p>Source</p>' },
];
const redirects = '/blog/old /blog/target 301\n/blog/loop /blog/loop 302\n/* /index.html 200\n';

const check = (content, relatedPostIds = []) =>
  validateArticleLinks([published[0], { ...published[1], content, relatedPostIds }], redirects);

assert.deepEqual(check('<p>No links</p>'), []);
assert.deepEqual(check('<a href="/blog/target">valid</a><a href="https://kesher.saharoni.com/blog/target?x=1#part">absolute</a><a href="./target">relative</a><a href="/blog/old">redirect</a>', ['target']), []);
assert.deepEqual(check('<a href="/services/parenting">service</a><a href="/blog/category/family-finances">category</a><a href="https://example.com/blog/missing">external</a>'), []);
assert.equal(check('<a href="/services/parents">broken service</a>').length, 1);
assert.equal(check('<a href="/blog/missing">broken</a>').length, 1);
assert.equal(check('<a href="/blog/loop">loop</a>').length, 1);
assert.equal(check('<a href="/blog/draft">unpublished</a>').length, 1);
assert.equal(check('', ['missing', 'old']).length, 2);
assert.equal(check('<a data-href="/blog/missing" href="/blog/target">valid</a>').length, 0);
assert.equal(check('<a href="/blog/target/">valid trailing slash</a>').length, 0);
console.log('Article link validator fixture tests passed.');
