import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.kesher_media_recovery_review import CHANNEL, prepare
from scripts.kesher_runtime.state import StateInvalid

SHA = 'a'*64
SLUG = 'test-topic'
URL = 'https://kesher.saharoni.com/blog/'+SLUG
SLOT = '2026-11-01'


def item(kind, vid):
    short = kind == 'short'
    size = {'width':720,'height':1280} if short else {'width':1280,'height':720}
    return {'id':'item-'+kind,'source':{'slug':SLUG,'content_sha256':SHA},
            'status':'uploaded','uploaded':True,'youtube_id':vid,
            'technical_verified':True,'signature_verified':True,'task_id':'task-'+kind,
            'visual_pipeline':'notebooklm-native','media':size,'provider_raw_media':size,
            'provider_native_short':short,'provider_video_format':'short' if short else 'overview',
            'youtube_verification':{'identity':{'slug':SLUG,'content_sha256':SHA,'slot':SLOT,'kind':kind},
               'video_id':vid,'channel_id':CHANNEL,'privacy_status':'public','processing_status':'succeeded',
               'article_url':URL,'remote_description':URL}}


def live(vid):
    return {'id':vid,'snippet':{'channelId':CHANNEL,'description':URL},
            'status':{'privacyStatus':'public','uploadStatus':'processed'},
            'processingDetails':{'processingStatus':'succeeded'}}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.posts=[{'id':SLUG,'date':SLOT}]
        self.bindings={}
        self.long=item('overview','ABCDEFGHIJK')
        self.short=item('short','12345678901')
        self.live={i:live(i) for i in (self.long['youtube_id'],self.short['youtube_id'])}
        self.source=patch('scripts.kesher_media_recovery_review.source_metadata',return_value={'content_sha256':SHA})
        self.source.start()
        self.addCleanup(self.source.stop)

    def run_plan(self, long=None, short=None, live=None):
        with tempfile.TemporaryDirectory() as d:
            return prepare(self.posts,self.bindings,[self.long] if long is None else long,
                [self.short] if short is None else short,self.live if live is None else live,Path(d),[SLUG])

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',return_value={})
    def test_candidate_exact_and_no_mutation(self, _):
        before=copy.deepcopy(self.posts)
        r=self.run_plan()
        self.assertEqual(r['rows'][0]['status'],'REVIEW_CANDIDATE_ONLY')
        self.assertEqual(r['candidate_posts'][0]['youtubeVideoId'],'ABCDEFGHIJK')
        self.assertEqual(r['candidate_bindings'][SLUG]['shortYoutubeId'],'12345678901')
        self.assertEqual(self.posts,before)
        self.assertEqual(self.bindings,{})
        self.assertFalse(r['publication_authorized'])
        self.assertFalse(r['contract_complete'])

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',side_effect=StateInvalid('EDITORIAL_QA_PENDING: missing'))
    def test_owner_quality_hold(self, _):
        r=self.run_plan()
        self.assertIn('EDITORIAL_QA_PENDING',r['rows'][0]['short_holds'])
        self.assertEqual(r['candidate_posts'],self.posts)
        self.assertEqual(r['candidate_bindings'],{})

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',return_value={})
    def test_oembed_is_not_authenticated_readback(self,_):
        r=self.run_plan(live={'ABCDEFGHIJK':{'author_name':'Kesher'}})
        self.assertIn('FRESH_AUTHENTICATED_YOUTUBE_READBACK_REQUIRED',r['rows'][0]['long_holds'])

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',return_value={})
    def test_non_native_short_and_cross_link(self,_):
        self.short['provider_native_short']=False
        self.live['12345678901']['snippet']['description']=URL+'-wrong'
        r=self.run_plan()
        self.assertIn('NATIVE_SHORT_HOLD',r['rows'][0]['short_holds'])
        self.assertIn('FRESH_AUTHENTICATED_YOUTUBE_READBACK_REQUIRED',r['rows'][0]['short_holds'])

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',return_value={})
    def test_ambiguous_and_conflicting_existing(self,_):
        self.bindings[SLUG]={'youtubeId':'ZZZZZZZZZZZ'}
        r=self.run_plan(long=[self.long,copy.deepcopy(self.long)])
        self.assertIn('AMBIGUOUS_EXACT_ITEMS',r['rows'][0]['long_holds'])
        self.assertIn('EXISTING_LONG_CONFLICT',r['rows'][0]['reasons'])
        self.assertEqual(r['candidate_bindings'],self.bindings)

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',return_value={})
    def test_other_article_binding_conflict(self,_):
        self.bindings['other']={'youtubeId':'ABCDEFGHIJK'}
        self.assertIn('CROSS_ARTICLE_ID_CONFLICT',self.run_plan()['rows'][0]['reasons'])

    @patch('scripts.kesher_media_recovery_review.require_owner_media_quality',return_value={})
    def test_wrong_source_no_recovery(self,_):
        self.long['source']['content_sha256']='b'*64
        self.assertIn('NO_EXACT_ITEM',self.run_plan()['rows'][0]['long_holds'])


class ExactReadbackTests(unittest.TestCase):
    def client(self, records, channel=CHANNEL):
        from unittest.mock import Mock
        y = Mock()
        y.channels.return_value.list.return_value.execute.return_value = {
            'items': [{'id': channel}]}
        def query(**kw):
            q = Mock()
            q.execute.return_value = {'items': [records[k] for k in kw['id'].split(',') if k in records]}
            return q
        y.videos.return_value.list.side_effect = query
        return y

    def test_exact_readback_batches_and_redacts_unused_fields(self):
        from scripts.kesher_media_recovery_review import fetch_exact_youtube_readback
        ids = [f'{i:011d}' for i in range(63)]
        records = {i: {**live(i), 'unused': 'do not retain'} for i in ids}
        client = self.client(records)
        self.assertEqual(fetch_exact_youtube_readback(client, ids), {i: live(i) for i in ids})
        self.assertEqual(client.videos.return_value.list.call_count, 2)
        client.videos.return_value.insert.assert_not_called()
        client.videos.return_value.update.assert_not_called()

    def test_wrong_account_never_queries_video(self):
        from scripts.kesher_media_recovery_review import fetch_exact_youtube_readback
        client = self.client({}, channel='wrong')
        with self.assertRaisesRegex(ValueError, 'WRONG_AUTHENTICATED'):
            fetch_exact_youtube_readback(client, ['ABCDEFGHIJK'])
        client.videos.assert_not_called()

    def test_missing_id_is_hold(self):
        from scripts.kesher_media_recovery_review import fetch_exact_youtube_readback
        with self.assertRaisesRegex(ValueError, 'INCOMPLETE_EXACT_YOUTUBE_READBACK'):
            fetch_exact_youtube_readback(self.client({}), ['ABCDEFGHIJK'])

    def test_foreign_record_rejected(self):
        from scripts.kesher_media_recovery_review import fetch_exact_youtube_readback
        r = live('ABCDEFGHIJK')
        r['snippet']['channelId'] = 'wrong'
        with self.assertRaisesRegex(ValueError, 'IDENTITY_MISMATCH'):
            fetch_exact_youtube_readback(self.client({'ABCDEFGHIJK': r}), ['ABCDEFGHIJK'])
