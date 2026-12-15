const LEGACY_HOST = 'shira.saharoni.com';
const PRIMARY_ORIGIN = 'https://kesher.saharoni.com';

const LEGACY_POST_PATH = /^\/\d{4}\/\d{2}\//;
const LEGACY_PAGE_TARGETS: Record<string, string> = {
  '/p/about.html': '/about',
  '/p/contact.html': '/contact',
};

export const legacyRedirectTarget = (requestUrl: string) => {
  const url = new URL(requestUrl);
  if (url.hostname !== LEGACY_HOST) return null;

  const destinationPath =
    LEGACY_POST_PATH.test(url.pathname) || url.pathname.startsWith('/search')
      ? '/blog'
      : LEGACY_PAGE_TARGETS[url.pathname] || url.pathname;

  return `${PRIMARY_ORIGIN}${destinationPath}${url.search}`;
};

const CANONICAL_PATH_TARGETS: Record<string, string> = {
  '/b': '',
  '/b/': '',
  '/beta': '',
  '/beta/': '',
  '/beta2': '',
  '/beta2/': '',
  '/beta3': '',
  '/beta3/': '',
  '/services/singles-guidance': '/services/late-singleness',
  '/services/singles-guidance/': '/services/late-singleness',
  '/services/parents': '/services/parenting',
  '/services/parents/': '/services/parenting',
  '/services/couples/ashdod': '/couples-counseling-ashdod',
  '/services/couples/ashdod/': '/couples-counseling-ashdod',
  '/blog/child-starting-school-high': '/blog/child-starting-school-high-cognition',
  '/blog/child-starting-school-high/': '/blog/child-starting-school-high-cognition',
};

export const canonicalRedirectTarget = (requestUrl: string) => {
  const url = new URL(requestUrl);
  if (url.hostname !== 'kesher.saharoni.com') return null;

  // The specialty inquiry must be safe before client hydration, including legacy links.
  if ((url.pathname === '/contact' || url.pathname === '/contact/')
      && url.searchParams.get('service') === 'parenting_coordination') {
    url.searchParams.delete('service');
    return `${PRIMARY_ORIGIN}/contact/parenting-coordination${url.search}`;
  }

  const destinationPath = CANONICAL_PATH_TARGETS[url.pathname];
  if (destinationPath === undefined) return null;

  return `${PRIMARY_ORIGIN}${destinationPath}${url.search}`;
};

export const onRequest: PagesFunction = async (context) => {
  const redirectTarget =
    canonicalRedirectTarget(context.request.url)
    || legacyRedirectTarget(context.request.url);
  if (redirectTarget) {
    return Response.redirect(redirectTarget, 301);
  }

  return context.next();
};
