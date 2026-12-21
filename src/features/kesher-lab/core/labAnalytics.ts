import { useEffect } from 'react';
import { pushAnalyticsEvent } from '../../../lib/analytics';
import { publishedTools } from './ToolRegistry';

const CONSENT_STORAGE_KEY = 'kesher_consent_v2';

export type LabToolSlug = (typeof publishedTools)[number]['slug'] | 'hub';
export type LabEventName = 'lab_hub_view' | 'lab_tool_view' | 'lab_tool_cta_click';
export type LabCtaTarget = 'contact' | 'service' | 'blog' | 'tools_hub' | 'tool_card';

const ALLOWED_EVENTS = new Set<string>(['lab_hub_view', 'lab_tool_view', 'lab_tool_cta_click']);
const ALLOWED_SLUGS = new Set<string>(['hub', ...publishedTools.map((tool) => tool.slug)]);
const ALLOWED_CTA_TARGETS = new Set<string>(['contact', 'service', 'blog', 'tools_hub', 'tool_card']);

export const hasLabAnalyticsConsent = (): boolean => {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(CONSENT_STORAGE_KEY) === 'granted';
  } catch {
    return false;
  }
};

export const trackLabEvent = (
  eventName: LabEventName,
  toolSlug: LabToolSlug,
  ctaTarget?: LabCtaTarget,
): boolean => {
  if (!hasLabAnalyticsConsent()) return false;
  if (!ALLOWED_EVENTS.has(eventName) || !ALLOWED_SLUGS.has(toolSlug)) return false;
  if (ctaTarget !== undefined && !ALLOWED_CTA_TARGETS.has(ctaTarget)) return false;

  pushAnalyticsEvent(eventName, {
    content_type: 'kesher_lab',
    lab_tool: toolSlug,
    ...(ctaTarget ? { cta_location: ctaTarget, cta_target: ctaTarget } : {}),
  });
  return true;
};

export const useLabPageAnalytics = (toolSlug: LabToolSlug) => {
  useEffect(() => {
    trackLabEvent(toolSlug === 'hub' ? 'lab_hub_view' : 'lab_tool_view', toolSlug);
  }, [toolSlug]);
};
