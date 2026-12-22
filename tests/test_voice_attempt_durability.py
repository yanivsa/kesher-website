import copy,json,os,tempfile,unittest
from pathlib import Path
from unittest import mock
from scripts import kesher_daily_pipeline as p, kesher_video_reconcile as r

class VoiceAttemptDurabilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'state.json'
        patch=mock.patch.object(p,'STATE_FILE',self.path);patch.start();self.addCleanup(patch.stop)
        self.env_file=Path(self.tmp.name)/'env.tmp'
        env_patch=mock.patch.dict(os.environ,{'GITHUB_ENV':str(self.env_file)})
        env_patch.start();self.addCleanup(env_patch.stop)
        self.source={'id':'one','slug':'one','content_sha256':'a'*64,'youtube_metadata':{}}
    def item(self,attempt=1):
        item=p.new_item(self.source);item.update(id=f'item-{attempt}',fresh_generation_attempt=attempt,status='rejected',technical_verified=False)
        return item
    def test_new_item_persists_one_and_ignores_global_attempt_override(self):
        with mock.patch.dict(os.environ,{'KESHER_FRESH_GENERATION_ATTEMPT':'3'}):item=p.new_item(self.source)
        self.assertEqual(item.get('fresh_generation_attempt'),1)
    def test_pitch_rejects_male_on_all_seven_attempts(self):
        with mock.patch.object(p,'estimate_voice_pitch',return_value=125.0):
            for attempt,want in [(i,False) for i in range(1,8)]:
                with self.subTest(attempt=attempt):self.assertEqual(p.validate_female_voice(Path('fake.mp4'),self.item(attempt))[0],want)
    def test_inconclusive_voice_screening_fails_closed(self):
        with mock.patch.object(p, 'estimate_voice_pitch', return_value=None):
            for attempt in range(1, 8):
                self.assertFalse(p.validate_female_voice(Path('fake.mp4'), self.item(attempt))[0])
    def test_legacy_inconclusive_screening_does_not_consume_provider_attempt(self):
        old = self.item(1)
        old.update(failure_signature='wrong_narrator_gender', task_id='existing-task',
                   review_notes={'technical': 'Voice pitch analysis inconclusive'})
        state = {'version': 1, 'items': [old]}
        with mock.patch.object(r, 'current_source_snapshot', return_value=self.source), \
             mock.patch.object(p, 'new_item', side_effect=AssertionError('duplicate provider task')):
            self.assertIsNone(r.retry_technical_rejection(state, old))
        self.assertEqual(len(state['items']), 1)
        self.assertEqual(old['fresh_generation_attempt'], 1)
        self.assertEqual(old['task_id'], 'existing-task')
        self.assertEqual(old['narration_qa_status'], 'QA_PENDING')
        self.assertFalse(old['upload_eligible'])

    def test_full_audio_review_is_bound_to_protected_approval_and_final_bytes(self):
        from scripts.kesher_runtime import media_worker
        from scripts.kesher_runtime.state import StateInvalid
        media = Path(self.tmp.name) / 'final.mp4'
        media.write_bytes(b'fixture-media')
        item = self.item()
        item['task_id'] = 'provider-task'
        item['final_sha256'] = p.sha256_file(media)
        with mock.patch.object(media_worker, 'require_owner_media_quality', side_effect=StateInvalid('EDITORIAL_QA_PENDING')):
            with self.assertRaisesRegex(p.PipelineError, 'FEMALE_NARRATION_QA_PENDING'):
                p.require_verified_female_narration(item, media)
        approval = {'final_sha256': item['final_sha256'], 'narration': {
            'status': 'approved', 'female_only': True, 'language': 'he-IL',
            'full_audio_reviewed': True, 'task_id': 'provider-task',
        }}
        with mock.patch.object(media_worker, 'require_owner_media_quality', return_value=approval):
            p.require_verified_female_narration(item, media)
            for field, value in [('female_only', False), ('language', 'en-US'), ('full_audio_reviewed', False), ('task_id', 'other')]:
                with mock.patch.dict(approval['narration'], {field: value}):
                    with self.assertRaisesRegex(p.PipelineError, 'FEMALE_NARRATION_QA_PENDING'):
                        p.require_verified_female_narration(item, media)
            media.write_bytes(b'changed')
            with self.assertRaisesRegex(p.PipelineError, 'FEMALE_NARRATION_QA_PENDING'):
                p.require_verified_female_narration(item, media)
    def test_public_triad_requires_exact_narration_for_both_assets(self):
        from scripts import kesher_cloud_supervisor as supervisor
        from scripts.kesher_runtime import media_worker
        from scripts.kesher_runtime.state import StateInvalid
        item = {'task_id': 'provider-task'}
        with mock.patch.object(media_worker, 'require_owner_media_quality', side_effect=StateInvalid('EDITORIAL_QA_PENDING')):
            self.assertFalse(supervisor.verified_female_narration_receipt(item, 'overview'))
            self.assertFalse(supervisor.verified_female_narration_receipt(item, 'short'))
        approval = {'narration': {'status': 'approved', 'female_only': True,
                                  'language': 'he-IL', 'full_audio_reviewed': True,
                                  'task_id': 'provider-task'}}
        with mock.patch.object(media_worker, 'require_owner_media_quality', return_value=approval):
            for kind in ('overview', 'short'):
                self.assertTrue(supervisor.verified_female_narration_receipt(item, kind))
                with mock.patch.dict(approval['narration'], {'female_only': False}):
                    self.assertFalse(supervisor.verified_female_narration_receipt(item, kind))
                self.assertFalse(supervisor.verified_female_narration_receipt(dict(item, final_attempt_fallback=True), kind))

    def test_retry_continues_recorded_attempt_even_if_retry_counter_is_stale(self):
        old=self.item(2);old['technical_retry_count']=0;state={'version':1,'items':[old]}
        with mock.patch.object(r,'current_source_snapshot',return_value=self.source):new=r.retry_technical_rejection(state,old)
        self.assertEqual(new['fresh_generation_attempt'],3)
        p.save_state(state);reloaded=p.load_state()
        self.assertEqual(reloaded['items'][-1]['fresh_generation_attempt'],3)
        self.assertEqual(reloaded['items'][-1]['retry_of'],'item-2')
    def test_targeted_long_voice_rejection_creates_exact_second_attempt(self):
        old=self.item(1);old.update(type='video_overview',failure_signature='wrong_narrator_gender')
        state={'version':1,'items':[old]};p.save_state(state)
        with mock.patch.dict(os.environ,{
                'KESHER_MEDIA_MODE':'video_overview','TARGET_SLUG':'one',
                'TARGET_CONTENT_SHA256':'a'*64,'TARGET_ITEM_ID':'item-1'}), \
                mock.patch.object(r,'current_source_snapshot',return_value=self.source):
            self.assertEqual(r.prepare_generation('one'),0)
        rows=p.load_state()['items']
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['status'],'superseded')
        self.assertEqual(rows[1]['fresh_generation_attempt'],2)
        self.assertEqual(rows[1]['retry_of'],'item-1')
        self.assertEqual(rows[1]['source']['content_sha256'],'a'*64)
    def test_stale_write_cannot_reset_attempt_or_drop_retry_receipt(self):
        old=self.item(3);p.save_state({'version':1,'items':[old]})
        stale=copy.deepcopy(old);stale['fresh_generation_attempt']=1
        with self.assertRaisesRegex(p.PipelineError,'ATTEMPT_REGRESSION'):p.save_state({'version':1,'items':[stale]})
        with self.assertRaisesRegex(p.PipelineError,'ATTEMPT_REGRESSION'):p.save_state({'version':1,'items':[]})
        self.assertEqual(p.load_state()['items'][0]['fresh_generation_attempt'],3)
    def test_final_voice_rejection_never_creates_eighth_generation(self):
        old=self.item(7);old.update(failure_signature='wrong_narrator_gender',raw_mp4='original.mp4',task_id='task7')
        state={'version':1,'items':[old]}
        with mock.patch.object(r,'current_source_snapshot',return_value=self.source):new=r.retry_technical_rejection(state,old)
        self.assertIsNone(new);self.assertEqual(len(state['items']),1)
        self.assertFalse(old['upload_eligible']);self.assertEqual(old['quality_status'],'QUALITY_HOLD')
        self.assertEqual(old['task_id'],'task7')
    def test_unrelated_source_starts_one_without_counter_leakage(self):
        p.save_state({'version':1,'items':[self.item(3)]})
        other=p.new_item({**self.source,'slug':'two','id':'two','content_sha256':'b'*64})
        self.assertEqual(other.get('fresh_generation_attempt'),1)
