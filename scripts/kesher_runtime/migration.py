"""Prepare a canonical import from independently retained legacy evidence.

This is a pure preparation step. It never activates the runtime, writes GitHub,
certifies public delivery, or invents historical external-effect intents.
"""
from __future__ import annotations

import copy
from datetime import datetime
from zoneinfo import ZoneInfo

from .identity import MediaIdentity, SlotIdentity, SourceIdentity, digest, require_sha
from .media_state import ITEM_TYPES
from .provider import text_hash
from .state import StateInvalid, bind_source, new_state, timestamp, validate_state
from .worker import public_evidence

VOLATILE = {'updated_at', 'last_polled_at', 'large_media_pruned_at'}
BUDGET_FIELDS = ('attempt_count', 'same_failure_streak', 'failure_count_by_type', 'attempts',
                 'deploy_attempts', 'resume_dispatches', 'watchdog')
STAGE_IDS = ('item_id', 'source_id', 'task_id', 'artifact_id', 'youtube_id', 'provider_id',
             'run_id', 'processed_run_id', 'adopted_from_long_item_id')


def _stage_claim(stage: dict) -> dict:
    return {key: copy.deepcopy(stage[key]) for key in (*STAGE_IDS, *BUDGET_FIELDS, 'status') if key in stage}


def _stage_alias_claims(record: dict, kind: str, name: str) -> list[dict]:
    """Keep each known alias's identifiers and budget fields, without copying credentials."""
    media = record.get('media')
    if media is None:
        media = {}
    if not isinstance(media, dict):
        raise StateInvalid('MIGRATION_LEGACY_STAGE_ALIAS_INVALID')
    aliases = [(name, record.get(name)), ('media.' + name, media.get(name))]
    if kind != name:
        aliases.append(('media.' + kind, media.get(kind)))
    claims = []
    for location, stage in aliases:
        if stage is None or stage == {}:
            continue
        if not isinstance(stage, dict):
            raise StateInvalid('MIGRATION_LEGACY_STAGE_ALIAS_INVALID')
        claim = _stage_claim(stage)
        if claim:
            public_evidence(claim)
            _budget_floor({}, {key: claim[key] for key in BUDGET_FIELDS if key in claim})
            claims.append({'location': location, 'claim': claim})
    return claims


def _record_unresolved_youtube(migration: dict, unresolved: dict, source_claim: dict) -> None:
    for kind, name in [('overview', 'long_video'), ('short', 'short')]:
        for row in unresolved['stage_alias_claims'][name]:
            stage = row['claim']
            if stage.get('youtube_id'):
                migration['observed_youtube_ids'].setdefault(stage['youtube_id'], []).append({
                    'origin': 'controller', 'source_claim': copy.deepcopy(source_claim),
                    'kind': kind, 'item_id': stage.get('item_id'),
                    'stage_alias': row['location'],
                    'legacy_record_sha256': unresolved['legacy_record_sha256']})


def _unresolved_record(record: dict) -> dict:
    article = record.get('article') or {}
    aliases = {name: _stage_alias_claims(record, kind, name)
               for kind, name in [('overview', 'long_video'), ('short', 'short')]}
    return {'legacy_record_sha256': digest(record), 'slot': article.get('published_date') or record.get('cycle'),
            'article': {key: copy.deepcopy(article[key]) for key in
                        ('slug', 'published_date', 'quality_content_sha256', 'pr_number', 'run_id', 'provider_id', 'status')
                        if key in article},
            'stages': {name: copy.deepcopy(rows[0]['claim']) if rows else {}
                       for name, rows in aliases.items()},
            'stage_alias_claims': aliases}


def _identity(source: dict) -> SourceIdentity:
    return SourceIdentity(source['date'], source['slug'], source['content_sha256'])


def _post_freeze_sources(controller, current_sources, now, boundary):
    """Validate complete reviewed dispositions, never choose a daily owner.

    Freeze-day publications may have completed after the legacy snapshot. Every
    exact source in the inclusive window is either explicitly adopted or retained
    as excluded evidence. Dates bound eligibility; only reviewed keys bind slots.
    """
    frozen = controller.get('cycle')
    if frozen is None and boundary is None: return []
    SlotIdentity(frozen)
    cutover = datetime.fromisoformat(now).astimezone(ZoneInfo('Asia/Jerusalem')).date().isoformat()
    if frozen > cutover:
        raise StateInvalid('MIGRATION_POST_FREEZE_BOUNDARY_INVALID_OR_AMBIGUOUS')
    sources = {key:source for key,source in current_sources.items() if frozen <= source['date'] <= cutover}
    if boundary is None:
        # Existing exact, uniquely represented legacy records retain the old
        # import contract. Unbound freeze/post-freeze sources require review.
        represented = set()
        for record in [controller, *(controller.get('backlog') or [])]:
            article = record.get('article') or {}
            matches = [key for key,source in sources.items() if
                       source['date'] == (article.get('published_date') or record.get('cycle'))
                       and source['slug'] == article.get('slug')]
            if len(matches) == 1: represented.update(matches)
        if set(sources)-represented: raise StateInvalid('MIGRATION_POST_FREEZE_REVIEW_REQUIRED')
        return []
    required = {'frozen_cycle','cutover_slot','adopted_source_keys','excluded_source_keys'}
    if not isinstance(boundary,dict) or set(boundary) != required:
        raise StateInvalid('MIGRATION_POST_FREEZE_BOUNDARY_INVALID_OR_AMBIGUOUS')
    adopted, excluded = boundary['adopted_source_keys'], boundary['excluded_source_keys']
    if (boundary['frozen_cycle'] != frozen or boundary['cutover_slot'] != cutover
            or any(not isinstance(keys,list) or not all(isinstance(key,str) for key in keys)
                   or keys != sorted(set(keys)) for keys in (adopted,excluded))
            or set(adopted)&set(excluded) or set(adopted)|set(excluded) != set(sources)
            or len({sources[key]['date'] for key in adopted}) != len(adopted)):
        raise StateInvalid('MIGRATION_POST_FREEZE_BOUNDARY_INVALID_OR_AMBIGUOUS')
    return sorted((sources[key] for key in adopted),key=lambda source:source['date'])


def prepare_migration(*, controller: dict, controller_sha: str, main_sha: str,
                      sources: list[dict], artifacts: list[dict], now: str, capability_sealer=None,
                      historical_sources: list[dict] | None = None, retained_evidence: dict | None = None,
                      post_freeze_boundary: dict | None = None,
                      source_git_paths: dict | None = None) -> dict:
    timestamp(now); require_sha(controller_sha, 40); require_sha(main_sha, 40)
    if controller.get('schema_version') != 5:
        raise StateInvalid('Migration input must be the explicitly inspected legacy schema')
    if source_git_paths is not None and not isinstance(source_git_paths,dict):
        raise StateInvalid('MIGRATION_EXACT_SOURCE_GIT_PATHS_REQUIRED')
    state = new_state()
    migration = state['migration']
    migration.update(status='prepared', controller_sha256=digest(controller), controller_blob_sha=controller_sha,
        main_sha=main_sha, prepared_at=now, observed_youtube_ids={}, legacy_stage_budgets={}, artifacts=[],
        legacy_stage_claims={}, unresolved_controller_records=[])
    authoritative, source_origins = {}, {}
    for source in sources:
        identity = _identity(source)
        if text_hash(source['body']) != identity.content_sha256 or identity.key in authoritative:
            raise StateInvalid('Migration requires unique independently fetched exact source bodies')
        authoritative[identity.key] = copy.deepcopy(source)
        source_origins[identity.key] = {'commit_sha': main_sha, 'path':
            source_git_paths.get(identity.key) if source_git_paths is not None else 'src/data/posts.json'}
    if source_git_paths is not None and (set(source_git_paths) != set(authoritative) or
            any(path not in {'src/data/posts.json','src/data/postsRecent.json'} for path in source_git_paths.values())):
        raise StateInvalid('MIGRATION_EXACT_SOURCE_GIT_PATHS_REQUIRED')
    # Historical source bodies explain old uploads; only current-main sources
    # may establish the active daily binding. The caller must read these exact
    # Git blobs and verify main ancestry before providing the provenance.
    current_sources = copy.deepcopy(authoritative)
    catchup = _post_freeze_sources(controller,current_sources,now,post_freeze_boundary)
    for historical in historical_sources or []:
        require_sha(historical['commit_sha'], 40); require_sha(historical['blob_sha'], 40)
        path = historical.get('path', 'src/data/posts.json')
        if path not in {'src/data/posts.json', 'src/data/postsRecent.json'}:
            raise StateInvalid('MIGRATION_HISTORICAL_SOURCE_PATH_INVALID')
        source = historical['source']; identity = _identity(source)
        if text_hash(source['body']) != identity.content_sha256:
            raise StateInvalid('Historical Git source body does not match its exact identity')
        if identity.key in authoritative:
            if authoritative[identity.key] != source:
                raise StateInvalid('One source hash has conflicting metadata; explicit adjudication required')
            continue
        authoritative[identity.key] = copy.deepcopy(source)
        source_origins[identity.key] = {key: historical[key] for key in ('commit_sha', 'blob_sha')}
        source_origins[identity.key]['path'] = path
    migration['source_git_origins'] = copy.deepcopy(source_origins)
    expected_items = {}
    records = [(controller, None), *((record, None) for record in (controller.get('backlog') or []))]
    targeted = controller.get('targeted_media_recovery')
    if targeted is not None:
        if not isinstance(targeted, dict):
            raise StateInvalid('Malformed targeted media recovery claim')
        # Targeted recovery bypasses the daily article cycle. Its root media
        # belongs only to the independently matched full source, never the
        # unrelated in-progress daily article PR or the current cycle date.
        daily = copy.deepcopy(controller)
        for name in ('long_video', 'short', 'media'):
            daily.pop(name, None)
        records[0] = (daily, None)
        source_claim = {name: targeted.get(name) for name in ('slug', 'content_sha256')}
        matches = [source for source in authoritative.values()
                   if source['slug'] == source_claim['slug'] and source['content_sha256'] == source_claim['content_sha256']]
        if len(matches) != 1:
            unresolved = _unresolved_record(controller)
            unresolved.update(failure_class='LEGACY_TARGETED_SOURCE_UNRESOLVED', source_claim=source_claim)
            state['quarantine'].append(unresolved)
            _record_unresolved_youtube(migration, unresolved, source_claim)
        else:
            source = matches[0]
            media_record = {name: copy.deepcopy(controller[name]) for name in ('long_video', 'short', 'media') if name in controller}
            media_record['article'] = {'slug': source['slug'], 'published_date': source['date'],
                                       'quality_content_sha256': source['content_sha256']}
            records.append((media_record, source))
    for record, exact_source in records:
        article = record.get('article') or {}
        slot = article.get('published_date') or record.get('cycle')
        slug = article.get('slug')
        matches = [(key, source) for key, source in current_sources.items() if source['date'] == slot and source['slug'] == slug]
        if not matches and exact_source is None:
            unresolved = _unresolved_record(record)
            if article or any(unresolved['stage_alias_claims'].values()):
                migration['unresolved_controller_records'].append(unresolved)
            if slug or any(any(row['claim'].get(field) for field in STAGE_IDS)
                           for aliases in unresolved['stage_alias_claims'].values() for row in aliases):
                state['quarantine'].append({'failure_class': 'LEGACY_SOURCE_UNRESOLVED', 'slot': slot, 'slug': slug,
                                            **unresolved})
            _record_unresolved_youtube(migration, unresolved, {'slot': slot, 'slug': slug})
            continue
        if len(matches) > 1:
            raise StateInvalid('Ambiguous authoritative migration slot/source')
        source = matches[0][1] if matches else exact_source
        identity = _identity(source)
        if matches:
            active = state['slots'].get(identity.slot, {}).get('source_key')
            if active and active != identity.key:
                raise StateInvalid('Legacy records disagree about the adopted daily article')
            state = bind_source(state, identity, now=now, previous_source_key=active)
            migration = state['migration']
            state['slots'][identity.slot]['complete'] = False
        quality_hash = article.get('quality_content_sha256')
        versions = sorted(key for key, candidate in authoritative.items()
                          if candidate['date'] == identity.slot and candidate['slug'] == identity.slug)
        if not quality_hash and len(versions) > 1:
            # A legacy record without an exact content hash cannot distinguish
            # historical media from a revised article on the same URL. Preserve
            # claims and budgets verbatim, but assign no target or retry budget
            # to a guessed version. The existing slot/slug quarantine blocks
            # media effects on BOTH versions until explicit adjudication.
            unresolved = _unresolved_record(record)
            migration['unresolved_controller_records'].append(copy.deepcopy(unresolved))
            state['quarantine'].append({**unresolved, 'failure_class': 'LEGACY_SOURCE_UNRESOLVED',
                                        'reason': 'LEGACY_SOURCE_VERSION_AMBIGUOUS',
                                        'slot': identity.slot, 'slug': identity.slug,
                                        'candidate_source_keys': versions})
            _record_unresolved_youtube(migration, unresolved, {'slot': identity.slot, 'slug': identity.slug})
            continue
        quality_hash = quality_hash or identity.content_sha256
        require_sha(quality_hash)
        claimed_source = SourceIdentity(identity.slot, identity.slug, quality_hash)
        for kind, legacy_name in [('overview', 'long_video'), ('short', 'short')]:
            aliases = _stage_alias_claims(record, kind, legacy_name)
            if len({digest(row['claim']) for row in aliases}) > 1:
                raise StateInvalid('MIGRATION_LEGACY_STAGE_ALIAS_AMBIGUOUS')
            stage = aliases[0]['claim'] if aliases else {}
            target = MediaIdentity(claimed_source, kind)
            budget = {name: copy.deepcopy(stage[name]) for name in BUDGET_FIELDS if name in stage}
            budgets = migration['legacy_stage_budgets']
            budgets[target.key] = _budget_floor(budgets.get(target.key, {}), budget)
            if any(stage.get(name) for name in STAGE_IDS):
                migration['legacy_stage_claims'].setdefault(target.key, []).append({'target': target.to_dict(), **_stage_claim(stage)})
            if stage.get('item_id'):
                expected = MediaIdentity(claimed_source, kind).to_dict()
                if stage['item_id'] in expected_items and expected_items[stage['item_id']] != expected:
                    raise StateInvalid('One legacy item is claimed by multiple source/kind stages')
                expected_items[stage['item_id']] = expected
            if stage.get('youtube_id'):
                migration['observed_youtube_ids'].setdefault(stage['youtube_id'], []).append({
                    'origin': 'controller', 'target': MediaIdentity(claimed_source, kind).to_dict(), 'item_id': stage.get('item_id')})
    # Adoption grants observation/scheduling identity only. No article/media
    # receipt, worker ownership, provider intent or public completion is invented.
    for source in catchup:
        identity = _identity(source)
        active = state['slots'].get(identity.slot,{}).get('source_key')
        if active is not None and active != identity.key:
            raise StateInvalid('MIGRATION_POST_FREEZE_BINDING_CONFLICT')
        state = bind_source(state,identity,now=now,previous_source_key=active)
        state['slots'][identity.slot]['complete'] = False
    migration = state['migration']
    if post_freeze_boundary is not None:
        boundary_sha = digest(post_freeze_boundary)
        candidates = {key:source for key,source in current_sources.items()
                      if post_freeze_boundary['frozen_cycle'] <= source['date'] <= post_freeze_boundary['cutover_slot']}
        migration['post_freeze_adoption'] = {'boundary':copy.deepcopy(post_freeze_boundary),
            'boundary_sha256':boundary_sha, 'candidates':{key:_identity(source).to_dict()
                for key,source in sorted(candidates.items())}}
        for key in post_freeze_boundary['excluded_source_keys']:
            source = candidates[key]; identity = _identity(source)
            active = state['slots'].get(identity.slot,{}).get('source_key')
            if active == key: raise StateInvalid('MIGRATION_POST_FREEZE_BINDING_CONFLICT')
            state['quarantine'].append({'failure_class':'REVIEWED_MIGRATION_SOURCE_EXCLUDED',
                'target':identity.to_dict(), 'origin':source_origins[key], 'boundary_sha256':boundary_sha,
                'adopted_source_key':active, 'candidate_source_keys':sorted(k for k,s in candidates.items()
                                                                         if s['date']==source['date'])})
    groups, sealed = {}, {}
    for artifact in artifacts:
        require_sha(artifact['archive_sha256'])
        if type(artifact['artifact_id']) is not int or artifact['artifact_id'] <= 0 or not artifact.get('run_id'):
            raise StateInvalid('Legacy archive must have an exact service ID/digest/producer')
        origin = {key: artifact[key] for key in ('artifact_id', 'archive_sha256', 'run_id')}
        migration['artifacts'].append(origin)
        for original in artifact['items']:
            item_id = original.get('id')
            candidate = {'origin': origin, 'item_id': item_id, 'legacy_item_sha256': digest(original)}
            if original.get('youtube_id'):
                migration['observed_youtube_ids'].setdefault(original['youtube_id'], []).append(copy.deepcopy(candidate))
            try:
                unresolved_reason = 'invalid_source_or_kind'
                source_identity = _identity(original['source'])
                kind = {value: key for key, value in ITEM_TYPES.items()}[original['type']]
                target = MediaIdentity(source_identity, kind)
                candidate['target'] = target.to_dict()
                if original.get('youtube_id'):
                    migration['observed_youtube_ids'][original['youtube_id']][-1]['target'] = target.to_dict()
                unresolved_reason = 'exact_git_source_missing'
                source = authoritative[source_identity.key]
                unresolved_reason = 'controller_worker_identity_disagreement'
                if item_id in expected_items and expected_items[item_id] != target.to_dict():
                    raise ValueError('Controller/worker identity disagreement')
                for field in ('id', 'slug', 'date', 'title', 'category', 'subcategory', 'excerpt', 'canonical_url', 'content_sha256'):
                    if field in original['source'] and original['source'][field] != source[field]:
                        unresolved_reason = 'source_metadata_changed:' + field
                        raise ValueError('Legacy source metadata differs from exact Git source')
                item = {name: copy.deepcopy(value) for name, value in original.items() if name not in VOLATILE}
                capabilities = {}
                if item.get('upload_session_uri'):
                    if capability_sealer is None:
                        state['quarantine'].append({'failure_class': 'LEGACY_UPLOAD_CAPABILITY_REQUIRES_SEALING', **candidate})
                        continue
                    uri = item.pop('upload_session_uri')
                    cache_key = (target.key, digest(uri))
                    if cache_key not in sealed:
                        sealed[cache_key] = capability_sealer(uri, target)
                    envelope = sealed[cache_key]
                    reference = digest(envelope)
                    item['upload_capability_sha256'] = reference
                    capabilities[reference] = envelope
                else:
                    item.pop('upload_session_uri', None)
                item['source'] = copy.deepcopy(source)
                public_evidence(item)
            except StateInvalid:
                raise
            except (ValueError, KeyError, TypeError):
                state['quarantine'].append({'failure_class': 'LEGACY_IDENTITY_UNRESOLVED', 'reason': unresolved_reason, **candidate})
                continue
            if original.get('youtube_id'):
                migration['observed_youtube_ids'][original['youtube_id']][-1]['target'] = target.to_dict()
            candidate.update(target=target.to_dict(), item=item, capabilities=capabilities)
            groups.setdefault(target.key, []).append(candidate)
    for key, candidates in groups.items():
        target_data = candidates[0]['target']
        source = authoritative[_identity(candidates[0]['item']['source']).key]
        identity = _identity(source); target = MediaIdentity(identity, target_data['kind'])
        # Untracked historical uploads still need an immutable ownership registry;
        # they do not become scheduled backlog or acquire an active slot binding.
        state['sources'].setdefault(identity.key, {'identity': identity.to_dict(), 'adopted_at': now, 'article': {}})
        state['items'].setdefault(key, {'identity': target_data, 'phase': None, 'receipts': {}})
        uploaded = [candidate for candidate in candidates if candidate['item'].get('youtube_id')]
        video_ids = {candidate['item']['youtube_id'] for candidate in uploaded}
        if len(video_ids) > 1:
            state['quarantine'].append({'failure_class': 'DUPLICATE_UPLOAD', 'target': target_data,
                                        'youtube_ids': sorted(video_ids)})
            continue
        selected = uploaded if uploaded else candidates
        variants = {digest(candidate['item']): candidate for candidate in selected}
        if len(variants) != 1:
            state['quarantine'].append({'failure_class': 'LEGACY_MEDIA_AMBIGUOUS', 'target': target_data,
                                        'item_sha256': sorted(variants)})
            continue
        candidate = next(iter(variants.values()))
        evidence = {'sequence': 1, 'item': candidate['item'], 'capabilities': candidate['capabilities'], 'legacy_import': {
            'origins': [{**row['origin'], 'legacy_item_sha256': row['legacy_item_sha256'], 'item_id': row['item_id']}
                        for row in selected], 'item_sha256': digest(candidate['item']),
            'controller_blob_sha': controller_sha, 'verified_source_sha256': identity.content_sha256}}
        evidence['legacy_import']['source_git_origin'] = source_origins[identity.key]
        state['items'][key]['receipts']['legacy:' + digest(evidence)] = evidence
    # A controller-only provider/upload claim is not permission to start anew.
    # Even an otherwise valid archive cannot hide a conflicting remote identity.
    for key, claims in migration['legacy_stage_claims'].items():
        receipts = state['items'].get(key, {}).get('receipts', {}).values()
        baselines = [row['item'] for row in receipts if row.get('legacy_import')]
        for claim in claims:
            ids = {('id' if name == 'item_id' else name): claim[name]
                   for name in ('item_id', 'source_id', 'task_id', 'artifact_id', 'youtube_id') if claim.get(name)}
            if not baselines or not any(all(item.get(name) == value for name, value in ids.items()) for item in baselines):
                state['quarantine'].append({'failure_class': 'LEGACY_STAGE_EVIDENCE_UNRESOLVED',
                                            'target': claim['target'], 'claim_sha256': digest(claim)})
    state['audit'].append({'at': now, 'event': 'legacy_migration_prepared', 'controller_blob_sha': controller_sha,
                           'public_completion_inferred': False})
    validate_state(state)
    return preserve_closed_evidence(state, retained_evidence) if retained_evidence is not None else state


def _union(old, fresh):
    result = copy.deepcopy(old)
    seen = {digest(row) for row in result}
    for row in fresh:
        if digest(row) not in seen:
            result.append(copy.deepcopy(row)); seen.add(digest(row))
    return result


def _budget_floor(old, fresh):
    """Merge cumulative counters without resetting them or guessing metadata.

    Watchdog identifiers and timestamps are not counters. Conflicting values
    require adjudication rather than manufacturing a combined watchdog state.
    """
    def count(value):
        if type(value) is not int or value < 0:
            raise StateInvalid('MIGRATION_LEGACY_BUDGET_INVALID')
        return value

    def merge(a, b, mode):
        if not isinstance(a, dict) or not isinstance(b, dict):
            raise StateInvalid('MIGRATION_LEGACY_BUDGET_INVALID')
        result = {}
        for key in sorted(a.keys() | b.keys()):
            if not isinstance(key, str):
                raise StateInvalid('MIGRATION_LEGACY_BUDGET_INVALID')
            values = [row[key] for row in (a, b) if key in row]
            if mode == 'root' and key == 'failure_count_by_type':
                result[key] = merge(values[0], values[-1], 'counts')
            elif mode == 'root' and key == 'watchdog':
                result[key] = merge(values[0], values[-1], 'watchdog')
            elif (mode == 'counts' or
                  mode == 'root' and key in BUDGET_FIELDS or
                  mode == 'watchdog' and key in {'recovery_count', 'nudge_count', 'worker_restart_count'}):
                result[key] = max(count(value) for value in values)
            else:
                if mode == 'root':
                    raise StateInvalid('MIGRATION_LEGACY_BUDGET_INVALID')
                if any(digest(value) != digest(values[0]) for value in values):
                    raise StateInvalid('MIGRATION_LEGACY_BUDGET_METADATA_CONFLICT')
                result[key] = copy.deepcopy(values[0])
        return result

    result = merge(old, fresh, 'root')
    public_evidence(result)
    return result


def preserve_closed_evidence(fresh: dict, closed: dict) -> dict:
    """Carry reviewed history forward without importing old scheduling authority.

    Receipt bytes and adjudications are immutable. A fresh conflicting baseline
    is retained as evidence and quarantined, never selected over the closed one.
    The caller must independently bind this exact closed-state digest to review.
    """
    validate_state(closed); public_evidence(closed)
    if (closed['migration'].get('status') != 'prepared' or closed['commands'] or
            closed['incidents'] or 'handover' in closed or
            any(row.get('phase') is not None for row in closed['items'].values())):
        raise StateInvalid('RETAINED_EVIDENCE_MUST_NOT_IMPORT_ACTIVE_AUTHORITY')
    result = copy.deepcopy(fresh)
    migration = result['migration']
    migration['retained_evidence'] = {'state_sha256': digest(closed),
        'migration': copy.deepcopy(closed['migration']), 'audit': copy.deepcopy(closed['audit']),
        'slots': copy.deepcopy(closed['slots'])}
    migration['refreshed_receipts'] = {}
    migration['refreshed_source_git_origins'] = copy.deepcopy(migration.get('source_git_origins', {}))
    for key, source in closed['sources'].items():
        result['sources'].setdefault(key, copy.deepcopy(source))
    result['quarantine'] = _union(closed['quarantine'], result['quarantine'])
    for key, row in closed['items'].items():
        newer = result['items'].get(key)
        if newer is not None and newer != row:
            migration['refreshed_receipts'][key] = copy.deepcopy(newer)
            old_items = {digest(r['item']) for r in row['receipts'].values() if r.get('legacy_import')}
            new_items = {digest(r['item']) for r in newer['receipts'].values() if r.get('legacy_import')}
            if new_items != old_items:
                result['quarantine'].append({'failure_class': 'LEGACY_REFRESH_CONFLICT',
                    'target': row['identity'], 'retained_sha256': digest(row), 'fresh_sha256': digest(newer)})
        result['items'][key] = copy.deepcopy(row)
    for field in ('observed_youtube_ids', 'legacy_stage_claims'):
        for key, rows in closed['migration'].get(field, {}).items():
            if field == 'observed_youtube_ids':
                old_targets = {digest(row['target']) for row in rows if row.get('target')}
                for row in migration[field].get(key, []):
                    if row.get('target') and old_targets and digest(row['target']) not in old_targets:
                        result['quarantine'].append({'failure_class':'LEGACY_REFRESH_IDENTITY_CONFLICT',
                            'target':copy.deepcopy(row['target']), 'youtube_id':key,
                            'retained_claims_sha256':digest(rows), 'fresh_claim_sha256':digest(row)})
            migration[field][key] = _union(rows, migration[field].get(key, []))
    for key, budget in closed['migration'].get('legacy_stage_budgets', {}).items():
        migration['legacy_stage_budgets'][key] = _budget_floor(budget, migration['legacy_stage_budgets'].get(key, {}))
    for field in ('artifacts', 'unresolved_controller_records'):
        migration[field] = _union(closed['migration'].get(field, []), migration.get(field, []))
    migration['source_git_origins'] = {**migration['source_git_origins'], **copy.deepcopy(closed['migration'].get('source_git_origins', {}))}
    validate_state(result); public_evidence(result)
    return result
