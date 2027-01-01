const path = require('path');
const { getFaqRoutes } = require('./load-faqs.cjs');

const ROOT = path.resolve(__dirname, '..');
const ISRAEL_TIMEZONE = 'Asia/Jerusalem';
const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const FAQ_ROUTES = getFaqRoutes();
const STATIC_ROUTES = [
  '/', '/tools', '/tools/conflict-cycle', '/tools/emotional-regulation', '/tools/family-connections', '/tools/couple-balance', '/tools/change-journey', '/about', '/now', '/friends', '/links', '/lectures', '/contact', '/contact/parenting-coordination', '/appointment',
  '/services', '/services/couples', '/services/parenting', '/services/mediation', '/services/parenting-coordination', '/services/gifted-parenting',
  '/services/aliyah-families', '/services/couples-aliyah-relocation', '/services/premarital-first-year',
  '/services/family-financial-guidance', '/blog/category/family-finances', '/financial-guidance-couples', '/family-budget-guidance',
  '/services/late-singleness', '/services/finding-relationship', '/blog', '/blog/category/parenting-coordination', '/faq',
  ...FAQ_ROUTES,
  '/couples-counseling-ashdod', '/parenting-guidance-ashdod', '/couples-mediation-ashdod',
  '/couples-crisis-ashdod', '/parenting-adhd-ashdod', '/couples-counseling-gan-yavne',
  '/couples-counseling-after-infidelity', '/parenting-guidance-divorce',
  '/parenting-guidance-early-childhood', '/couples-adhd', '/couples-second-chapter',
  '/services/couples/crisis', '/services/couples/before-separation', '/thank-you-booked',
  '/thank-you-contact', '/accessibility', '/privacy', '/terms',
];

const getIsraelTodayIso = (now = new Date()) =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: ISRAEL_TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(now instanceof Date ? now : new Date(now));

const normalizePolicyOptions = (maybeOptions) => {
  if (!maybeOptions || typeof maybeOptions !== 'object' || Array.isArray(maybeOptions)) {
    return {};
  }
  return maybeOptions;
};

const isDraftPost = (post) => {
  if (!post || typeof post !== 'object') return true;
  if (post.draft === true || post.published === false) return true;
  if (typeof post.status === 'string' && post.status.trim().toLowerCase() === 'draft') return true;
  return false;
};

const isFutureDatedPost = (post, maybeOptions) => {
  if (!post || typeof post !== 'object') return false;
  const options = normalizePolicyOptions(maybeOptions);
  const nowDate = options.now instanceof Date ? options.now : (options.now ? new Date(options.now) : new Date());
  const todayIso = (typeof options.today === 'string' && ISO_DATE_RE.test(options.today.trim()))
    ? options.today.trim()
    : getIsraelTodayIso(nowDate);

  if (typeof post.date === 'string') {
    const postDate = post.date.trim();
    if (ISO_DATE_RE.test(postDate) && postDate > todayIso) {
      return true;
    }
  }

  const scheduledRaw = typeof post.scheduledAt === 'string'
    ? post.scheduledAt.trim()
    : (typeof post.scheduled_at === 'string' ? post.scheduled_at.trim() : '');
  if (scheduledRaw) {
    const scheduledMs = Date.parse(scheduledRaw);
    if (Number.isFinite(scheduledMs) && scheduledMs > nowDate.getTime()) {
      return true;
    }
  }

  return false;
};

const stripHtml = (html) => String(html || '').replace(/<[^>]+>/g, ' ');
const wordCount = (html) => stripHtml(html).trim().split(/\s+/).filter(Boolean).length;
const headingCount = (html) => (String(html || '').match(/<h3/g) || []).length;
const isPublishable = (post, maybeOptions) => {
  if (!post || typeof post.content !== 'string') return false;
  if (isDraftPost(post)) return false;
  if (isFutureDatedPost(post, maybeOptions)) return false;
  return wordCount(post.content) >= 500 && headingCount(post.content) >= 5;
};
const blogRoute = (post) => `/blog/${post.id}`;

module.exports = {
  ROOT,
  ISRAEL_TIMEZONE,
  FAQ_ROUTES,
  STATIC_ROUTES,
  getIsraelTodayIso,
  isDraftPost,
  isFutureDatedPost,
  stripHtml,
  wordCount,
  headingCount,
  isPublishable,
  blogRoute,
};
