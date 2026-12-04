#!/usr/bin/env python3
"""Fail-closed verified GA4 + Search Console performance ingestion and learning report generator.

Invariants:
1. Fail-closed: missing credentials or data exits non-zero and leaves the ledger byte-for-byte unchanged.
2. Anti-fabrication: unverified or zero-metric observations masquerading as live data are rejected.
3. Idempotent: observations keyed by (content_id, window, source) update existing rows without duplicates.
4. Learning report: generates weekly performance report (Top 3 contents, Top 3 queries, 1 recommendation)
   strictly from measured ledger observations.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo
import re
import math
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
from typing import Any

try:
    from scripts import content_performance_ledger as ledger
except ImportError:
    import content_performance_ledger as ledger


GA4_PROPERTY_ENV = "GA4_PROPERTY_ID"
GSC_SITE_URL_ENV = "GSC_SITE_URL"
GOOGLE_CREDENTIALS_ENV = "GOOGLE_APPLICATION_CREDENTIALS"

ALLOWED_DECISIONS_MAP = {
    "continue_topic": "להמשיך נושא",
    "change_headline": "לשנות כותרת",
    "change_time": "לשנות תזמון",
    "stop_type": "לעצור פורמט",
    "double_down": "להעמיק נושא",
    "iterate": "לדייק זווית",
    "retire": "לפרוש נושא",
    "observe": "להמשיך מעקב",
}


class IngestionError(Exception):
    """Raised when ingestion fails closed."""


def check_credentials() -> tuple[bool, list[str]]:
    """Check required authentication credentials for GA4 and Search Console."""
    missing: list[str] = []

    property_id = os.environ.get(GA4_PROPERTY_ENV, "").strip()
    if not property_id:
        missing.append(GA4_PROPERTY_ENV)

    gsc_site = os.environ.get(GSC_SITE_URL_ENV, "").strip()
    if not gsc_site:
        missing.append(GSC_SITE_URL_ENV)

    creds_path = os.environ.get(GOOGLE_CREDENTIALS_ENV, "").strip()
    if not creds_path:
        missing.append(GOOGLE_CREDENTIALS_ENV)
    elif not Path(creds_path).is_file():
        missing.append(f"{GOOGLE_CREDENTIALS_ENV} (file not found)")

    return len(missing) == 0, missing


def validate_observation_provenance(record: dict[str, Any]) -> None:
    """Refuse synthetic or fabricated observations masquerading as live API data."""
    metrics = record.get("metrics") or {}
    source = str(record.get("source") or "")

    if "ga4" in source or "search-console" in source:
        # Check if all numeric metrics are exactly 0
        numeric_values = [v for v in metrics.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if numeric_values and all(v == 0 for v in numeric_values):
            # All zeros disguised as live observation without raw provenance is rejected
            provenance = record.get("provenance")
            if not provenance or not isinstance(provenance, dict) or not provenance.get("query_id"):
                raise ValueError(
                    "PROVENANCE_REJECTED: All-zero metrics without verified API query provenance "
                    "cannot be ingested as live observations."
                )


def calculate_performance_score(metrics: dict[str, Any]) -> float | None:
    """Legacy scoring helper; only score an entirely measured comparable metric set."""
    weights = {'pageviews':1.0,'sessions':1.5,'users':1.0,'lead_clicks':15.0,'shares':5.0,'search_clicks':2.0}
    if any(metrics.get(k) is None for k in weights):
        return None
    return round(sum(float(metrics[k])*weight for k,weight in weights.items()),1)


def determine_strategic_decision(record: dict[str, Any]) -> tuple[str, str]:
    """Do not equate clicks with conversions or a small sample with evidence of success."""
    metrics = record.get('metrics') or {}
    impressions = metrics.get('search_impressions')
    ctr = metrics.get('search_ctr')
    if (record.get('window')=='7d' and impressions is not None and ctr is not None
            and impressions>=400 and ctr<0.02 and (record.get('provenance') or {}).get('data_state')=='final'):
        return 'change_headline', 'לבחון כותרת מול שאילתות ומיקום; אין להסיק סיבתיות מהנתון בלבד.'
    return 'observe', 'להמשיך מדידה; אין בסיס מספיק להחלטה על המרות או הצלחת הנושא.'


def generate_weekly_report(ledger_path: Path, output_path: Path | None = None) -> str:
    """Generate weekly learning report from existing validated ledger observations."""
    rows = ledger.read_ledger(ledger_path)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

    # Filter for 7d observations
    rows_7d = [r for r in rows if r.get("window") == "7d" and not r.get("last_unavailable_at")]

    lines = [
        "# דוח שבועי: ביצועי תוכן ומעגל למידה — אתר קשר",
        f"*תאריך הפקה:* {now_str} UTC | *כתובת האתר:* [https://kesher.saharoni.com](https://kesher.saharoni.com)",
        "",
        "---",
        "",
        "תצפיות היסטוריות אחרונות שהצליחו; אין הבטחה לרעננות או לכיסוי מלא. רענון חלקי שסומן כחסר לא ייכלל בדירוג.",
        "",
        "## 1. שלושת התכנים המובילים (Top 3 Performing Contents)",
        "",
    ]

    if not rows:
        lines.extend([
            "אין עדיין תצפיות ביצועים מאומתות בלדג'ר לחלון 7 ימים.",
            "",
            "---",
            "",
            "## 2. שלוש שאילתות החיפוש המובילות (Top 3 Search Console Queries)",
            "",
            "אין נתוני שאילתות מאומתים זמינים בלדג'ר.",
            "",
            "---",
            "",
            "## 3. המלצה לתוכן הבא של Jules (Actionable Next Content Recommendation)",
            "",
            "> ממתין לתצפיות מדודות ראשונות מ-GA4 ומ-Search Console לצורך הפקת המלצה מבוססת ביצועים.",
            "",
            "---",
            "",
            "## 4. טבלת מעקב ביצועים מלאה לכלל התכנים",
            "",
            "| תאריך | סוג | נושא / כותרת | קישור UTM | 24h צפיות | 7d כניסות | זמן בדף | פניות | החלטה אסטרטגית |",
            "| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
            "| - | - | אין תצפיות בלדג'ר | - | - | - | - | - | ממתין לנתונים חיים |",
            "",
        ])
    if rows:
        # Rank only a common, actually observed metric; do not add missing data
        # as zeros or compare unrelated GA4 and Search Console metrics.
        comparable = [r for r in rows_7d if r.get("source") in {"ga4", "ga4+search-console"}
                      and r.get("metrics", {}).get("pageviews") is not None
                      and (r.get("provenance") or {}).get("window_semantics") == "publication_calendar_days_inclusive"]
        comparable.sort(key=lambda r: (-r["metrics"]["pageviews"], r["content_id"]))
        seen = set()
        for row in comparable:
            if row["content_id"] in seen:
                continue
            seen.add(row["content_id"])
            lines.append(f'- {row["slug"]}: {row["metrics"]["pageviews"]} צפיות מדווחות בחלון 7 ימי לוח')
            if len(seen) == 3:
                break
        if not seen:
            lines.append("אין מדידות צפיות בנות השוואה בחלון 7 ימים.")
        lines.extend(["", "## 2. שאילתות חיפוש מובילות (Top 3 Search Console Queries)", ""])
        queries = []
        for row in rows_7d:
            for rank, q in enumerate((row.get("provenance") or {}).get("search_queries", []), 1):
                if isinstance(q, dict) and all(type(q.get(k)) in (int, float) for k in ("clicks", "impressions")):
                    queries.append((q, row["slug"], rank))
        for q, slug, rank in sorted(queries, key=lambda item: (-item[0]["clicks"], -item[0]["impressions"], item[1], item[2]))[:3]:
            lines.append(f'- שאילתה {rank} ({slug}): {q["clicks"]} קליקים, {q["impressions"]} חשיפות')
        lines.append("טקסט השאילתות הושמט להגנת הפרטיות; המספור מקומי למאמר.")
        if not queries:
            lines.append("לא נמדדו שאילתות בחלון זה.")
        lines.extend(["", "הדירוג מוגבל לתצפיות שנאספו; אינו דירוג כלל האתר.", "",
                      "## 3. המלצה (Actionable Next Content Recommendation)", "",
                      "להמשיך מדידה; אין להסיק הצלחה או כישלון של נושא או המרות ממדגם חלקי בלבד.", "",
                      "## 4. טבלת מעקב ביצועים מלאה", "",
                      "| מאמר | מקור | חלון | תצפית אחרונה / מצב | צפיות | קליקים בחיפוש | חשיפות | זמן מעורבות מצטבר (שניות) | קליקים לפנייה |",
                      "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"])
        def display(metrics, key):
            value = metrics.get(key)
            return "לא נמדד" if value is None else str(value)
        for item in rows:
            metrics = item["metrics"]
            lines.append("| " + " | ".join([item["slug"], item["source"], item["window"], item["observed_at"] + ("; לא זמין ברענון " + item["last_unavailable_at"] if item.get("last_unavailable_at") else "; היסטורי")] +
                [display(metrics,k) for k in ("pageviews","search_clicks","search_impressions","engagement_seconds","lead_clicks")]) + " |")

    report_content = "\n".join(lines) + "\n"
    if output_path:
        output_path = ledger.private_path(output_path)
        if output_path == ledger_path.resolve():
            raise ValueError("Report must not overwrite ledger")
        ledger.atomic_private_write(output_path, report_content)

    return report_content


def collect_article(slug, window, *, root, session, property_id, site, now):
    """One canonical article, publication calendar dates, native API timezones.

    GA4 has no finalized flag; a conservative seven-day processing lag is
    required, not a guarantee of immutability. GSC requests final data only.
    """
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) or window not in ledger.ALLOWED_WINDOWS:
        raise IngestionError('Invalid exact article/window')
    # Use the exact effective catalog and eligibility rule used by the site,
    # including dedicated catalogs and editorial overrides. Never collect a
    # shadowed legacy stub or silently fall back to an incomplete catalog.
    root = Path(root).resolve()
    try:
        result = subprocess.run(
            ['node', '-e', "const {loadPosts}=require('./scripts/load-posts.cjs');"
             "const {isPublishable}=require('./scripts/content-policy.cjs');"
             "process.stdout.write(JSON.stringify(loadPosts().filter(isPublishable)));"],
            cwd=root, check=True, capture_output=True, text=True, timeout=30,
        )
        posts = json.loads(result.stdout)
        if not isinstance(posts, list) or any(not isinstance(p, dict) for p in posts):
            raise ValueError('Invalid effective catalog')
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise IngestionError('Effective publication catalog unavailable or invalid') from exc
    matches = [p for p in posts if p.get('id') == slug]
    if len(matches) != 1:
        raise IngestionError('Canonical article missing or ambiguous')
    post = matches[0]
    if post.get('id') != slug or post.get('draft') or post.get('noindex'):
        raise IngestionError('Article not eligible')
    start = date.fromisoformat(post['date'])
    end = start + timedelta(days=0 if window == '24h' else 6)
    url = 'https://kesher.saharoni.com/blog/' + slug
    if site not in ('sc-domain:saharoni.com', 'sc-domain:kesher.saharoni.com', 'https://kesher.saharoni.com/'):
        raise IngestionError('Search Console property does not match canonical site')
    if not re.fullmatch(r'[0-9]+', property_id):
        raise IngestionError('Invalid GA4 property ID')
    from urllib.parse import quote
    def query(method, endpoint, body=None):
        response = session.request(method, endpoint, json=body, timeout=60)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise IngestionError('Invalid API response')
        return data, {'endpoint': endpoint, 'request': body,
                      'response_sha256': hashlib.sha256(response.content).hexdigest()}
    prop, prop_proof = query('GET', 'https://analyticsadmin.googleapis.com/v1beta/properties/' + property_id)
    if prop.get('name') != 'properties/' + property_id:
        raise IngestionError('GA4 property identity mismatch')
    tz = prop['timeZone']
    for zone in (tz, 'America/Los_Angeles'):
        if (now.astimezone(ZoneInfo(zone)).date() - end).days < 7:
            raise IngestionError('Window not mature; wait for processing')
    dates = {'startDate':start.isoformat(),'endDate':end.isoformat()}
    ga_names = ['screenPageViews', 'activeUsers', 'sessions', 'userEngagementDuration']
    ga_body = {'dateRanges':[dates], 'metrics':[{'name':n} for n in ga_names],
               'dimensionFilter':{'andGroup':{'expressions':[
                   {'filter':{'fieldName':'hostName','stringFilter':{'matchType':'EXACT','value':'kesher.saharoni.com','caseSensitive':True}}},
                   {'filter':{'fieldName':'pagePath','stringFilter':{'matchType':'EXACT','value':'/blog/'+slug,'caseSensitive':True}}}]}},
               'keepEmptyRows':False}
    ga, ga_proof = query('POST','https://analyticsdata.googleapis.com/v1beta/properties/'+property_id+':runReport',ga_body)
    meta = ga.get('metadata',{})
    if meta.get('timeZone') != tz or meta.get('subjectToThresholding') or meta.get('dataLossFromOtherRow') or meta.get('samplingMetadatas'):
        raise IngestionError('GA4 response incomplete or timezone mismatch')
    common = dict(schema_version=1,content_id='article:'+slug,content_type='article',
                  slug=slug,publish_date=start.isoformat(),topic=post['category'],title=post['title'],
                  public_url=url,window=window,observed_at=now.isoformat(),decision='observe')
    provenance = {'collector':'google-rest-v1','window_semantics':'publication_calendar_days_inclusive','dates':dates}
    records = []
    metrics = {}
    rows = ga.get('rows',[])
    if rows:
        if ga.get('rowCount') != 1 or len(rows) != 1 or [h['name'] for h in ga['metricHeaders']] != ga_names:
            raise IngestionError('GA4 exact observation ambiguous')
        raw = rows[0]['metricValues']
        if len(raw) != len(ga_names):
            raise IngestionError('GA4 metric count mismatch')
        for idx, key in enumerate(('pageviews','users','sessions','engagement_seconds')):
            value = raw[idx]['value']
            if idx < 3:
                if not isinstance(value,str) or not re.fullmatch(r'[0-9]+',value):
                    raise IngestionError('Invalid GA4 integer metric')
                metrics[key] = int(value)
            else:
                value = float(value)
                if not math.isfinite(value) or value < 0:
                    raise IngestionError('Invalid GA4 duration')
                metrics[key] = value
    elif ga.get('rowCount',0) != 0:
        raise IngestionError('GA4 missing expected rows')
    click_body = {**ga_body, 'dimensions':[{'name':'eventName'}], 'metrics':[{'name':'eventCount'}],
                  'limit':'2', 'dimensionFilter':{'andGroup':{'expressions':[
                      *ga_body['dimensionFilter']['andGroup']['expressions'],
                      {'filter':{'fieldName':'eventName','inListFilter':{
                          'values':['phone_click','whatsapp_click'],'caseSensitive':True}}}]}}}
    clicks, click_proof = query('POST','https://analyticsdata.googleapis.com/v1beta/properties/'+property_id+':runReport',click_body)
    cm = clicks.get('metadata',{})
    if cm.get('timeZone') != tz or cm.get('subjectToThresholding') or cm.get('dataLossFromOtherRow') or cm.get('samplingMetadatas'):
        raise IngestionError('GA4 contact-click response incomplete')
    click_rows = clicks.get('rows',[])
    if click_rows:
        if clicks.get('rowCount') != len(click_rows) or len(click_rows)>2 or [h['name'] for h in clicks['dimensionHeaders']] != ['eventName'] or [h['name'] for h in clicks['metricHeaders']] != ['eventCount']:
            raise IngestionError('GA4 contact-click response ambiguous')
        counts = {}
        for row in click_rows:
            if len(row['dimensionValues'])!=1 or len(row['metricValues'])!=1:
                raise IngestionError('GA4 contact-click row ambiguous')
            name = row['dimensionValues'][0]['value']
            value = row['metricValues'][0]['value']
            if name not in ('phone_click','whatsapp_click') or name in counts or not re.fullmatch(r'[0-9]+',value):
                raise IngestionError('Invalid contact-click row')
            counts[name] = int(value)
        metrics['lead_clicks'] = sum(counts.values())
    elif clicks.get('rowCount',0) != 0:
        raise IngestionError('GA4 contact-click rows missing')
    if metrics:
        records.append(ledger.validate_record(dict(common,source='ga4',metrics=metrics,provenance={
            **provenance,'timezone':tz,'finality':'seven_day_lag_not_guaranteed_final','property':prop_proof,'ga4':ga_proof,
            'contact_clicks':click_proof,'lead_click_definition':'sum of returned phone_click and whatsapp_click events; not confirmed leads'})))
    gsc_body = {**dates,'type':'web','dataState':'final','dimensions':['page'],
                'dimensionFilterGroups':[{'filters':[{'dimension':'page','operator':'equals','expression':url}]}],
                'rowLimit':2}
    endpoint = 'https://searchconsole.googleapis.com/webmasters/v3/sites/'+quote(site,safe='')+'/searchAnalytics/query'
    gsc, gsc_proof = query('POST',endpoint,gsc_body)
    if gsc.get('responseAggregationType') != 'byPage':
        raise IngestionError('GSC aggregation not page-scoped')
    rows = gsc.get('rows',[])
    if rows:
        if len(rows)!=1 or rows[0].get('keys') != [url]:
            raise IngestionError('GSC exact observation ambiguous')
        def search_metrics(row):
            out = {}
            for key in ('clicks','impressions','ctr','position'):
                value = row[key]
                if type(value) not in (int,float) or not math.isfinite(value) or value<0:
                    raise IngestionError('Invalid GSC metric')
                out[key]=value
            if out['clicks'] > out['impressions'] or out['ctr'] > 1:
                raise IngestionError('Inconsistent GSC values')
            return out
        metrics = {'search_'+k:v for k,v in search_metrics(rows[0]).items()}
        query_body = {**gsc_body,'dimensions':['query'],'rowLimit':3}
        data, query_proof = query('POST',endpoint,query_body)
        if data.get('responseAggregationType') != 'byPage':
            raise IngestionError('GSC query aggregation not page-scoped')
        top = []
        for row in data.get('rows',[]):
            keys = row.get('keys',[])
            if len(keys)!=1 or not isinstance(keys[0],str) or not keys[0]:
                raise IngestionError('Invalid GSC query identity')
            top.append(dict(query=keys[0],**search_metrics(row)))
        if len(top)>3 or len({q['query'] for q in top})!=len(top):
            raise IngestionError('Ambiguous GSC query rows')
        records.append(ledger.validate_record(dict(common,source='search-console',metrics=metrics,provenance={
            **provenance,'timezone':'America/Los_Angeles','data_state':'final','gsc':gsc_proof,
            'search_queries':[{k:v for k,v in q.items() if k != 'query'} for q in top],
            'query_text_retained':False,'query_proof':query_proof})))
    if not records:
        raise IngestionError('No exact observations from either source')
    return records


def ingest(ledger_path: Path, slug=None, window=None) -> None:
    ledger_path = ledger.private_path(ledger_path)
    ready, missing = check_credentials()
    if not ready:
        raise IngestionError('Missing credentials: '+', '.join(missing))
    if not slug or not window:
        raise IngestionError('Explicit --slug and --window required')
    try:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        credentials, _ = google.auth.default(scopes=[
            'https://www.googleapis.com/auth/analytics.readonly',
            'https://www.googleapis.com/auth/webmasters.readonly'])
        with AuthorizedSession(credentials) as session:
            records = collect_article(slug,window,root=Path(__file__).resolve().parents[1],
                session=session,property_id=os.environ[GA4_PROPERTY_ENV].strip(),
                site=os.environ[GSC_SITE_URL_ENV].strip(),now=datetime.now(timezone.utc))
        missing_sources = {"ga4", "search-console"} - {r["source"] for r in records}
        ledger.upsert_many(ledger_path, records,
            unavailable_keys=[("article:"+slug, window, source) for source in missing_sources],
            checked_at=records[0]["observed_at"])
    except Exception as exc:
        raise IngestionError('Collection failed closed: '+type(exc).__name__+
                             (': '+str(exc) if isinstance(exc,IngestionError) else '')) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fail-closed verified GA4 + Search Console performance ingestion")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--generate-report", action="store_true", help="Generate weekly learning report from ledger")
    parser.add_argument("--report-output", type=Path, default=None)
    parser.add_argument("--slug")
    parser.add_argument("--window", choices=sorted(ledger.ALLOWED_WINDOWS))
    args = parser.parse_args(argv)

    try:
        path = ledger.private_path(args.ledger)
        if args.generate_report:
            if args.report_output is None:
                raise IngestionError("Explicit --report-output required")
            generate_weekly_report(path, args.report_output)
            print("CONTENT_LEARNING_REPORT_GENERATED")
            return 0
        ingest(path,args.slug,args.window)
        return 0
    except (IngestionError, ValueError, OSError) as exc:
        print(f"KESHER_INGESTION_BLOCKED: {exc}",file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
