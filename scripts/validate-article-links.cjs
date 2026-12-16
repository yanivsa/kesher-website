const { JSDOM } = require('jsdom');
const { STATIC_ROUTES } = require('./content-policy.cjs');

const ORIGIN = 'https://kesher.saharoni.com';

const normalizePath = (pathname) => pathname.replace(/\/+$/, '') || '/';
const isAssetPath = (pathname) => /^\/(?:images|downloads|guides|assets|videos|audio)\//.test(pathname);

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
  const validRoutes = new Set([
    ...STATIC_ROUTES.map(normalizePath),
    ...posts.map((post) => '/blog/' + post.id),
  ]);
  const redirects = parseArticleRedirects(redirectText);
  const errors = [];

  const checkInternalHref = (postId, href, fieldLabel) => {
    let url;
    try {
      url = new URL(href, ORIGIN + '/blog/' + postId);
    } catch {
      if (href.startsWith('/')) errors.push(`${postId}: malformed ${fieldLabel} ${href}`);
      return;
    }
    if (url.origin !== ORIGIN) return;
    let pathname = normalizePath(url.pathname);
    if (isAssetPath(pathname)) return;
    const visited = new Set();
    while (redirects.has(pathname) && !visited.has(pathname)) {
      visited.add(pathname);
      pathname = redirects.get(pathname);
    }
    if (pathname === null || visited.has(pathname) || !validRoutes.has(pathname)) {
      errors.push(`${postId}: invalid ${fieldLabel} ${href}`);
    }
  };

  for (const post of posts) {
    const fragment = JSDOM.fragment(post.content);
    for (const anchor of fragment.querySelectorAll('a[href]')) {
      const href = anchor.getAttribute('href').trim();
      checkInternalHref(post.id, href, 'article href');
    }
    if (typeof post.serviceUrl === 'string' && post.serviceUrl.trim()) {
      checkInternalHref(post.id, post.serviceUrl.trim(), 'serviceUrl');
    }
    // Related cards use canonical IDs, not redirect aliases.
    for (const id of post.relatedPostIds || []) {
      if (!ids.has(id)) errors.push(post.id + ': invalid relatedPostId ' + id);
    }
  }
  return errors;
}

module.exports = { validateArticleLinks };
