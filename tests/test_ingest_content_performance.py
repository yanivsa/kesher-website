import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock
from scripts.ingest_content_performance import collect_article, IngestionError
from scripts.content_performance_ledger import upsert_many

class CollectorTests(unittest.TestCase):
    def test_exact_collection_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            folder=root/'src/data'; folder.mkdir(parents=True)
            (folder/'posts.json').write_text(json.dumps([dict(id='test',slug='test',date='2026-10-01',category='parenting',title='Test')]))
            (folder/'postsRecent.json').write_text('[]')
            url='https://kesher.saharoni.com/blog/test'
            payloads=[dict(name='properties/123',timeZone='Asia/Jerusalem'),
                dict(metadata=dict(timeZone='Asia/Jerusalem'),rowCount=1,metricHeaders=[dict(name='screenPageViews')],rows=[dict(metricValues=[dict(value='0')])]),
                dict(rows=[dict(keys=[url],clicks=2,impressions=10,ctr=.2,position=3)])]
            session=Mock()
            def response(payload):
                r=Mock();r.json.return_value=payload;r.content=json.dumps(payload).encode();return r
            def collect():
                session.request.side_effect=[response(p) for p in payloads]
                return collect_article('test','7d',root=root,session=session,property_id='123',site='sc-domain:kesher.saharoni.com',now=datetime(2026,11,30,tzinfo=timezone.utc))
            record=collect()
            self.assertEqual(record['metrics']['pageviews'],0)
            self.assertNotIn('lead_clicks',record['metrics'])
            self.assertEqual(record['provenance']['dates']['endDate'],'2026-10-07')
            path=root/'ledger.jsonl'
            upsert_many(path,[record]); before=path.read_bytes()
            upsert_many(path,[record]); self.assertEqual(before,path.read_bytes())
            payloads[2]={'rows':[]}
            with self.assertRaises(IngestionError): collect()
            self.assertEqual(before,path.read_bytes())
