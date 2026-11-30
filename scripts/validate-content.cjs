const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { ROOT, STATIC_ROUTES, isPublishable, blogRoute, wordCount, headingCount, stripHtml } = require('./content-policy.cjs');
const { loadPosts } = require('./load-posts.cjs');
const { validateArticleLinks } = require('./validate-article-links.cjs');

const posts = loadPosts();
const published = posts.filter(isPublishable);
// The recent catalog is a publication catalog, not a private draft bin.
// A valid deploy must never silently exclude a newly merged entry from routes.
const recentCatalog = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/data/postsRecent.json'), 'utf8'));
const postSummaries = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/data/postSummaries.json'), 'utf8'));
const errors = validateArticleLinks(published, fs.readFileSync(path.join(ROOT, 'public/_redirects'), 'utf8'));
for (const post of recentCatalog) {
  if (!isPublishable(post)) {
    errors.push(`Unpublishable recent article excluded from prerender and sitemap: ${post.id}. Require >=500 words and >=5 h3 headings.`);
  }
}
const ensureUnique = (label, values) => {
  const seen = new Set();
  for (const value of values) {
    if (seen.has(value)) errors.push(`Duplicate ${label}: ${value}`);
    seen.add(value);
  }
};

ensureUnique('post id', posts.map((post) => post.id));
ensureUnique('post title', published.map((post) => post.title));
ensureUnique('post image', published.map((post) => post.image).filter(Boolean));

for (const post of posts) {
  const slug = typeof post.slug === 'string' ? post.slug.trim() : '';
  if (slug && slug !== post.id) {
    errors.push(`Divergent blog slug is not allowed; post id is the canonical route key: ${post.id} -> ${slug}`);
  }
}

const REUSE_COOLDOWN_DAYS = 90;
const MAX_LIFETIME_USES = 3;
const seenImageShas = new Map();
for (const post of posts) {
  if (post.image) {
    const imagePath = path.join(ROOT, 'public', post.image.replace(/^\//, ''));
    if (fs.existsSync(imagePath)) {
      const fileBytes = fs.readFileSync(imagePath);
      const hash = crypto.createHash('sha256').update(fileBytes).digest('hex');
      if (!seenImageShas.has(hash)) {
        seenImageShas.set(hash, []);
      }
      seenImageShas.get(hash).push({ id: post.id, date: post.date });
    }
  }
}

for (const [hash, usages] of seenImageShas.entries()) {
  if (usages.length > 1) {
    if (usages.length > MAX_LIFETIME_USES) {
      errors.push(`Duplicate image content (SHA-256 hash collision ${hash.slice(0, 12)}...) exceeds max ${MAX_LIFETIME_USES} lifetime uses (${usages.length} uses: ${usages.map(u => u.id).join(', ')})`);
      continue;
    }
    const sorted = usages.slice().sort((a, b) => (a.date || '').localeCompare(b.date || ''));
    for (let i = 1; i < sorted.length; i++) {
      const prev = sorted[i - 1];
      const curr = sorted[i];
      if (prev.date && curr.date) {
        const dPrev = new Date(prev.date);
        const dCurr = new Date(curr.date);
        const diffDays = Math.round(Math.abs(dCurr - dPrev) / (1000 * 60 * 60 * 24));
        if (diffDays < REUSE_COOLDOWN_DAYS) {
          errors.push(`Duplicate image content (SHA-256 hash collision ${hash.slice(0, 12)}...) between '${curr.id}' and '${prev.id}' violates ${REUSE_COOLDOWN_DAYS}-day reuse cooldown (${diffDays} days)`);
        }
      } else {
        errors.push(`Duplicate image content (SHA-256 hash collision ${hash.slice(0, 12)}...) between '${curr.id}' and '${prev.id}' missing publication date`);
      }
    }
  }
}

const expectedPostSummaries = published
  .slice()
  .sort((a, b) => (b.date > a.date ? 1 : b.date < a.date ? -1 : 0))
  .map(({ id, title, date, category, subcategory, excerpt, image }) => ({
  id,
  title,
  date,
  category,
  ...(subcategory ? { subcategory } : {}),
  excerpt,
  image,
}));
if (JSON.stringify(postSummaries) !== JSON.stringify(expectedPostSummaries)) {
  errors.push('Post summaries are stale or incomplete; run npm run generate after the final posts.json edit.');
}

function getTodayIso(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Jerusalem',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(now);
}

const UNSUPPORTED_ABSOLUTE_POST_CLAIMS = /(?:(?:מטפלת|פסיכולוגית|פסיכותרפיסטית|עובדת סוציאלית|מאמנת)\s+מוסמכת|הדרך היחידה|טראומות לא נשכחות|פתרון קסם|הבטחה להצלחה|100%\s*הצלחה)/;

function validatePostAbsoluteClaims(content) {
  return !UNSUPPORTED_ABSOLUTE_POST_CLAIMS.test(content);
}

function validatePostDates(post, todayIso = getTodayIso()) {
  const dateErrors = [];
  if (post.updatedAt) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(post.updatedAt)) {
      dateErrors.push(`Invalid updatedAt format (must be YYYY-MM-DD): ${post.id}`);
    } else if (post.updatedAt < post.date) {
      dateErrors.push(`updatedAt (${post.updatedAt}) cannot be earlier than publish date (${post.date}) in post: ${post.id}`);
    } else if (post.updatedAt > todayIso) {
      dateErrors.push(`updatedAt (${post.updatedAt}) cannot be in the future relative to ${todayIso} in post: ${post.id}`);
    }
  }
  return dateErrors;
}

function hasUnsupportedLatinVisibleProse(post) {
  const title = String(post.title ?? '');
  const excerpt = String(post.excerpt ?? '');
  const content = stripHtml(String(post.content ?? ''));
  // Owner-authorized SEO proper noun: only this exact article may begin with
  // literal "GTA 6 ". All remaining title text must be Hebrew (no other
  // Latin), and the excerpt and visible article body stay fully Hebrew.
  const allowedPrefix = post.id === 'gta-6-parental-boundaries'
    && post.slug === post.id
    && title.startsWith('GTA 6 ')
    && /[\u0590-\u05ff]/.test(title.slice('GTA 6 '.length));
  const checkedTitle = allowedPrefix ? title.slice('GTA 6 '.length) : title;
  return /[A-Za-z]/.test(checkedTitle)
    || /[A-Za-z]/.test(excerpt)
    || /[A-Za-z]/.test(content);
}

for (let i = 0; i < published.length; i++) {
  const post = published[i];
  if (post.date > '2026-07-15' && /<h3[^>]*>\s*(סיכום|לסיכום|סיכום וצעדים הבאים|צעדים הבאים)\s*<\/h3>/.test(post.content)) errors.push('Generic final H3 found in post: ' + post.id);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(post.date)) errors.push(`Invalid date: ${post.id}`);
  if (post.image) {
    if (!post.image.startsWith('/images/')) errors.push(`Non-local image: ${post.id}`);
    if (!fs.existsSync(path.join(ROOT, 'public', post.image.replace(/^\//, '')))) errors.push(`Missing image: ${post.id}`);
    if (!post.imageAlt || post.imageAlt.trim().length < 20) errors.push(`Missing or underspecified imageAlt in post: ${post.id}`);
  }
  if (/<script|onerror=|onclick=|javascript:/i.test(post.content)) errors.push(`Unsafe HTML: ${post.id}`);
  if (wordCount(post.content) < 500 || headingCount(post.content) < 5) errors.push(`Thin content: ${post.id}`);
  if (!validatePostAbsoluteClaims(post.content)) errors.push(`Unsupported absolute claim: ${post.id}`);

  const dateErrors = validatePostDates(post);
  errors.push(...dateErrors);

  if (post.evidence) {
    if (!Array.isArray(post.evidence)) {
      errors.push(`post.evidence must be an array: ${post.id}`);
    } else {
      for (const item of post.evidence) {
        if (!item.title || typeof item.title !== 'string' || item.title.trim().length === 0) {
          errors.push(`Evidence item missing title in post: ${post.id}`);
        }
        if (item.url && !/^https?:\/\//.test(item.url)) {
          errors.push(`Malformed evidence URL (must start with https://): ${item.url} in post: ${post.id}`);
        }
      }
    }
  }

  if (post.directAnswer && (typeof post.directAnswer !== 'string' || post.directAnswer.trim().length < 20)) {
    errors.push(`directAnswer must be at least 20 characters in post: ${post.id}`);
  }

  if (post.date > '2026-07-15') {
    if (hasUnsupportedLatinVisibleProse(post)) {
      errors.push(`Latin characters found in visible prose: ${post.id}`);
    }

    const forbiddenPhrases = [
      "גשר מעל התהום", "גשר מחדש מעל התהום", "שריר של שיח", "השריר של שיח זוגי",
      "הפרויקט המשותף הגדול הסתיים", "רעש רגשי גדול", "השקט הפיזי בבית מציף רעש רגשי גדול",
      "עמדה של יצירה משותפת", "מייצר ואקום אדיר", "הזדמנות פז אמיתית ומעשית",
      "הילדים הם הדבק החזק ביותר", "השקט לא חייב להיות אויב", "אזור הנוחות החדש",
      "הסקרנות היא המפתח", "להפסיק לנהל ולהתחיל לחיות", "תוקף רגשי",
      "המערכת תתאזן מעצמה", "הדבר הנכון הוא פשוט", "זירת התגוששות", "שדה מוקשים",
      "חקירות צולבות", "לאבד את שיווי המשקל", "לנווט את התקופה",
      "משפט תגובה קצר וחותך", "משפט קצר וחותך שמעביר את השליטה",
    ];
    const latestArticlePhrases = [
      "זה קורה כמעט לכל מי", "טבעית לחלוטין", "הצעד הראשון להתמודדות", "המלכודת הגדולה ביותר", "הקצב שלכם הוא הקצב שלכם", "אין לוח זמנים אוניברסלי", "מלאים ושלמים יותר",
      "הבנה עמוקה", "חיבור אמיתי", "לנווט את החיים", "מזמינה אתכם לעשות סדר במחשבות",
      "נובעות לרוב משילוב", "הדור הקודם גדל על מסלול חיים מאוד ברור",
      "החריגה ממנו מעוררת אצלם חרדה", "התגובה הטבעית היא", "הכלל החשוב ביותר",
    ];
    const visibleProse = `${post.title}\n${post.excerpt}\n${stripHtml(post.content)}`;
    for (const phrase of forbiddenPhrases) {
      if (visibleProse.includes(phrase)) {
        errors.push(`Forbidden formulaic AI phrase found in new article ${post.id}: "${phrase}"`);
      }
    }
    if (i === 0) {
      for (const phrase of latestArticlePhrases) {
        if (visibleProse.includes(phrase)) {
          errors.push(`Forbidden observed phrase found in latest article ${post.id}: "${phrase}"`);
        }
      }

      const STOP_WORDS = new Set(['couples', 'parenting', 'relationship', 'children', 'child', 'with', 'about', 'how', 'why', 'what', 'when', 'your', 'their']);
      const getWords = (id) => new Set(id.split('-').filter(w => w.length > 3 && !STOP_WORDS.has(w.toLowerCase())));
      const currentWords = getWords(post.id);

      for (let j = i + 1; j < Math.min(i + 31, published.length); j++) {
        const olderPost = published[j];
        const olderWords = getWords(olderPost.id);
        const intersection = [...currentWords].filter(x => olderWords.has(x));

        if (intersection.length >= 2) {
          errors.push(`Topic too similar: '${post.id}' shares specific theme keywords (${intersection.join(', ')}) with recent post '${olderPost.id}'. Please write about a substantially fresh topic.`);
          break;
        }
      }
    }
  }
}

const sitemap = fs.readFileSync(path.join(ROOT, 'public/sitemap.xml'), 'utf8');
const noindexRoutes = new Set([
  '/thank-you-booked',
  '/thank-you-contact',
  '/couples-crisis-ashdod',
  '/couples-counseling-gan-yavne',
  '/financial-guidance-couples',
  '/family-budget-guidance',
  '/contact/parenting-coordination',
]);
const indexableStaticRoutes = STATIC_ROUTES.filter((route) => !noindexRoutes.has(route));
for (const route of [...indexableStaticRoutes, ...published.map(blogRoute)]) {
  const url = `https://kesher.saharoni.com${route === '/' ? '' : route}`;
  if (!sitemap.includes(`<loc>${url}</loc>`)) errors.push(`Missing sitemap URL: ${url}`);
}
for (const post of posts.filter((post) => !isPublishable(post))) {
  if (sitemap.includes(`/blog/${post.id}</loc>`)) errors.push(`Thin post remains indexed: ${post.id}`);
}

const unsupportedClaims = [
  /(מטפלת|פסיכולוגית|פסיכותרפיסטית|עובדת סוציאלית|מאמנת)\s+מוסמכת/,
  /מומחית/,
  /\bGottman\b/i,
  /\bEFT\b/,
  /licensed therapist/i,
  /הסיכויים להצלחה גבוהים יותר/,
  /יעילה יותר מטיפול ישיר/,
  /המנגנון הנוירולוגי של הילד/,
];
const claimFiles = [
  'src/constants/siteConfig.ts',
  'src/pages/Home/Home.tsx',
  'src/pages/About/AboutPage.tsx',
  'src/pages/Services/Couples/CouplesCounseling.tsx',
  'src/pages/Services/Parenting/ParentingGuidance.tsx',
  'src/pages/Services/Mediation/MediationPage.tsx',
  'src/pages/Services/Gifted/GiftedParentingPage.tsx',
  'src/pages/Services/Aliyah/AliyahFamiliesPage.tsx',
  'src/pages/Services/Relocation/CouplesAliyahRelocationPage.tsx',
  'src/pages/Services/Premarital/PremaritalFirstYearPage.tsx',
  'src/pages/Services/Singles/LateSinglenessPage.tsx',
  'src/pages/Services/Singles/FindingRelationshipPage.tsx',
  'src/pages/Landing/CouplesCounselingAshdod/CouplesCounselingAshdodPage.tsx',
  'src/pages/Landing/ParentingGuidanceAshdod/ParentingGuidanceAshdodPage.tsx',
  'src/data/landingPagesConfig.ts',
  'src/data/faqs.ts',
  'public/llms.txt',
];
for (const relative of claimFiles) {
  const content = fs.readFileSync(path.join(ROOT, relative), 'utf8');
  for (const pattern of unsupportedClaims) {
    if (pattern.test(content)) errors.push(`Unsupported claim in ${relative}: ${pattern}`);
  }
}

const compactLandingContent = fs.readFileSync(path.join(ROOT, 'src/data/landingPagesConfig.ts'), 'utf8');
const forbiddenCompactLandingPhrases = [
  'גישה נוחה וחניה',
  'באותה רמת עומק ותשומת לב',
  'עשויים לסייע לכל משפחה',
  'מרחק נסיעה קצר',
  'דקות נסיעה ספורות',
  'שומר על עתיד המשפחה',
  'קליניקה סמוכה',
  'סמוך לגן יבנה',
];
for (const phrase of forbiddenCompactLandingPhrases) {
  if (compactLandingContent.includes(phrase)) {
    errors.push(`Unsupported or unverified Compact Keywords claim: "${phrase}"`);
  }
}

for (const route of noindexRoutes) {
  const url = `https://kesher.saharoni.com${route}`;
  if (sitemap.includes(`<loc>${url}</loc>`)) {
    errors.push(`Noindex route must not appear in sitemap: ${route}`);
  }
}

const llms = fs.readFileSync(path.join(ROOT, 'public/llms.txt'), 'utf8');
const compactIndexableRoutes = [
  '/parenting-adhd-ashdod',
  '/couples-mediation-ashdod',
];
const compactHeldRoutes = [
  '/couples-crisis-ashdod',
  '/couples-counseling-gan-yavne',
];
for (const route of compactIndexableRoutes) {
  const url = `https://kesher.saharoni.com${route}`;
  if (!llms.includes(url)) {
    errors.push(`Indexable Compact Keywords route missing from llms.txt: ${route}`);
  }
}
for (const route of compactHeldRoutes) {
  const url = `https://kesher.saharoni.com${route}`;
  if (llms.includes(url)) {
    errors.push(`Held noindex Compact Keywords route must not be promoted in llms.txt: ${route}`);
  }
}

const compactHierarchyChecks = [
  {
    file: 'src/pages/Landing/ParentingGuidanceAshdod/ParentingGuidanceAshdodPage.tsx',
    link: 'href="/parenting-adhd-ashdod"',
    label: 'parenting Ashdod hub -> ADHD specialist',
  },
  {
    file: 'src/pages/Services/Parenting/ParentingGuidance.tsx',
    link: 'to="/parenting-adhd-ashdod"',
    label: 'parenting service -> ADHD specialist',
  },
  {
    file: 'src/pages/Services/Mediation/MediationPage.tsx',
    link: 'to="/couples-mediation-ashdod"',
    label: 'mediation hub -> couples mediation specialist',
  },
];
for (const check of compactHierarchyChecks) {
  const source = fs.readFileSync(path.join(ROOT, check.file), 'utf8');
  if (!source.includes(check.link)) {
    errors.push(`Missing Compact Keywords hierarchy link (${check.label}) in ${check.file}`);
  }
}

const compactReverseHierarchyChecks = [
  { href: "href: '/parenting-guidance-ashdod'", label: 'ADHD specialist -> parenting hub' },
  { href: "href: '/services/mediation'", label: 'couples mediation specialist -> mediation hub' },
  { href: "href: '/services/couples/crisis'", label: 'held crisis page -> canonical crisis service' },
  { href: "href: '/couples-counseling-ashdod'", label: 'held Gan Yavne page -> Ashdod couples service' },
];
for (const check of compactReverseHierarchyChecks) {
  if (!compactLandingContent.includes(check.href)) {
    errors.push(`Missing Compact Keywords reverse hierarchy link (${check.label})`);
  }
}

if (require.main === module) {
  require('../tests/article-links.test.cjs');
  if (errors.length) {
    console.error(errors.join('\n'));
    process.exit(1);
  }

  console.log(`Validated ${published.length} published posts; ${posts.length - published.length} thin legacy posts remain unindexed.`);
}

module.exports = {
  getTodayIso,
  UNSUPPORTED_ABSOLUTE_POST_CLAIMS,
  validatePostAbsoluteClaims,
  validatePostDates,
  hasUnsupportedLatinVisibleProse,
};
