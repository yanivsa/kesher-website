import { describe, expect, it } from 'vitest';
import videos from '../src/data/articleVideos.json';
import verified from '../src/data/verifiedArticleVideoMetadata.json';
import posts from '../src/data/postSummaries.json';
import { getVerifiedArticleVideoSchema } from '../src/lib/verifiedArticleVideoSchema';
import { PROFESSIONAL_IDENTITY } from '../src/constants/professionalIdentity';
import { SERVICE_FACTS } from '../src/data/serviceFacts';
import { getArticleNextStep } from '../src/lib/articleNextStep';

describe('GEO verified video and service identity', () => {
  it('only emits schema for verified public video IDs attached to published routes', () => {
    const publicIds = new Set(posts.map(p => p.id));
    const map = videos as Record<string, { youtubeId?: string }>;
    for (const [slug, v] of Object.entries(verified)) {
      expect(publicIds.has(slug), slug).toBe(true);
      expect(map[slug]?.youtubeId).toBe(v.youtubeId);
      expect(v.thumbnailUrl).toBe('https://i.ytimg.com/vi/' + v.youtubeId + '/hqdefault.jpg');
      expect(Number.isFinite(Date.parse(v.uploadDate))).toBe(true);
      expect(v.duration).toMatch(/^PT(?:\d+H)?(?:\d+M)?(?:\d+S)?$/);
      const schema = getVerifiedArticleVideoSchema(slug, map[slug]?.youtubeId, verified);
      expect(schema?.['@type']).toBe('VideoObject');
      expect(schema?.embedUrl).toContain(v.youtubeId);
      expect(getVerifiedArticleVideoSchema(slug, 'abcdefghijk', verified)).toBeNull();
    }
    expect(getVerifiedArticleVideoSchema('unknown', 'abcdefghijk', verified)).toBeNull();
  });

  it('keeps business telephone and public price consistent', () => {
    expect(PROFESSIONAL_IDENTITY.telephone).toBe('+972502763802');
    expect(SERVICE_FACTS.standardPriceAmount).toBe(500);
    expect(SERVICE_FACTS.standardCurrency).toBe('ILS');
    expect(SERVICE_FACTS.standardSummaryLine).toContain('500 ₪ כולל מע״מ');
    expect(SERVICE_FACTS.standardSummaryLine).toContain('50 דקות');
  });

  it('offers relevant next steps for four AI landing articles', () => {
    for (const slug of ['20-second-hug-relationship-stress', 'roommates-syndrome-emotional-distance-marriage', 'marriage-hack-7-minutes', 'gifted-test-first-emotional-preparation-parents']) {
      const post = posts.find(p => p.id === slug);
      expect(post, slug).toBeDefined();
      const step = getArticleNextStep({id: slug, title: post!.title, category: post!.category});
      expect(step.primaryLink.to).toBe(slug.startsWith('gifted') ? '/services/gifted-parenting' : '/services/couples');
    }
  });
});
