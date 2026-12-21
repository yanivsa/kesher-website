import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  hasLabAnalyticsConsent,
  trackLabEvent,
  type LabCtaTarget,
  type LabEventName,
  type LabToolSlug,
} from '../src/features/kesher-lab/core/labAnalytics';

let testCounter = 0;

describe('KESHER LAB consent-gated aggregate analytics (#1620)', () => {
  beforeEach(() => {
    testCounter += 1;
    window.history.replaceState({}, '', `/tools/test-${testCounter}`);
    window.localStorage.clear();
    window.sessionStorage.clear();
    window.dataLayer = [];
    window.__kesherMeasurementMode = 'ga4';
    window.gtag = vi.fn();
  });

  it('blocks all lab analytics events when consent is unset or denied', () => {
    expect(hasLabAnalyticsConsent()).toBe(false);
    expect(trackLabEvent('lab_hub_view', 'hub')).toBe(false);
    expect(window.dataLayer).toHaveLength(0);
    expect(window.gtag).not.toHaveBeenCalled();

    window.localStorage.setItem('kesher_consent_v2', 'denied');
    expect(hasLabAnalyticsConsent()).toBe(false);
    expect(trackLabEvent('lab_tool_view', 'conflict-cycle')).toBe(false);
    expect(window.dataLayer).toHaveLength(0);
    expect(window.gtag).not.toHaveBeenCalled();
  });

  it('emits only aggregate metadata when consent is granted', () => {
    window.localStorage.setItem('kesher_consent_v2', 'granted');
    expect(hasLabAnalyticsConsent()).toBe(true);

    expect(trackLabEvent('lab_tool_view', 'conflict-cycle')).toBe(true);
    expect(trackLabEvent('lab_tool_cta_click', 'conflict-cycle', 'contact')).toBe(true);

    expect(window.dataLayer).toHaveLength(2);
    expect(window.dataLayer?.[0]).toMatchObject({
      event: 'lab_tool_view',
      content_type: 'kesher_lab',
      lab_tool: 'conflict-cycle',
    });
    expect(window.dataLayer?.[1]).toMatchObject({
      event: 'lab_tool_cta_click',
      content_type: 'kesher_lab',
      lab_tool: 'conflict-cycle',
      cta_target: 'contact',
    });
  });

  it('rejects unlisted event names, slugs, and CTA targets even with consent', () => {
    window.localStorage.setItem('kesher_consent_v2', 'granted');

    expect(trackLabEvent('free_text_answer' as unknown as LabEventName, 'hub')).toBe(false);
    expect(trackLabEvent('lab_tool_view', 'user-pii@example.com' as unknown as LabToolSlug)).toBe(false);
    expect(
      trackLabEvent('lab_tool_cta_click', 'couple-balance', 'arbitrary-target' as unknown as LabCtaTarget),
    ).toBe(false);
    expect(window.dataLayer).toHaveLength(0);
  });
});
