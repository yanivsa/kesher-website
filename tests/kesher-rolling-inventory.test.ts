import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const ROOT = resolve(process.cwd());
const SCRIPT_PATH = join(ROOT, 'scripts', 'kesher_rolling_inventory.py');
const INVENTORY_PATH = join(ROOT, 'docs', 'kesher-editorial-review-inventory-2026-12-30.json');

interface ReadinessReport {
  mode: string;
  schema: string;
  timezone: string;
  as_of: string;
  window_start: string;
  window_end: string;
  counts: {
    total_rows: number;
    published_verified_triad: number;
    professional_review_hold: number;
    review_required: number;
    approved_ready: number;
    other_states: number;
  };
  readiness: {
    consecutive_planned_days: number;
    consecutive_validated_days: number;
    planned_slots_in_window: number;
    missing_window_dates: string[];
    reserve_candidates_pool: number;
    validated_reserve_candidates: number;
    flagged_non_hold_candidates: number;
    planned_low_water_alert: boolean;
    low_water_alert: boolean;
    alert_reasons: string[];
  };
  window_slots: Array<{
    date: string;
    assigned: boolean;
    slug: string | null;
    state: string | null;
    structurally_clean: boolean;
    validated_ready: boolean;
    release_authorized: boolean;
  }>;
  reserve_slugs: string[];
  validated_reserve_slugs: string[];
}

function runReadiness(args: string[]): ReadinessReport {
  const stdout = execFileSync('python3', [SCRIPT_PATH, '--editorial-readiness', ...args], {
    cwd: ROOT,
    encoding: 'utf-8',
  });
  return JSON.parse(stdout) as ReadinessReport;
}

describe('kesher_rolling_inventory read-only editorial readiness (#1756)', () => {
  it('passes built-in Python self-test without network calls', () => {
    const out = execFileSync('python3', [SCRIPT_PATH, '--self-test'], {
      cwd: ROOT,
      encoding: 'utf-8',
    });
    expect(out.trim()).toBe('inventory self-test passed');
  });

  it('produces an honest read-only 14-day readiness report for the 60-row editorial inventory', () => {
    const report = runReadiness(['--inventory', INVENTORY_PATH, '--as-of', '2027-01-01']);

    expect(report.mode).toBe('read_only_no_publication_authority');
    expect(report.schema).toBe('kesher-editorial-readiness-report-v1');
    expect(report.timezone).toBe('Asia/Jerusalem');
    expect(report.window_start).toBe('2027-01-02');
    expect(report.window_end).toBe('2027-01-15');
    expect(report.counts.total_rows).toBe(60);
    expect(report.counts.published_verified_triad).toBeGreaterThanOrEqual(2);
    expect(report.counts.professional_review_hold).toBeGreaterThanOrEqual(1);
    expect(report.window_slots).toHaveLength(14);
    expect(report.window_slots.every((slot) => slot.release_authorized === false)).toBe(true);
    expect(report.readiness.consecutive_planned_days).toBeGreaterThanOrEqual(12);
    expect(report.readiness.reserve_candidates_pool).toBeGreaterThanOrEqual(7);
    expect(report.readiness.consecutive_validated_days).toBe(0);
    expect(report.readiness.low_water_alert).toBe(true);
  });

  it('clears low_water_alert when 14 validated slots and 7 validated reserves exist and excludes holds', () => {
    const dir = mkdtempSync(join(tmpdir(), 'kesher-inv-'));
    try {
      const rows = [];
      for (let i = 1; i <= 14; i += 1) {
        const day = String(i + 1).padStart(2, '0');
        rows.push({
          slug: `validated-slot-day-${day}`,
          state: 'approved_ready',
          proposed_pilot_date: `2027-01-${day}`,
          blockers: [],
          structural_preflight: { flags: [] },
          missing_from_main_sitemap: [],
        });
      }
      for (let i = 1; i <= 7; i += 1) {
        rows.push({
          slug: `validated-reserve-item-${i}`,
          state: 'approved_ready',
          proposed_pilot_date: null,
          blockers: [],
          structural_preflight: { flags: [] },
          missing_from_main_sitemap: [],
        });
      }
      rows.push({
        slug: 'held-clinical-draft-one',
        state: 'professional_review_hold',
        proposed_pilot_date: null,
        blockers: ['clinical_review'],
        structural_preflight: { flags: [] },
        missing_from_main_sitemap: [],
      });

      const invPath = join(dir, 'inventory.json');
      writeFileSync(
        invPath,
        JSON.stringify({ schema: 'kesher-editorial-review-inventory-v1', rows }),
        'utf-8',
      );

      const report = runReadiness(['--inventory', invPath, '--as-of', '2027-01-01']);
      expect(report.readiness.consecutive_validated_days).toBe(14);
      expect(report.readiness.validated_reserve_candidates).toBe(7);
      expect(report.readiness.missing_window_dates).toEqual([]);
      expect(report.readiness.low_water_alert).toBe(false);
      expect(report.readiness.planned_low_water_alert).toBe(false);
      expect(report.readiness.alert_reasons).toEqual([]);
      expect(report.reserve_slugs).not.toContain('held-clinical-draft-one');
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });

  it('fails closed on duplicate slugs or duplicate proposed_pilot_date values', () => {
    const dir = mkdtempSync(join(tmpdir(), 'kesher-inv-dup-'));
    try {
      const invPath = join(dir, 'dup-date.json');
      writeFileSync(
        invPath,
        JSON.stringify({
          schema: 'kesher-editorial-review-inventory-v1',
          rows: [
            {
              slug: 'first-article-slug',
              state: 'review_required',
              proposed_pilot_date: '2027-01-02',
              blockers: [],
              structural_preflight: { flags: [] },
              missing_from_main_sitemap: [],
            },
            {
              slug: 'second-article-slug',
              state: 'review_required',
              proposed_pilot_date: '2027-01-02',
              blockers: [],
              structural_preflight: { flags: [] },
              missing_from_main_sitemap: [],
            },
          ],
        }),
        'utf-8',
      );

      expect(() =>
        runReadiness(['--inventory', invPath, '--as-of', '2027-01-01']),
      ).toThrow();
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});
