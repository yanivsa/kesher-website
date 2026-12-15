import { describe, expect, it } from 'vitest';
import { scenarios, constructiveOption, professionalSources } from './scenarios';
describe('Kesher Lab conflict-cycle content', () => {
  it('contains five distinct scenarios with three different response modes each', () => {
    expect(scenarios).toHaveLength(5);
    expect(new Set(scenarios.map(s => s.id)).size).toBe(5);
    for (const scenario of scenarios) {
      expect(scenario.options).toHaveLength(3);
      expect(new Set(scenario.options.map(o => o.kind)).size).toBe(3);
      expect(constructiveOption(scenario)?.kind).toBe('connect');
      expect(scenario.exercise.trim().length).toBeGreaterThan(0);
      for (const option of scenario.options) expect(option.consequence.trim().length).toBeGreaterThan(0);
    }
  });
  it('includes professional source links', () => {
    expect(professionalSources.length).toBeGreaterThanOrEqual(2);
    for (const source of professionalSources) expect(new URL(source.url).protocol).toBe('https:');
  });
});
