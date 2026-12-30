import { useEffect } from 'react';
import { hasLabAnalyticsConsent } from '../kesher-lab/core/labAnalytics';
import { pushAnalyticsEvent } from '../../lib/analytics';
import { getPrintable, hasPrintables } from './registry';

type PrintableEvent = 'printable_view' | 'printable_download_click' | 'printable_related_click';
type PrintableTarget = 'hub' | 'detail' | 'article' | 'service';

export function trackPrintable(event: PrintableEvent, slug: string, target: PrintableTarget): boolean {
  if (!hasLabAnalyticsConsent() || !hasPrintables) return false;
  if (!['printable_view','printable_download_click','printable_related_click'].includes(event)) return false;
  if (!['hub','detail','article','service'].includes(target)) return false;
  const p = getPrintable(slug);
  if (!p && !(slug === 'hub' && event === 'printable_view' && target === 'hub')) return false;
  pushAnalyticsEvent(event,{
    content_type:'printable',
    content_id:slug,
    ...(p ? {resource_category:p.category,resource_version:p.version} : {}),
    cta_location:'printable_'+target+'_'+slug,
    cta_target:target,
  });
  return true;
}

export function usePrintableView(slug: string) {
  useEffect(()=>{trackPrintable('printable_view',slug,slug==='hub'?'hub':'detail')},[slug]);
}
