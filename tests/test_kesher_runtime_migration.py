"""Legacy evidence is imported explicitly; timestamps never choose a winner."""
import copy
import unittest

from scripts.kesher_runtime.identity import MediaIdentity, digest
from scripts.kesher_runtime.media_state import snapshots
from scripts.kesher_runtime.migration import prepare_migration
from scripts.kesher_runtime.state import StateInvalid, validate_state
from tests.test_kesher_media_publication import NOW, fixture


def inputs():
    args = fixture(); item = copy.deepcopy(args['item']); source = args['source']
    item['source'].pop('body')
    controller = {'schema_version': 5, 'cycle': source['date'], 'status': 'complete',
        'article': {'slug': source['slug'], 'published_date': source['date'], 'quality_content_sha256': source['content_sha256']},
        'long_video': {}, 'short': {'item_id': item['id'], 'youtube_id': item['youtube_id'], 'attempt_count': 55}, 'backlog': []}
    return args, dict(controller=controller, controller_sha='a'*40, main_sha='b'*40,
        sources=[source], artifacts=[{'artifact_id': 7, 'archive_sha256': 'c'*64, 'run_id': '123/1', 'items': [item]}], now=NOW)


class RuntimeMigrationTests(unittest.TestCase):
    def test_targeted_recovery_uses_exact_git_publication_date_and_preserves_unbound_daily_pr(self):
        args, params = inputs()
        params['controller'].update(cycle='2026-09-27', article={'status': 'running', 'pr_number': 944},
            targeted_media_recovery={'slug': args['source']['slug'],
                                     'content_sha256': args['source']['content_sha256']})
        params['now']='2026-09-27T20:00:00+00:00'
        state = prepare_migration(**params)
        self.assertEqual(state['slots'][args['source']['date']]['source_key'], args['identity'].source.key)
        self.assertNotIn('2026-09-27', state['slots'])
        claims = state['migration']['observed_youtube_ids'][args['item']['youtube_id']]
        self.assertTrue(any(row.get('origin') == 'controller' and row['target'] == args['identity'].to_dict()
                            for row in claims))
        self.assertEqual(state['migration']['unresolved_controller_records'][0]['article']['pr_number'], 944)
        self.assertEqual(snapshots(state, args['identity'])[0]['item']['youtube_id'], args['item']['youtube_id'])

    def test_targeted_missing_git_identity_keeps_identifiers_quarantined_without_inventing_date(self):
        args, params = inputs()
        params['controller'].update(article={}, targeted_media_recovery={
            'slug': args['source']['slug'], 'content_sha256': 'd' * 64})
        # The current main source is deliberately unadopted: the targeted
        # legacy claim disagrees with its exact identity. Retain explicit review
        # disposition instead of letting source availability imply ownership.
        params['post_freeze_boundary'] = {'frozen_cycle':params['controller']['cycle'],
            'cutover_slot':params['now'][:10], 'adopted_source_keys':[],
            'excluded_source_keys':[args['identity'].source.key]}
        state = prepare_migration(**params)
        self.assertEqual(state['slots'], {})
        unresolved = [row for row in state['quarantine'] if row['failure_class'] == 'LEGACY_TARGETED_SOURCE_UNRESOLVED']
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(unresolved[0]['source_claim']['content_sha256'], 'd' * 64)
        self.assertEqual(unresolved[0]['stages']['short']['youtube_id'], args['item']['youtube_id'])
        self.assertTrue(any(row.get('source_claim') for row in
                            state['migration']['observed_youtube_ids'][args['item']['youtube_id']]))

    def test_missing_archive_for_controller_provider_claim_blocks_new_generation(self):
        args, params = inputs()
        params['controller']['long_video'] = {'source_id': 'existing-provider-source',
                                              'artifact_id': 'existing-provider-artifact', 'status': 'running'}
        state = prepare_migration(**params)
        target = MediaIdentity(args['identity'].source, 'overview')
        claim = state['migration']['legacy_stage_claims'][target.key][0]
        self.assertEqual(claim['artifact_id'], 'existing-provider-artifact')
        self.assertTrue(any(row['failure_class'] == 'LEGACY_STAGE_EVIDENCE_UNRESOLVED' and
                            row.get('target') == target.to_dict() for row in state['quarantine']))

    def test_controller_provider_disagreement_cannot_be_hidden_by_valid_archive(self):
        args, params = inputs()
        params['controller']['short']['artifact_id'] = 'different-existing-artifact'
        state = prepare_migration(**params)
        self.assertTrue(any(row['failure_class'] == 'LEGACY_STAGE_EVIDENCE_UNRESOLVED' and
                            row.get('target') == args['identity'].to_dict() for row in state['quarantine']))

    def test_unresolved_record_preserves_declared_publication_date_over_cycle_for_quarantine(self):
        from unittest.mock import Mock
        from scripts.kesher_runtime.media_observer import observe_media
        from scripts.kesher_runtime.state import bind_source
        for cycle in ('2026-09-27', None):
            with self.subTest(cycle=cycle):
                args, params = inputs()
                params['controller']['cycle'] = cycle
                if cycle: params['now']=cycle+'T20:00:00+00:00'
                params.update(sources=[], artifacts=[])
                state = prepare_migration(**params)
                quarantine = next(row for row in state['quarantine'] if row['failure_class'] == 'LEGACY_SOURCE_UNRESOLVED')
                self.assertEqual(quarantine['slot'], args['source']['date'])
                state = bind_source(state, args['identity'].source, now=NOW)
                result = observe_media(state, args['identity'], args['source'],
                    inventory={**args['inventory'], 'videos': []}, now=NOW, audit=Mock())
                self.assertEqual(result.get('failure_class'), 'LEGACY_EVIDENCE_UNRESOLVED')

    def test_exact_historical_git_source_preserves_old_upload_without_replacing_current_binding(self):
        from scripts.kesher_runtime.provider import text_hash
        from scripts.kesher_runtime.identity import SourceIdentity
        args, params = inputs()
        current = copy.deepcopy(args['source']); current['body'] += '\nתוכן חדש'
        current['content_sha256'] = text_hash(current['body'])
        params['sources'] = [current]
        historical = {'source': args['source'], 'commit_sha': 'd'*40, 'blob_sha': 'e'*40}
        state = prepare_migration(**params, historical_sources=[historical])
        active = SourceIdentity(current['date'], current['slug'], current['content_sha256'])
        self.assertEqual(state['slots'][active.slot]['source_key'], active.key)
        self.assertEqual(snapshots(state, MediaIdentity(active, 'short')), [])
        old = snapshots(state, args['identity'])
        self.assertEqual(old[0]['item']['youtube_id'], args['item']['youtube_id'])
        self.assertEqual(old[0]['legacy_import']['source_git_origin'],
                         {'commit_sha': 'd'*40, 'blob_sha': 'e'*40, 'path': 'src/data/posts.json'})

    def test_historical_recent_catalog_path_is_preserved_and_arbitrary_path_rejected(self):
        from scripts.kesher_runtime.provider import text_hash
        args, params = inputs()
        current = copy.deepcopy(args['source']); current['body'] += '\nתוכן חדש'
        current['content_sha256'] = text_hash(current['body'])
        params['sources'] = [current]
        historical = {'source':args['source'],'commit_sha':'d'*40,'blob_sha':'e'*40,
                      'path':'src/data/postsRecent.json'}
        state = prepare_migration(**params,historical_sources=[historical])
        self.assertEqual(snapshots(state,args['identity'])[0]['legacy_import']['source_git_origin'],
            {'commit_sha':'d'*40,'blob_sha':'e'*40,'path':'src/data/postsRecent.json'})
        self.assertFalse(any(row.get('complete') for row in state['slots'].values()))
        with self.assertRaisesRegex(StateInvalid,'MIGRATION_HISTORICAL_SOURCE_PATH_INVALID'):
            prepare_migration(**params,historical_sources=[{**historical,'path':'unrelated.json'}])

    def test_missing_legacy_quality_hash_never_assigns_media_to_revised_source(self):
        from unittest.mock import Mock
        from scripts.kesher_runtime.identity import SourceIdentity
        from scripts.kesher_runtime.media_observer import observe_media
        from scripts.kesher_runtime.provider import text_hash
        args, params = inputs()
        current = copy.deepcopy(args['source']); current['body'] += '\nתוכן חדש'
        current['content_sha256'] = text_hash(current['body'])
        params['sources'] = [current]
        historical = {'source':args['source'],'commit_sha':'d'*40,'blob_sha':'e'*40,
                      'path':'src/data/postsRecent.json'}
        params['controller']['article'].pop('quality_content_sha256')
        # Older controllers also retained stage claims inside media.
        short = params['controller'].pop('short')
        params['controller']['media']={'short':short}
        state=prepare_migration(**params,historical_sources=[historical])
        active=SourceIdentity(current['date'],current['slug'],current['content_sha256'])
        old=args['identity'].source
        self.assertEqual(state['slots'][active.slot]['source_key'],active.key)
        held=[q for q in state['quarantine'] if q.get('reason')=='LEGACY_SOURCE_VERSION_AMBIGUOUS']
        self.assertEqual(len(held),1)
        self.assertEqual(held[0]['candidate_source_keys'],sorted([active.key,old.key]))
        self.assertEqual(held[0]['stages']['short']['attempt_count'],55)
        self.assertEqual(held[0]['stages']['short']['youtube_id'],short['youtube_id'])
        self.assertEqual(held[0]['stages']['short']['item_id'],short['item_id'])
        self.assertNotIn(MediaIdentity(active,'short').key,state['migration']['legacy_stage_budgets'])
        self.assertNotIn(MediaIdentity(active,'short').key,state['migration']['legacy_stage_claims'])
        self.assertEqual(snapshots(state,MediaIdentity(active,'short')),[])
        self.assertEqual(snapshots(state,args['identity'])[0]['item']['youtube_id'],short['youtube_id'])
        self.assertTrue(any(c.get('origin')=='controller' and 'target' not in c for c in
                            state['migration']['observed_youtube_ids'][short['youtube_id']]))
        for identity,source in [(active,current),(old,args['source'])]:
            result=observe_media(state,MediaIdentity(identity,'short'),source,
                                 inventory=args['inventory'],now=NOW,audit=Mock())
            self.assertEqual(result['failure_class'],'LEGACY_EVIDENCE_UNRESOLVED')
        self.assertFalse(any(row.get('complete') for row in state['slots'].values()))

    def test_unresolved_multiple_stage_aliases_preserve_all_claims_and_budgets(self):
        from unittest.mock import Mock
        from scripts.kesher_runtime.identity import SourceIdentity
        from scripts.kesher_runtime.media_observer import observe_media
        from scripts.kesher_runtime.provider import text_hash
        args, params = inputs()
        current = copy.deepcopy(args['source']); current['body'] += ' revised'
        current['content_sha256'] = text_hash(current['body'])
        params['sources'] = [current]
        params['controller']['article'].pop('quality_content_sha256')
        params['controller']['media'] = {
            'short': {'youtube_id':'other-short', 'attempt_count':91, 'task_id':'other-task'},
            'long_video': {'youtube_id':'old-long', 'attempt_count':7},
            'overview': {'youtube_id':'other-long', 'attempt_count':12}}
        historical = {'source':args['source'], 'commit_sha':'d'*40, 'blob_sha':'e'*40}
        state = prepare_migration(**params, historical_sources=[historical])
        hold, = [q for q in state['quarantine'] if q.get('reason') == 'LEGACY_SOURCE_VERSION_AMBIGUOUS']
        self.assertEqual([r['claim']['attempt_count'] for r in hold['stage_alias_claims']['short']], [55,91])
        self.assertEqual([r['claim']['attempt_count'] for r in hold['stage_alias_claims']['long_video']], [7,12])
        for video_id in (args['item']['youtube_id'], 'other-short','old-long','other-long'):
            self.assertTrue(any('stage_alias' in c and 'target' not in c
                for c in state['migration']['observed_youtube_ids'][video_id]))
        active = SourceIdentity(current['date'],current['slug'],current['content_sha256'])
        for identity, source in [(active,current),(args['identity'].source,args['source'])]:
            for kind in ('short','overview'):
                target=MediaIdentity(identity,kind)
                self.assertNotIn(target.key,state['migration']['legacy_stage_budgets'])
                result=observe_media(state,target,source,inventory=args['inventory'],now=NOW,audit=Mock())
                self.assertEqual(result['failure_class'],'LEGACY_EVIDENCE_UNRESOLVED')
        self.assertEqual(state['commands'],{})
        self.assertFalse(any(r.get('complete') for r in state['slots'].values()))

    def test_malformed_falsey_media_aliases_are_not_treated_as_empty(self):
        for value in ([], False, 0, ""):
            with self.subTest(value=value):
                args, params = inputs()
                params['controller']['media'] = value
                with self.assertRaisesRegex(StateInvalid, 'MIGRATION_LEGACY_STAGE_ALIAS_INVALID'):
                    prepare_migration(**params)

    def test_conflicting_stage_aliases_on_exact_source_refuse_import(self):
        args, params = inputs()
        params['controller']['media'] = {'short': {'youtube_id':'other-short','attempt_count':91}}
        with self.assertRaisesRegex(StateInvalid,'MIGRATION_LEGACY_STAGE_ALIAS_AMBIGUOUS'):
            prepare_migration(**params)

    def test_duplicate_records_preserve_maximum_budget_in_both_orders(self):
        for reverse in (False, True):
            for empty in (False, True):
                with self.subTest(reverse=reverse, empty=empty):
                    args, params = inputs()
                    primary = params['controller']
                    primary['short'].update(failure_count_by_type={'timeout': 8, 'other': 1},
                        watchdog={'identity': 'same', 'recovery_count': 3}, resume_dispatches=5)
                    secondary = copy.deepcopy(primary)
                    secondary['short'] = {} if empty else {'attempt_count': 2,
                        'failure_count_by_type': {'timeout': 2, 'new': 4},
                        'watchdog': {'identity': 'same', 'recovery_count': 1}}
                    if reverse:
                        primary, secondary = secondary, primary
                    primary['backlog'] = [secondary]
                    params['controller'] = primary
                    state = prepare_migration(**params)
                    budget = state['migration']['legacy_stage_budgets'][args['identity'].key]
                    self.assertEqual(budget['attempt_count'], 55)
                    self.assertEqual(budget['resume_dispatches'], 5)
                    self.assertEqual(budget['watchdog']['recovery_count'], 3)
                    self.assertEqual(budget['failure_count_by_type'],
                        {'timeout':8,'other':1} if empty else {'timeout':8,'other':1,'new':4})
                    self.assertEqual(state['commands'], {})

    def test_targeted_recovery_never_normalizes_malformed_falsey_alias(self):
        for field in ('long_video', 'short', 'media'):
            for value in ([], False, 0, ''):
                with self.subTest(field=field, value=value):
                    args, params = inputs()
                    params['controller']['targeted_media_recovery'] = {
                        'slug': args['source']['slug'], 'content_sha256': args['source']['content_sha256']}
                    params['controller'][field] = value
                    with self.assertRaisesRegex(StateInvalid,'MIGRATION_LEGACY_STAGE_ALIAS_INVALID'):
                        prepare_migration(**params)

    def test_invalid_budget_types_and_conflicting_watchdog_metadata_refuse_import(self):
        for key, value in [('attempt_count', False), ('attempt_count', -1),
                           ('failure_count_by_type', {'timeout':'2'}),
                           ('watchdog', {'recovery_count': -1})]:
            with self.subTest(key=key,value=value):
                args, params = inputs()
                params['controller']['short'][key] = value
                with self.assertRaisesRegex(StateInvalid,'MIGRATION_LEGACY_BUDGET_INVALID'):
                    prepare_migration(**params)
        args, params = inputs()
        primary = params['controller']
        primary['short']['watchdog'] = {'identity': 'first', 'recovery_count': 3}
        secondary = copy.deepcopy(primary)
        secondary['short']['watchdog'] = {'identity': 'second', 'recovery_count': 1}
        primary['backlog'] = [secondary]
        with self.assertRaisesRegex(StateInvalid,'MIGRATION_LEGACY_BUDGET_METADATA_CONFLICT'):
            prepare_migration(**params)

    def test_live_upload_capability_is_sealed_for_exact_identity_and_duplicate_copies_reuse_it(self):
        from scripts.kesher_runtime.sealed import seal, unseal
        args, params = inputs()
        uri = 'https://upload.example.test/resume/private-test-capability'
        params['artifacts'][0]['items'][0]['upload_session_uri'] = uri
        params['artifacts'].append(copy.deepcopy(params['artifacts'][0]))
        calls = []
        def sealer(value, target):
            calls.append(target)
            return seal(value, 'local-test-key-with-enough-length', target, repo='owner/repo', purpose='youtube_upload')
        state = prepare_migration(**params, capability_sealer=sealer)
        history = snapshots(state, args['identity'])
        self.assertEqual(len(history), 1)
        self.assertNotIn(uri, str(state))
        envelope = history[0]['capabilities'][history[0]['item']['upload_capability_sha256']]
        self.assertEqual(unseal(envelope, 'local-test-key-with-enough-length', args['identity'], repo='owner/repo', purpose='youtube_upload'), uri)
        self.assertEqual(calls, [args['identity']])

    def test_missing_sealer_quarantines_exact_pending_target_without_leaking_capability(self):
        args, params = inputs()
        item = params['artifacts'][0]['items'][0]
        item['upload_session_uri'] = 'https://upload.example.test/private-test-capability'
        state = prepare_migration(**params)
        self.assertEqual(snapshots(state, args['identity']), [])
        self.assertNotIn('private-test-capability', str(state))
        self.assertTrue(any(row.get('target') == args['identity'].to_dict() and
                            row['failure_class'] == 'LEGACY_UPLOAD_CAPABILITY_REQUIRES_SEALING' for row in state['quarantine']))

    def test_next_worker_checkpoint_extends_imported_history_without_replacing_it(self):
        from scripts.kesher_runtime.github import GitHubStateStore
        from scripts.kesher_runtime.media_state import CanonicalMediaState
        from scripts.kesher_runtime.state import plan_command
        from scripts.kesher_runtime.worker import WorkerContext
        from tests.test_kesher_canonical_state import ContentsServer
        args, params = inputs(); state = prepare_migration(**params)
        baseline = copy.deepcopy(snapshots(state, args['identity'])[0])
        state, command_id = plan_command(state, args['identity'], 'repair_metadata', 1, {}, code_sha='b'*40, now=NOW)
        server = ContentsServer(state)
        context = WorkerContext(GitHubStateStore(server, 'owner/repo'), command_id, '456/1', args['identity'],
                                code_sha='b'*40, now=lambda: NOW)
        context.claim()
        projection = CanonicalMediaState(context, {})
        projection.item['status'] = 'uploaded'; projection.persist()
        history = snapshots(server.document, args['identity'])
        self.assertEqual([row['sequence'] for row in history], [1, 2])
        self.assertEqual(history[0], baseline)
        self.assertEqual(history[1]['item']['youtube_id'], baseline['item']['youtube_id'])
        validate_state(server.document)

    def test_corrupted_imported_baseline_is_rejected_by_canonical_state_validation(self):
        args, params = inputs(); state = prepare_migration(**params)
        row = state['items'][args['identity'].key]
        next(iter(row['receipts'].values()))['item']['youtube_id'] = 'tampered'
        with self.assertRaises(StateInvalid): validate_state(state)

    def test_complete_flag_does_not_certify_publication_but_exact_upload_is_preserved(self):
        args, params = inputs(); state = prepare_migration(**params)
        validate_state(state)
        self.assertEqual(state['migration']['status'], 'prepared')
        self.assertFalse(state['slots'][args['identity'].source.slot]['complete'])
        self.assertIsNone(state['items'][args['identity'].key]['phase'])
        item = snapshots(state, args['identity'])[-1]['item']
        self.assertEqual(item['youtube_id'], args['item']['youtube_id'])
        self.assertEqual(item['source']['body'], args['source']['body'])
        self.assertEqual(state['commands'], {})

    def test_repeated_identical_artifact_copies_do_not_duplicate_the_baseline(self):
        args, params = inputs(); other = copy.deepcopy(params['artifacts'][0]); other['artifact_id'] = 8
        params['artifacts'].append(other)
        state = prepare_migration(**params)
        self.assertEqual(len(snapshots(state, args['identity'])), 1)

    def test_two_upload_ids_are_quarantined_without_picking_the_latest_timestamp(self):
        args, params = inputs(); other = copy.deepcopy(params['artifacts'][0]['items'][0])
        other.update(id='other', youtube_id='lmnopqrstuv', updated_at='2099-01-01T00:00:00+00:00')
        params['artifacts'][0]['items'].append(other)
        state = prepare_migration(**params)
        self.assertEqual(snapshots(state, args['identity']), [])
        self.assertTrue(any(row['failure_class'] == 'DUPLICATE_UPLOAD' for row in state['quarantine']))
        ids = state['migration']['observed_youtube_ids']
        self.assertEqual(set(ids), {'abcdefghijk', 'lmnopqrstuv'})

    def test_stale_content_and_wrong_kind_never_fill_the_current_short(self):
        for field, value in [('type', 'video_overview'), ('source', {**fixture()['source'], 'content_sha256': '0'*64})]:
            args, params = inputs(); params['artifacts'][0]['items'][0][field] = value
            state = prepare_migration(**params)
            self.assertEqual(snapshots(state, args['identity']), [])
            self.assertTrue(state['quarantine'])

    def test_global_strike_count_is_retained_without_becoming_generation_attempts(self):
        args, params = inputs(); state = prepare_migration(**params)
        self.assertEqual(snapshots(state, args['identity'])[-1]['item']['fresh_generation_attempt'], 1)
        self.assertEqual(state['migration']['controller_sha256'], digest(params['controller']))
        self.assertEqual(state['migration']['legacy_stage_budgets'][args['identity'].key]['attempt_count'], 55)


if __name__ == '__main__': unittest.main()
