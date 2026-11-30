const { JSDOM } = require('jsdom');

const ORIGIN = 'https://kesher.saharoni.com';

const normalizePath = (pathname) => pathname.replace(/\/+$/, '') || '/';
const isArticlePath = (pathname) => pathname.startsWith('/blog/') &&
  !pathname.startsWith('/blog/category/');

function parseArticleRedirects(text) {
  const redirects = new Map();
  for (const line of text.split(/\r?\n/)) {
    const [from, to, status] = line.trim().split(/\s+/);
    if (!from || !to || !/^(301|302|303|307|308)$/.test(status || '') ||
        !from.startsWith('/') || /[*:?#]/.test(from)) continue;
    try {
      const target = new URL(to, ORIGIN);
      // The SPA fallback (200) is not a redirect or proof of an article.
      redirects.set(normalizePath(from), target.origin === ORIGIN ?
        normalizePath(target.pathname) : null);
    } catch {
      redirects.set(normalizePath(from), null);
    }
  }
  return redirects;
}

function validateArticleLinks(posts, redirectText = '') {
  const ids = new Set(posts.map((post) => post.id));
  const routes = new Set(posts.map((post) => '/blog/' + post.id));
  const redirects = parseArticleRedirects(redirectText);
  const errors = [];
  for (const post of posts) {
    const source = ORIGIN + '/blog/' + post.id;
    const fragment = JSDOM.fragment(post.content);
    for (const anchor of fragment.querySelectorAll('a[href]')) {
      const href = anchor.getAttribute('href').trim();
      let url;
      try {
        url = new URL(href, source);
      } catch {
        if (/\/blog\//i.test(href)) errors.push(post.id + ': malformed article href ' + href);
        continue;
      }
      if (url.origin !== ORIGIN) continue;
      let pathname = normalizePath(url.pathname);
      if (!isArticlePath(pathname)) continue;
      const visited = new Set();
      while (redirects.has(pathname) && !visited.has(pathname)) {
        visited.add(pathname);
        pathname = redirects.get(pathname);
      }
      if (pathname === null || visited.has(pathname) || !routes.has(pathname)) {
        errors.push(post.id + ': invalid article href ' + href);
      }
    }
    // Related cards use canonical IDs, not redirect aliases.
    for (const id of post.relatedPostIds || []) {
      if (!ids.has(id)) errors.push(post.id + ': invalid relatedPostId ' + id);
    }
  }
  return errors;
}

module.exports = { validateArticleLinks };
