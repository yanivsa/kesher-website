import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
import { describe, expect, it } from 'vitest';

const require = createRequire(import.meta.url);
const {
  getIsraelTodayIso,
  isDraftPost,
  isFutureDatedPost,
  isPublishable,
} = require('../scripts/content-policy.cjs');

const makeValidContent = () => {
  const words = Array.from({ length: 520 }, (_, i) => `מילה${i}`).join(' ');
  return `<h3>א</h3><h3>ב</h3><h3>ג</h3><h3>ד</h3><h3>ה</h3><p>${words}</p>`;
};

describe('content-policy future-date and draft guard (#1756)', () => {
  it('computes Israel local date across winter (UTC+2) and summer DST (UTC+3) midnight rollovers', () => {
    // Winter IST (UTC+2): 21:59Z is still Jan 1; 22:00Z rolls over to Jan 2
    expect(getIsraelTodayIso(new Date('2027-01-01T21:59:59Z'))).toBe('2027-01-01');
    expect(getIsraelTodayIso(new Date('2027-01-01T22:00:00Z'))).toBe('2027-01-02');

    // Summer IDT (UTC+3): 20:59Z is still Jul 1; 21:00Z rolls over to Jul 2
    expect(getIsraelTodayIso(new Date('2027-07-01T20:59:59Z'))).toBe('2027-07-01');
    expect(getIsraelTodayIso(new Date('2027-07-01T21:00:00Z'))).toBe('2027-07-02');
  });

  it('excludes future-dated posts and future scheduledAt timestamps from public build surfaces', () => {
    const content = makeValidContent();
    const opts = { today: '2027-01-01', now: new Date('2027-01-01T12:00:00+02:00') };

    expect(isFutureDatedPost({ id: 'future-day', date: '2027-01-02', content }, opts)).toBe(true);
    expect(isPublishable({ id: 'future-day', date: '2027-01-02', content }, opts)).toBe(false);

    expect(
      isPublishable(
        { id: 'future-ts', date: '2027-01-01', scheduledAt: '2027-01-01T18:00:00+02:00', content },
        opts,
      ),
    ).toBe(false);

    expect(
      isPublishable(
        { id: 'due-today', date: '2027-01-01', scheduledAt: '2027-01-01T01:00:00+02:00', content },
        opts,
      ),
    ).toBe(true);
  });

  it('excludes explicit drafts regardless of content length or past date', () => {
    const content = makeValidContent();
    const opts = { today: '2027-01-01' };

    expect(isDraftPost({ id: 'd1', date: '2026-12-31', draft: true, content })).toBe(true);
    expect(isPublishable({ id: 'd1', date: '2026-12-31', draft: true, content }, opts)).toBe(false);
    expect(isPublishable({ id: 'd2', date: '2026-12-31', status: 'draft', content }, opts)).toBe(false);
    expect(isPublishable({ id: 'd3', date: '2026-12-31', published: false, content }, opts)).toBe(false);
  });

  it('safely supports Array.prototype.filter(isPublishable) without treating array index as options', () => {
    const content = makeValidContent();
    const posts = [
      { id: 'due-post', date: '2026-12-31', content },
      { id: 'future-post', date: '2099-01-01', content },
      { id: 'draft-post', date: '2026-12-31', draft: true, content },
      { id: 'thin-post', date: '2026-12-31', content: '<h3>א</h3><p>קצר</p>' },
    ];
    const filtered = posts.filter(isPublishable);
    expect(filtered.map((p) => p.id)).toEqual(['due-post']);
  });

  it('confirms no future-dated or draft entries leak into src/data/postSummaries.json', () => {
    const todayIso = getIsraelTodayIso();
    const summariesPath = path.resolve(process.cwd(), 'src/data/postSummaries.json');
    const summaries = JSON.parse(fs.readFileSync(summariesPath, 'utf8'));
    const leaked = summaries.filter(
      (post: { date?: string; draft?: boolean; status?: string }) =>
        isDraftPost(post) || (typeof post.date === 'string' && post.date > todayIso),
    );
    expect(leaked).toEqual([]);
  });
});
