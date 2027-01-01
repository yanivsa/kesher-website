const fs = require('fs');
const path = require('path');

const HOST = 'kesher.saharoni.com';
const SITE_ORIGIN = `https://${HOST}`;
const INDEXNOW_KEY = 'f9573b5be8374083be8f8fd0180e33b7';
const KEY_FILE_NAME = `${INDEXNOW_KEY}.txt`;
const KEY_FILE_PATH = path.resolve(__dirname, '..', 'public', KEY_FILE_NAME);
const POST_SUMMARIES_PATH = path.resolve(__dirname, '..', 'src', 'data', 'postSummaries.json');
const INDEXNOW_ENDPOINT = 'https://api.indexnow.org/indexnow';
const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

const DEFAULT_PRIORITY_PATHS = [
  '/services/parenting',
  '/parenting-guidance-ashdod',
  '/parenting-adhd-ashdod',
  '/parenting-guidance-early-childhood',
  '/services/couples',
  '/couples-counseling-ashdod',
  '/services/mediation',
  '/couples-mediation-ashdod',
  '/blog/potty-training-toddlers',
  '/blog/potty-training-age-4',
  '/blog/potty-training-age-3-problems',
  '/blog/nighttime-potty-training',
  '/blog/potty-training-regression',
  '/blog/stool-withholding-potty-training',
  '/blog/poop-only-in-diaper',
  '/blog/child-poops-in-pants',
  '/blog/potty-training-constipation',
  '/blog/teen-parental-authority-psychological-reactance',
];

const normalizeUrl = (value) => {
  if (/^https?:\/\//i.test(value)) {
    const parsed = new URL(value);
    if (parsed.hostname !== HOST) {
      throw new Error(`Refusing to submit off-host URL: ${value}`);
    }
    return parsed.toString();
  }
  const cleanPath = value.startsWith('/') ? value : `/${value}`;
  return `${SITE_ORIGIN}${cleanPath}`;
};

const getIsraelDateString = (now = new Date()) => {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Jerusalem',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(now);
  const year = parts.find((p) => p.type === 'year')?.value;
  const month = parts.find((p) => p.type === 'month')?.value;
  const day = parts.find((p) => p.type === 'day')?.value;
  return `${year}-${month}-${day}`;
};

const selectRecentPublishedUrls = (posts, options = {}) => {
  const limit = options.limit ?? 5;
  const today = options.today || getIsraelDateString();
  const includeBlogHub = options.includeBlogHub !== false;

  if (!Number.isInteger(limit) || limit <= 0) {
    throw new Error(`Invalid recent posts limit: ${limit}`);
  }
  if (!ISO_DATE_RE.test(today)) {
    throw new Error(`Invalid today date (expected YYYY-MM-DD): ${today}`);
  }

  const eligible = (Array.isArray(posts) ? posts : [])
    .filter((post) => {
      if (!post || typeof post !== 'object') return false;
      const slug = typeof post.id === 'string' && post.id.trim()
        ? post.id.trim()
        : (typeof post.slug === 'string' ? post.slug.trim() : '');
      const date = typeof post.date === 'string' ? post.date.trim() : '';
      return Boolean(slug) && ISO_DATE_RE.test(date) && date <= today;
    })
    .sort((a, b) => String(b.date).localeCompare(String(a.date)))
    .slice(0, limit);

  const paths = eligible.map((post) => `/blog/${(post.id || post.slug).trim()}`);
  if (includeBlogHub && paths.length > 0) {
    paths.push('/blog');
  }
  return [...new Set(paths.map(normalizeUrl))];
};

const parseCliArgs = (argv) => {
  let dryRun = false;
  let recentPosts = null;
  let today = null;
  let receiptOut = null;
  const targets = [];

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--dry-run') {
      dryRun = true;
    } else if (arg === '--recent-posts') {
      const next = argv[i + 1];
      if (next && !next.startsWith('--') && /^\d+$/.test(next)) {
        recentPosts = Number.parseInt(next, 10);
        i += 1;
      } else {
        recentPosts = 5;
      }
    } else if (arg.startsWith('--recent-posts=')) {
      const raw = arg.slice('--recent-posts='.length);
      if (!/^\d+$/.test(raw)) {
        throw new Error(`Invalid --recent-posts value: ${raw}`);
      }
      recentPosts = Number.parseInt(raw, 10);
    } else if (arg.startsWith('--today=')) {
      today = arg.slice('--today='.length);
      if (!ISO_DATE_RE.test(today)) {
        throw new Error(`Invalid --today value (expected YYYY-MM-DD): ${today}`);
      }
    } else if (arg.startsWith('--receipt-out=')) {
      receiptOut = arg.slice('--receipt-out='.length).trim();
      if (!receiptOut) {
        throw new Error('Missing path for --receipt-out');
      }
    } else if (arg === '--receipt-out') {
      const next = argv[i + 1];
      if (!next || next.startsWith('--')) {
        throw new Error('Missing path for --receipt-out');
      }
      receiptOut = next.trim();
      i += 1;
    } else {
      targets.push(arg);
    }
  }

  if (recentPosts !== null && (!Number.isInteger(recentPosts) || recentPosts <= 0)) {
    throw new Error(`Invalid --recent-posts value: ${recentPosts}`);
  }

  return { dryRun, recentPosts, today, receiptOut, targets };
};

const buildReceipt = ({
  status,
  ok,
  dryRun,
  urlList,
  keyLocation = `${SITE_ORIGIN}/${KEY_FILE_NAME}`,
  endpoint = INDEXNOW_ENDPOINT,
  submittedAt = new Date().toISOString(),
}) => ({
  host: HOST,
  endpoint,
  keyLocation,
  submittedAt,
  dryRun: Boolean(dryRun),
  ok: Boolean(ok),
  httpStatus: status,
  urlCount: urlList.length,
  urlList: [...urlList],
  indexingGuaranteed: false,
});

async function main() {
  const { dryRun, recentPosts, today, receiptOut, targets } = parseCliArgs(process.argv.slice(2));

  if (!fs.existsSync(KEY_FILE_PATH)) {
    throw new Error(`Missing IndexNow key file at ${KEY_FILE_PATH}`);
  }
  const fileKey = fs.readFileSync(KEY_FILE_PATH, 'utf8').trim();
  if (fileKey !== INDEXNOW_KEY) {
    throw new Error(`IndexNow key mismatch in ${KEY_FILE_PATH}`);
  }

  let recentUrls = [];
  if (recentPosts !== null) {
    const summaries = JSON.parse(fs.readFileSync(POST_SUMMARIES_PATH, 'utf8'));
    recentUrls = selectRecentPublishedUrls(summaries, {
      limit: recentPosts,
      today: today || getIsraelDateString(),
    });
  }

  const explicitUrls = targets.map(normalizeUrl);
  const urlList = [...new Set(
    recentUrls.length || explicitUrls.length
      ? [...explicitUrls, ...recentUrls]
      : DEFAULT_PRIORITY_PATHS.map(normalizeUrl),
  )];

  const payload = {
    host: HOST,
    key: INDEXNOW_KEY,
    keyLocation: `${SITE_ORIGIN}/${KEY_FILE_NAME}`,
    urlList,
  };

  if (dryRun) {
    const receipt = buildReceipt({ status: null, ok: true, dryRun: true, urlList });
    if (receiptOut) {
      fs.writeFileSync(receiptOut, `${JSON.stringify(receipt, null, 2)}\n`, 'utf8');
    }
    console.log(JSON.stringify(payload, null, 2));
    return;
  }

  const response = await fetch(INDEXNOW_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(payload),
  });

  const bodyText = await response.text();
  const receipt = buildReceipt({
    status: response.status,
    ok: response.ok,
    dryRun: false,
    urlList,
  });
  if (receiptOut) {
    fs.writeFileSync(receiptOut, `${JSON.stringify(receipt, null, 2)}\n`, 'utf8');
  }

  if (!response.ok) {
    throw new Error(`IndexNow submission failed (${response.status}): ${bodyText || response.statusText}`);
  }

  console.log(`IndexNow accepted ${urlList.length} URLs (HTTP ${response.status}).`);
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error.message || error);
    process.exit(1);
  });
}

module.exports = {
  DEFAULT_PRIORITY_PATHS,
  INDEXNOW_KEY,
  buildReceipt,
  getIsraelDateString,
  normalizeUrl,
  parseCliArgs,
  selectRecentPublishedUrls,
};
