const fs = require('fs');
const path = require('path');

const HOST = 'kesher.saharoni.com';
const SITE_ORIGIN = `https://${HOST}`;
const INDEXNOW_KEY = 'f9573b5be8374083be8f8fd0180e33b7';
const KEY_FILE_NAME = `${INDEXNOW_KEY}.txt`;
const KEY_FILE_PATH = path.resolve(__dirname, '..', 'public', KEY_FILE_NAME);
const INDEXNOW_ENDPOINT = 'https://api.indexnow.org/indexnow';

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

async function main() {
  const args = process.argv.slice(2);
  const dryRun = args.includes('--dry-run');
  const rawTargets = args.filter((arg) => arg !== '--dry-run');

  if (!fs.existsSync(KEY_FILE_PATH)) {
    throw new Error(`Missing IndexNow key file at ${KEY_FILE_PATH}`);
  }
  const fileKey = fs.readFileSync(KEY_FILE_PATH, 'utf8').trim();
  if (fileKey !== INDEXNOW_KEY) {
    throw new Error(`IndexNow key mismatch in ${KEY_FILE_PATH}`);
  }

  const urlList = [...new Set((rawTargets.length ? rawTargets : DEFAULT_PRIORITY_PATHS).map(normalizeUrl))];
  const payload = {
    host: HOST,
    key: INDEXNOW_KEY,
    keyLocation: `${SITE_ORIGIN}/${KEY_FILE_NAME}`,
    urlList,
  };

  if (dryRun) {
    console.log(JSON.stringify(payload, null, 2));
    return;
  }

  const response = await fetch(INDEXNOW_ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(payload),
  });

  const bodyText = await response.text();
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
  normalizeUrl,
};
