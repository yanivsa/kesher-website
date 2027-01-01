const fs = require('fs');
const path = require('path');
const { ROOT, FAQ_ROUTES, STATIC_ROUTES, isPublishable, blogRoute } = require('./content-policy.cjs');
const { publishedPrintableRoutes } = require('./printables-release.cjs');
const { loadPosts } = require('./load-posts.cjs');

const legalRoutes = new Set(['/accessibility', '/privacy', '/terms']);
const serviceRoutes = new Set([
  '/parenting-guidance-gan-yavne-shfela', '/highly-sensitive-child-parenting',
  '/services/family-financial-guidance','/blog/category/family-finances',
  '/about','/now','/friends','/links','/lectures','/contact','/appointment','/services','/services/couples','/services/parenting','/services/mediation','/services/parenting-coordination','/services/gifted-parenting','/services/aliyah-families','/services/couples-aliyah-relocation','/services/premarital-first-year','/services/late-singleness','/services/finding-relationship','/couples-counseling-ashdod','/parenting-guidance-ashdod','/couples-mediation-ashdod','/parenting-adhd-ashdod','/services/couples/crisis','/services/couples/before-separation','/faq',
  ...FAQ_ROUTES,
]);
const conversionLandingRoutes = new Set([
  '/couples-counseling-ashdod','/parenting-guidance-ashdod','/couples-mediation-ashdod','/parenting-adhd-ashdod',
  '/couples-counseling-after-infidelity','/parenting-guidance-divorce','/parenting-guidance-early-childhood','/couples-adhd','/couples-second-chapter',
]);
const noindexRoutes = new Set(['/thank-you-booked','/thank-you-contact','/couples-crisis-ashdod','/couples-counseling-gan-yavne','/financial-guidance-couples','/family-budget-guidance','/contact/parenting-coordination']);
const buildSitemap = (posts) => {
  const published = posts.filter(isPublishable);
  const newestPostDate = published.reduce((latest, post) => { const effectiveDate = (post.updatedAt && post.updatedAt > post.date) ? post.updatedAt : post.date; return effectiveDate > latest ? effectiveDate : latest; }, '');
  const staticEntries = [...STATIC_ROUTES, ...publishedPrintableRoutes].filter((route) => !noindexRoutes.has(route)).map((route) => ({ route, lastmod: route === '/blog' ? newestPostDate : '', changefreq: route === '/' || route === '/blog' ? 'weekly' : legalRoutes.has(route) ? 'yearly' : 'monthly', priority: route === '/' ? '1.0' : conversionLandingRoutes.has(route) ? '0.95' : route === '/blog' ? '0.9' : serviceRoutes.has(route) ? '0.8' : '0.3' }));
  const postEntries = published.map((post) => ({ route: blogRoute(post), lastmod: (post.updatedAt && typeof post.updatedAt === 'string' && post.updatedAt.trim()) ? post.updatedAt.trim() : post.date, changefreq: 'monthly', priority: '0.7' }));
  const entries = [...staticEntries, ...postEntries].map(({ route, lastmod, changefreq, priority }) => ['  <url>',`    <loc>https://kesher.saharoni.com${route === '/' ? '' : route}</loc>`,...(lastmod ? [`    <lastmod>${lastmod}</lastmod>`] : []),`    <changefreq>${changefreq}</changefreq>`,`    <priority>${priority}</priority>`,'  </url>'].join('\n')).join('\n');
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${entries}\n</urlset>\n`;
};
if (require.main === module) { const posts = loadPosts(); fs.writeFileSync(path.join(ROOT, 'public/sitemap.xml'), buildSitemap(posts)); }
module.exports = { buildSitemap };
