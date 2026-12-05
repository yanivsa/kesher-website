"""Historical controller boundary regressions: no stale overwrite or blind POST retry."""
import base64
import copy
import json
import unittest
from types import SimpleNamespace
import urllib.error
from unittest.mock import Mock, patch

from scripts import kesher_content_controller as controller
from scripts import kesher_content_controller_stabilized as stabilized
from scripts.kesher_content_controller_stabilized import StabilizedRuntimeV5Controller
from scripts.kesher_content_controller_v5_runtime_base import RuntimeV5Controller


class StateServer(controller.GitHubClient):
    """Contents API model with real compare-and-swap behavior, no network."""

    def __init__(self):
        super().__init__('owner/repo', 'test-only-token')
        self.document = {'schema_version': 5, 'cycle': '2026-09-17', 'status': 'article_live'}
        self.sha = 'observed-1'
        self.writes = []
        self.conflict = False

    def request(self, method, url, body=None, **kwargs):
        if '/git/ref/' in url:
            return {'object': {'sha': 'ref-1'}}
        if method == 'GET':
            return {'sha': self.sha, 'encoding': 'base64',
                    'content': base64.b64encode(json.dumps(self.document).encode()).decode()}
        self.writes.append(copy.deepcopy(body))
        if self.conflict or body.get('sha') != self.sha:
            raise controller.ControllerError('GITHUB_HTTP_409: stale state revision')
        self.document = json.loads(base64.b64decode(body['content']))
        self.sha = f'written-{len(self.writes)}'
        return {'content': {'sha': self.sha}}


class StateWriteSafetyTests(unittest.TestCase):
    def test_stale_controller_cannot_overwrite_newer_observation(self):
        client = StateServer()
        stale = client.load_controller_state()
        client.document['status'] = 'publicly_verified'
        client.sha = 'concurrent-writer-2'
        stale['status'] = 'generating'
        with self.assertRaisesRegex(controller.ControllerError, '409'):
            client.save_controller_state(stale)
        self.assertEqual(client.document['status'], 'publicly_verified')
        self.assertEqual(len(client.writes), 1)
        self.assertEqual(client.writes[0]['sha'], 'observed-1')

    def test_cas_conflict_does_not_rebind_same_stale_payload_to_new_sha(self):
        client = StateServer()
        state = client.load_controller_state()
        client.conflict = True
        with patch.object(controller.time, 'sleep'), self.assertRaises(controller.ControllerError):
            client.save_controller_state(state)
        self.assertEqual(len(client.writes), 1)

    def test_successful_second_write_uses_first_write_receipt(self):
        client = StateServer()
        state = client.load_controller_state()
        state['status'] = 'provider_pending'
        client.save_controller_state(state)
        state['status'] = 'output_created'
        client.save_controller_state(state)
        self.assertEqual([write['sha'] for write in client.writes], ['observed-1', 'written-1'])
        self.assertEqual(client.document['status'], 'output_created')

    def test_save_without_an_observed_revision_fails_closed(self):
        client = StateServer()
        with self.assertRaisesRegex(controller.ControllerError, 'STATE_NOT_LOADED'):
            client.save_controller_state({'cycle': '2026-09-17', 'status': 'complete'})
        self.assertEqual(client.writes, [])

    def test_stabilized_save_does_not_rebind_stale_state_after_conflict(self):
        client = StateServer()
        stale = client.load_controller_state()
        client.document['status'] = 'publicly_verified'
        client.sha = 'concurrent-writer-2'
        stale['status'] = 'generating'
        with self.assertRaisesRegex(controller.ControllerError, '409'):
            client.save_controller_state(stale)
        with self.assertRaisesRegex(controller.ControllerError, 'STATE_NOT_LOADED'):
            StabilizedRuntimeV5Controller._safe_save_controller_state(
                SimpleNamespace(github=client), stale
            )
        self.assertEqual(len(client.writes), 1)
        self.assertEqual(client.document['status'], 'publicly_verified')

    def test_stabilized_save_requires_observed_revision(self):
        client = StateServer()
        client.load_controller_state = Mock(side_effect=RuntimeError('read failed'))
        with self.assertRaisesRegex(controller.ControllerError, 'STATE_NOT_LOADED'):
            StabilizedRuntimeV5Controller._safe_save_controller_state(
                SimpleNamespace(github=client), {'cycle': '2026-09-17'}
            )
        client.load_controller_state.assert_not_called()
        self.assertEqual(client.writes, [])

    def test_runtime_preserves_first_write_error(self):
        state = {'article': {'reconciled_existing_article': True}}
        github = SimpleNamespace(save_controller_state=Mock(side_effect=[
            controller.ControllerError('GITHUB_HTTP_409: revision changed'),
            controller.ControllerError('CONTROLLER_STATE_NOT_LOADED'),
        ]))
        runtime = SimpleNamespace(
            github=github,
            state=Mock(return_value=state),
            _article_source=Mock(return_value={'slug': 'example'}),
        )
        with patch('scripts.kesher_content_controller_v5_runtime_base.v5.core.block'), \
             patch('scripts.kesher_content_controller_v5_runtime_base.delivery_guard.delivery_contract', return_value=(False, {})):
            with self.assertRaisesRegex(controller.ControllerError, 'GITHUB_HTTP_409'):
                RuntimeV5Controller.tick(runtime)
        self.assertEqual(github.save_controller_state.call_count, 1)

    def test_stabilized_tick_preserves_conflict_without_saving_again(self):
        client = StateServer()
        client.load_controller_state()
        runtime = StabilizedRuntimeV5Controller(github=client, site=Mock())
        state = {'cycle': '2026-09-17', 'status': 'blocked', 'article': {}}

        def failed_write(_state):
            client._controller_state_loaded = False
            raise controller.ControllerError('GITHUB_HTTP_409: revision changed')

        with patch.object(runtime, 'state', return_value=state), \
             patch.object(stabilized.idea_queue, 'finalize_if_complete', return_value=False), \
             patch.object(stabilized.idea_queue, 'ingest_from_env', return_value=None), \
             patch.object(runtime, '_terminal_short_handoff_allowed', return_value=False), \
             patch.object(stabilized.v5.v3.entry, 'irrelevant_child_workflow_run', return_value=False), \
             patch.object(runtime, '_child_notification_env', return_value={'workflow': '', 'run_id': '', 'conclusion': '', 'source_slug': '', 'slot': ''}), \
             patch.object(runtime, '_recover_exhausted_article_after_late_head_change', side_effect=failed_write), \
             patch.object(runtime, '_safe_save_controller_state') as save:
            with self.assertRaisesRegex(controller.ControllerError, 'GITHUB_HTTP_409'):
                runtime.tick()
        save.assert_not_called()

    def test_lost_dispatch_response_is_not_blindly_retried(self):
        client = controller.GitHubClient('owner/repo', 'test-only-token')
        with patch.object(controller.urllib.request, 'urlopen', side_effect=urllib.error.URLError('response lost')) as request:
            with patch.object(controller.time, 'sleep'), self.assertRaises(controller.ControllerError):
                client.dispatch('kesher-daily-video.yml', {'operation': 'full'})
        self.assertEqual(request.call_count, 1, 'An accepted POST with a lost response may not create a second workflow')

    def test_transient_get_remains_bounded_and_retryable(self):
        client = controller.GitHubClient('owner/repo', 'test-only-token')
        with patch.object(controller.urllib.request, 'urlopen', side_effect=urllib.error.URLError('temporary network')) as request:
            with patch.object(controller.time, 'sleep'), self.assertRaises(controller.ControllerError):
                client.main_sha()
        self.assertEqual(request.call_count, 4)


if __name__ == '__main__':
    unittest.main()
