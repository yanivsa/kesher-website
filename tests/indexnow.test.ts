import fs from 'fs';
import path from 'path';
import { describe, expect, it } from 'vitest';
import { createRequire } from 'module';

const require = createRequire(import.meta.url);
const {
  DEFAULT_PRIORITY_PATHS,
  INDEXNOW_KEY,
  normalizeUrl,
} = require('../scripts/submit-indexnow.cjs') as {
  DEFAULT_PRIORITY_PATHS: string[];
  INDEXNOW_KEY: string;
  normalizeUrl: (value: string) => string;
};

describe('IndexNow submission setup', () => {
  it('hosts the matching IndexNow key file in public/', () => {
    const keyPath = path.resolve(process.cwd(), 'public', `${INDEXNOW_KEY}.txt`);
    expect(fs.existsSync(keyPath)).toBe(true);
    expect(fs.readFileSync(keyPath, 'utf8').trim()).toBe(INDEXNOW_KEY);
  });

  it('normalizes relative and same-host URLs and rejects off-host URLs', () => {
    expect(normalizeUrl('/services/parenting')).toBe('https://kesher.saharoni.com/services/parenting');
    expect(normalizeUrl('services/mediation')).toBe('https://kesher.saharoni.com/services/mediation');
    expect(normalizeUrl('https://kesher.saharoni.com/services/couples')).toBe(
      'https://kesher.saharoni.com/services/couples',
    );
    expect(() => normalizeUrl('https://example.com/services/parenting')).toThrow(/off-host/i);
  });

  it('keeps every default priority path present in public/sitemap.xml', () => {
    const sitemap = fs.readFileSync(path.resolve(process.cwd(), 'public/sitemap.xml'), 'utf8');
    for (const routePath of DEFAULT_PRIORITY_PATHS) {
      const fullUrl = `https://kesher.saharoni.com${routePath}`;
      expect(sitemap).toContain(`<loc>${fullUrl}</loc>`);
    }
  });
});
