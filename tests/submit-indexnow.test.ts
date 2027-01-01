import { createRequire } from 'node:module';
import { describe, expect, it } from 'vitest';
import summaries from '../src/data/postSummaries.json';

const require = createRequire(import.meta.url);
const {
  INDEXNOW_KEY,
  buildReceipt,
  normalizeUrl,
  parseCliArgs,
  selectRecentPublishedUrls,
} = require('../scripts/submit-indexnow.cjs');

describe('submit-indexnow helper (#1756 Step B)', () => {
  it('normalizes relative paths and rejects off-host URLs', () => {
    expect(normalizeUrl('/blog/children-independent-study-habits')).toBe(
      'https://kesher.saharoni.com/blog/children-independent-study-habits',
    );
    expect(normalizeUrl('blog/example')).toBe('https://kesher.saharoni.com/blog/example');
    expect(() => normalizeUrl('https://evil.example.com/blog/test')).toThrow(/off-host/i);
  });

  it('selects recent published posts and strictly excludes future-dated drafts', () => {
    const sample = [
      { id: 'future-draft-article', date: '2027-01-05' },
      { id: 'today-article', date: '2027-01-01' },
      { id: 'yesterday-article', date: '2026-12-31' },
      { id: 'older-article', date: '2026-12-20' },
      { id: 'invalid-date', date: 'not-a-date' },
    ];

    const urls = selectRecentPublishedUrls(sample, { limit: 2, today: '2027-01-01' });
    expect(urls).toEqual([
      'https://kesher.saharoni.com/blog/today-article',
      'https://kesher.saharoni.com/blog/yesterday-article',
      'https://kesher.saharoni.com/blog',
    ]);
  });

  it('parses CLI flags cleanly and rejects invalid inputs', () => {
    const parsed = parseCliArgs([
      '--dry-run',
      '--recent-posts=3',
      '--today=2027-01-01',
      '--receipt-out=/tmp/indexnow.json',
      '/blog/custom-slug',
    ]);
    expect(parsed).toEqual({
      dryRun: true,
      recentPosts: 3,
      today: '2027-01-01',
      receiptOut: '/tmp/indexnow.json',
      targets: ['/blog/custom-slug'],
    });

    expect(() => parseCliArgs(['--recent-posts=0'])).toThrow(/Invalid --recent-posts/i);
    expect(() => parseCliArgs(['--today=2027/01/01'])).toThrow(/Invalid --today/i);
  });

  it('records truthful HTTP receipts with indexingGuaranteed=false', () => {
    const receipt = buildReceipt({
      status: 200,
      ok: true,
      dryRun: false,
      urlList: ['https://kesher.saharoni.com/blog/children-independent-study-habits'],
      submittedAt: '2027-01-01T11:50:00.000Z',
    });

    expect(receipt).toMatchObject({
      host: 'kesher.saharoni.com',
      keyLocation: `https://kesher.saharoni.com/${INDEXNOW_KEY}.txt`,
      httpStatus: 200,
      ok: true,
      dryRun: false,
      urlCount: 1,
      indexingGuaranteed: false,
    });
  });

  it('resolves valid canonical URLs from real postSummaries.json without future dates', () => {
    const urls = selectRecentPublishedUrls(summaries, { limit: 3, today: '2027-01-01' });
    expect(urls.length).toBe(4);
    expect(urls[urls.length - 1]).toBe('https://kesher.saharoni.com/blog');
    for (const url of urls) {
      expect(url.startsWith('https://kesher.saharoni.com/')).toBe(true);
    }
  });
});
