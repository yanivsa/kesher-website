const path = require('path');
const { getFaqRoutes } = require('./load-faqs.cjs');
const { publishedPrintableRoutes } = require('./printables-release.cjs');

const ROOT = path.resolve(__dirname, '..');
const FAQ_ROUTES = getFaqRoutes();
const STATIC_ROUTES = [
  '/', '/tools', '/tools/conflict-cycle', '/tools/emotional-regulation', '/tools/family-connections', '/tools/couple-balance', '/tools/change-journey', '/about', '/now', '/friends', '/links', '/lectures', '/contact', '/contact/parenting-coordination', '/appointment',
  '/services', '/services/couples', '/services/parenting', '/services/mediation', '/services/parenting-coordination', '/services/gifted-parenting',
  '/services/aliyah-families', '/services/couples-aliyah-relocation', '/services/premarital-first-year',
  '/services/family-financial-guidance', '/blog/category/family-finances', '/financial-guidance-couples', '/family-budget-guidance',
  '/services/late-singleness', '/services/finding-relationship', '/blog', '/blog/category/parenting-coordination', '/faq',
  ...FAQ_ROUTES,
  ...publishedPrintableRoutes,
  '/couples-counseling-ashdod', '/parenting-guidance-ashdod', '/couples-mediation-ashdod',
  '/couples-crisis-ashdod', '/parenting-adhd-ashdod', '/couples-counseling-gan-yavne',
  '/couples-counseling-after-infidelity', '/parenting-guidance-divorce',
  '/parenting-guidance-early-childhood', '/couples-adhd', '/couples-second-chapter',
  '/services/couples/crisis', '/services/couples/before-separation', '/thank-you-booked',
  '/thank-you-contact', '/accessibility', '/privacy', '/terms',
];

const stripHtml = (html) => html.replace(/<[^>]+>/g, ' ');
const wordCount = (html) => stripHtml(html).trim().split(/\s+/).filter(Boolean).length;
const headingCount = (html) => (html.match(/<h3/g) || []).length;
const isPublishable = (post) => wordCount(post.content) >= 500 && headingCount(post.content) >= 5;
const blogRoute = (post) => `/blog/${post.id}`;

module.exports = { ROOT, FAQ_ROUTES, STATIC_ROUTES, stripHtml, wordCount, headingCount, isPublishable, blogRoute };
