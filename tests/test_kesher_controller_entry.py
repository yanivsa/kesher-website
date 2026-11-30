import unittest
from unittest.mock import Mock

from scripts.kesher_runtime.controller_entry import execute_tick
from scripts.kesher_runtime.github import GitHubStateStore
from scripts.kesher_runtime.state import StateConflict, StateInvalid
from tests.test_kesher_autonomous_controller import observed, publication
from tests.test_kesher_canonical_state import CODE, NOW, ContentsServer


class ControllerEntryTests(unittest.TestCase):
    def setUp(self):
        self.server = ContentsServer()
        self.store = GitHubStateStore(self.server, 'owner/repo')
        self.obs = observed(publication()).value
        self.obs['state_revision'] = 0
        from scripts.kesher_runtime.controller import Observation
        self.observer = Mock(); self.observer.read.return_value = Observation(self.obs)

    def test_shadow_proposes_exact_work_without_writing_or_dispatching(self):
        saved, dispatched = Mock(side_effect=AssertionError('shadow write')), Mock(side_effect=AssertionError('shadow dispatch'))
        self.store.save = saved
        result = execute_tick(self.store, self.observer, mode='shadow', dispatch=dispatched, clock=lambda: NOW)
        self.assertEqual(result['mode'], 'shadow')
        self.assertEqual(result['action']['target']['kind'], 'overview')
        saved.assert_not_called(); dispatched.assert_not_called()

    def test_live_requires_completed_cutover_before_any_observation_or_mutation(self):
        with self.assertRaises(StateInvalid):
            execute_tick(self.store, self.observer, mode='live', dispatch=Mock(), clock=lambda: NOW)
        self.observer.read.assert_not_called()

    def test_two_migration_flags_never_substitute_for_verified_authority(self):
        self.server.document['migration'] = {'status':'complete','runtime_owner':'kesher-canonical-controller'}
        with self.assertRaises(StateInvalid):
            execute_tick(self.store, self.observer, mode='live', dispatch=Mock(), clock=lambda: NOW)
        self.observer.read.assert_not_called()

    def test_schema5_and_unverified_schema6_never_dispatch_or_write(self):
        for migration in (None, {}, {'status':'complete','runtime_owner':'kesher-canonical-controller'}):
            with self.subTest(migration=migration):
                self.server.document['migration'] = migration or {}
                if migration is None: self.server.document['schema_version'] = 5
                else: self.server.document['schema_version'] = 6
                before = __import__('copy').deepcopy(self.server.document)
                effects = []
                self.store.save = lambda *args: effects.append('write')
                with self.assertRaises(StateInvalid):
                    execute_tick(self.store, self.observer, mode='live',
                                 dispatch=lambda command:effects.append('dispatch'), clock=lambda:NOW)
                self.assertEqual(effects, [])
                self.assertEqual(self.server.document, before)
                self.observer.read.assert_not_called()

    def test_conflict_during_live_observation_cannot_dispatch_or_rebind(self):
        from tests.test_kesher_handover import install_verified_authority
        install_verified_authority(self.store, self.server.document)
        def read(state):
            self.server.sha = 'f'*40
            return self.observer.read.return_value
        self.observer.read.side_effect = read
        dispatch = Mock()
        with self.assertRaises(StateConflict):
            execute_tick(self.store, self.observer, mode='live', dispatch=dispatch, clock=lambda: NOW)
        dispatch.assert_not_called()


class ReadinessTests(unittest.TestCase):
    def test_cli_gate_never_constructs_provider_observer(self):
        from unittest.mock import patch
        from scripts.kesher_runtime import controller_entry as entry
        sha = 'a' * 40
        env = dict(GITHUB_SHA=sha, GITHUB_REPOSITORY=entry.REPOSITORY,
                   GITHUB_REF='refs/heads/main', GITHUB_EVENT_NAME='schedule',
                   GITHUB_WORKFLOW_REF=entry.REPOSITORY + '/.github/workflows/kesher-content-controller.yml@refs/heads/main')
        with patch.dict(entry.os.environ, env, clear=True), \
             patch.object(entry, 'GitHub') as github, \
             patch.object(entry, 'GitHubStateStore') as store, \
             patch.object(entry.subprocess, 'run') as checkout, \
             patch.object(entry, 'RepositoryObserver') as provider, \
             patch.object(entry, 'execute_tick') as tick, \
             patch('scripts.kesher_runtime.authority.require_live') as authority:
            github.return_value.request.return_value = {'object': {'sha': sha}}
            checkout.return_value.stdout = sha
            authority.side_effect = StateInvalid('not ready')
            self.assertEqual(entry.main(['--mode', 'readiness']), 1)
            authority.side_effect = None
            self.assertEqual(entry.main(['--mode', 'readiness']), 0)
            self.assertEqual(authority.call_count, 2)
            authority.reset_mock()
            github.return_value.request.return_value = {'object': {'sha': 'b'*40}}
            self.assertEqual(entry.main(['--mode', 'readiness']), 1)
            authority.assert_not_called()
            provider.assert_not_called()
            tick.assert_not_called()
            store.return_value.save.assert_not_called()


if __name__ == '__main__': unittest.main()
