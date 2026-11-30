import json
import tempfile
import shutil
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock
from scripts.ingest_content_performance import collect_article, IngestionError, generate_weekly_report
from scripts.content_performance_ledger import upsert_many, read_ledger, private_path


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        folder = self.root / 'src/data'
        folder.mkdir(parents=True)
        scripts = self.root / 'scripts'
        scripts.mkdir()
        for name in ('load-posts.cjs', 'content-policy.cjs'):
            shutil.copyfile(Path(__file__).resolve().parents[1] / 'scripts' / name, scripts / name)
        self.post = dict(id='test', slug='test', date='2026-10-01', category='parenting',
                         title='Test', content='<h3>Section</h3><p>' + 'word ' * 110 + '</p>')
        self.post['content'] *= 5
        (folder / 'posts.json').write_text(json.dumps([self.post]))
        (folder / 'postsRecent.json').write_text('[]')
        self.url = 'https://kesher.saharoni.com/blog/test'
        self.prop = dict(name='properties/123', timeZone='Asia/Jerusalem')
        self.ga = dict(metadata=dict(timeZone='Asia/Jerusalem'), rowCount=1,
                       metricHeaders=[dict(name=n) for n in ('screenPageViews','activeUsers','sessions','userEngagementDuration')],
                       rows=[dict(metricValues=[dict(value=v) for v in ('0','1','1','3.5')])])
        self.ga_missing = dict(metadata=dict(timeZone='Asia/Jerusalem'), rowCount=0, rows=[])
        self.click_missing = dict(metadata=dict(timeZone='Asia/Jerusalem'), rowCount=0, rows=[])
        self.gsc = dict(responseAggregationType='byPage', rows=[dict(keys=[self.url], clicks=0, impressions=10, ctr=0, position=3)])
        self.gsc_missing = dict(responseAggregationType='byPage')
        self.queries = dict(responseAggregationType='byPage', rows=[dict(keys=['actual query fixture'], clicks=0, impressions=2, ctr=0, position=5)])

    def collect(self, payloads, window='7d'):
        session = Mock()
        def response(payload):
            r = Mock()
            r.json.return_value = payload
            r.content = json.dumps(payload).encode()
            return r
        session.request.side_effect = [response(p) for p in payloads]
        result = collect_article('test', window, root=self.root, session=session, property_id='123',
                                 site='sc-domain:saharoni.com', now=datetime(2026,11,30,tzinfo=timezone.utc))
        return result, session

    def test_separate_observations_and_idempotency(self):
        records, session = self.collect([self.prop,self.ga,self.click_missing,self.gsc,self.queries])
        self.assertEqual([r['source'] for r in records], ['ga4','search-console'])
        self.assertEqual(records[0]['metrics']['pageviews'],0)
        self.assertEqual(records[0]['metrics']['engagement_seconds'],3.5)
        self.assertNotIn('lead_clicks',records[0]['metrics'])
        self.assertEqual(records[1]['metrics']['search_clicks'],0)
        self.assertEqual(records[1]['provenance']['search_queries'][0]['impressions'],2)
        self.assertEqual(records[0]['provenance']['dates']['endDate'],'2026-10-07')
        self.assertEqual(records[0]['provenance']['timezone'],'Asia/Jerusalem')
        self.assertEqual(records[1]['provenance']['timezone'],'America/Los_Angeles')
        self.assertIn('sc-domain%3Asaharoni.com',session.request.call_args_list[3].args[1])
        path=self.root/'ledger.jsonl'
        upsert_many(path,records); before=path.read_bytes()
        upsert_many(path,records); self.assertEqual(before,path.read_bytes())
        self.assertEqual(len(read_ledger(path)),2)
        report=generate_weekly_report(path)
        self.assertIn('לא נמדד',report)
        self.assertNotIn('actual query fixture',report)
        self.assertNotIn('actual query fixture',path.read_text())
        self.assertIn('שאילתה 1',report)

    def test_one_source_missing_does_not_create_zero(self):
        records,_=self.collect([self.prop,self.ga,self.click_missing,self.gsc_missing],window='24h')
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]['source'],'ga4')
        self.assertNotIn('search_clicks',records[0]['metrics'])
        self.assertEqual(records[0]['provenance']['dates']['endDate'],'2026-10-01')
        records,_=self.collect([self.prop,self.ga_missing,self.click_missing,self.gsc,self.queries])
        self.assertEqual([r['source'] for r in records],['search-console'])
        self.assertNotIn('pageviews',records[0]['metrics'])
        with self.assertRaises(IngestionError):
            self.collect([self.prop,self.ga_missing,self.click_missing,self.gsc_missing])

    def test_wrong_page_and_incomplete_ga_fail_closed(self):
        other=dict(responseAggregationType='byPage',rows=[dict(keys=['https://other.example/blog/test'],clicks=1,impressions=10,ctr=.1,position=3)])
        with self.assertRaises(IngestionError):
            self.collect([self.prop,self.ga,self.click_missing,other])
        incomplete={**self.ga,'metadata':{'timeZone':'Asia/Jerusalem','subjectToThresholding':True}}
        with self.assertRaises(IngestionError):
            self.collect([self.prop,incomplete,self.gsc])

    def test_measured_contact_click_is_not_a_confirmed_lead(self):
        clicks=dict(metadata=dict(timeZone='Asia/Jerusalem'),rowCount=1,dimensionHeaders=[dict(name='eventName')],metricHeaders=[dict(name='eventCount')],rows=[dict(dimensionValues=[dict(value='whatsapp_click')],metricValues=[dict(value='2')])])
        records,_=self.collect([self.prop,self.ga,clicks,self.gsc_missing])
        self.assertEqual(records[0]['metrics']['lead_clicks'],2)
        self.assertIn('not confirmed leads',records[0]['provenance']['lead_click_definition'])

    def test_authoritative_catalog_and_overrides_are_used(self):
        folder = self.root / 'src/data'
        (folder / 'posts.json').write_text(json.dumps([{**self.post, 'content': 'legacy stub'}]))
        (folder / 'giftedParentPosts.json').write_text(json.dumps([self.post]))
        (folder / 'giftedParentOverrides.json').write_text(json.dumps({'test': {'date': '2026-10-02'}}))
        records, _ = self.collect([self.prop, self.ga, self.click_missing, self.gsc_missing], window='24h')
        self.assertEqual(records[0]['provenance']['dates']['startDate'], '2026-10-02')

    def test_duplicate_publishable_catalog_fails_before_provider_query(self):
        (self.root / 'src/data/giftedParentPosts.json').write_text(json.dumps([self.post]))
        session = Mock()
        with self.assertRaises(IngestionError):
            collect_article('test', '7d', root=self.root, session=session, property_id='123',
                            site='sc-domain:saharoni.com', now=datetime(2026,11,30,tzinfo=timezone.utc))
        session.request.assert_not_called()

    def test_private_storage_and_report(self):
        path = self.root / "ledger.jsonl"
        self.assertEqual(private_path(path), path.resolve())
        with self.assertRaises(ValueError):
            private_path(Path("analytics/ledger.jsonl"))
        repo = self.root / "repo"
        repo.mkdir(mode=0o700)
        (repo / ".git").mkdir()
        with self.assertRaises(ValueError):
            private_path(repo / "ledger.jsonl")
        public = self.root / "public"
        public.mkdir(mode=0o755)
        public.chmod(0o755)
        with self.assertRaises(ValueError):
            private_path(public / "ledger.jsonl")
        link = self.root / "link.jsonl"
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            private_path(link)
        records, _ = self.collect([self.prop,self.ga,self.click_missing,self.gsc,self.queries])
        upsert_many(path, records)
        report_path = self.root / "report.md"
        generate_weekly_report(path, report_path)
        self.assertEqual(report_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("actual query fixture", report_path.read_text())
        with self.assertRaises(ValueError):
            generate_weekly_report(path, path)

    def test_unavailable_source_excluded_until_successful_refresh(self):
        records, _ = self.collect([self.prop,self.ga,self.click_missing,self.gsc,self.queries])
        path = self.root / "ledger.jsonl"
        upsert_many(path, records)
        newer = "2026-12-01T00:00:00+00:00"
        upsert_many(path, [dict(records[1], observed_at=newer)],
                    unavailable_keys=[("article:test","7d","ga4")], checked_at=newer)
        rows = read_ledger(path)
        ga = next(r for r in rows if r["source"] == "ga4")
        self.assertEqual(ga["last_unavailable_at"], newer)
        self.assertEqual(ga["metrics"]["pageviews"], 0)
        self.assertIn("אין מדידות צפיות בנות השוואה", generate_weekly_report(path))
        upsert_many(path, [records[0]])
        self.assertEqual(next(r for r in read_ledger(path) if r["source"] == "ga4")["last_unavailable_at"], newer)
        upsert_many(path, [dict(records[0], observed_at="2026-12-02T00:00:00+00:00")])
        self.assertNotIn("last_unavailable_at",next(r for r in read_ledger(path) if r["source"] == "ga4"))

    def test_lock_filename_reserved_for_all_writes(self):
        records, _ = self.collect([self.prop,self.ga,self.click_missing,self.gsc,self.queries])
        path = self.root / "ledger.jsonl"
        upsert_many(path, records)
        lock = path.with_name(path.name + ".lock")
        before = lock.stat().st_ino
        with self.assertRaises(ValueError):
            generate_weekly_report(path, lock)
        with self.assertRaises(ValueError):
            upsert_many(lock, records)
        self.assertEqual(before, lock.stat().st_ino)

    def test_newer_identical_measurement_beats_delayed_unavailability(self):
        records, _ = self.collect([self.prop,self.ga,self.click_missing,self.gsc,self.queries])
        path = self.root / "ledger.jsonl"
        upsert_many(path, records)
        latest = "2026-12-03T00:00:00+00:00"
        upsert_many(path, [dict(records[0], observed_at=latest)])
        upsert_many(path, [], unavailable_keys=[("article:test","7d","ga4")],
                    checked_at="2026-12-02T00:00:00+00:00")
        ga = next(r for r in read_ledger(path) if r["source"] == "ga4")
        self.assertEqual(ga["observed_at"], latest)
        self.assertNotIn("last_unavailable_at", ga)
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            upsert_many(path, [dict(records[0], observed_at=latest, metrics={"pageviews":99})])
        self.assertEqual(before, path.read_bytes())
        upsert_many(path, [], unavailable_keys=[("article:test","7d","ga4")], checked_at=latest)
        upsert_many(path, [dict(records[0], observed_at=latest)])
        ga = next(r for r in read_ledger(path) if r["source"] == "ga4")
        self.assertEqual(ga["last_unavailable_at"], latest)
