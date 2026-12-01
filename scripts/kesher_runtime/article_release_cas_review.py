"""Article-only journal transition and Git multi-ref CAS planning (review only).

No activation, bootstrap, live writes, provider calls, or publication authority.
The future protected gateway must read actual native facts, own the approved
fence, persist the plan by native CAS, and independently read it back BEFORE
sending a single provider effect. Never retry an uncertain claim/effect.
"""
from __future__ import annotations

import hashlib
import re
from copy import deepcopy

from .article_only_release_review import REPO, SCOPE, proposal_id, require
from .github_only_owner_store import REF
from .handover_github import UPDATE_REFS
from .identity import SourceIdentity, canonical_json, digest, identity_from_dict, require_sha

PATH = '.kesher-controller/article-only-release-review.json'
SCHEMA = 'kesher-article-only-cas-review-v1'
_RUN = re.compile(r'[1-9][0-9]*:1')


def _git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def _journal(document, policy_sha, epoch):
    require_sha(policy_sha)
    require(isinstance(epoch, str) and bool(epoch) and len(epoch) <= 128,
            'ARTICLE_JOURNAL_EPOCH_INVALID')
    require(isinstance(document, dict)
            and set(document) == {'schema', 'repo', 'policy_sha256', 'epoch', 'entries'}
            and document['schema'] == SCHEMA and document['repo'] == REPO
            and document['policy_sha256'] == policy_sha and document['epoch'] == epoch
            and isinstance(document['entries'], dict)
            and set(document['entries']) <= set(SCOPE.values()),
            'ARTICLE_JOURNAL_SCOPE_INVALID')
    for slug, row in document['entries'].items():
        require(isinstance(row, dict) and set(row) == {'merge'},
                'ARTICLE_JOURNAL_ENTRY_INVALID')
        for op, item in row.items():
            require(isinstance(item, dict)
                    and set(item) == {'proposal_sha256', 'source', 'main_sha',
                                      'request_sha256', 'run', 'phase'}
                    and isinstance(item['source'], dict)
                    and isinstance(identity_from_dict(item['source']), SourceIdentity)
                    and item['source']['slug'] == slug
                    and isinstance(item['run'], str) and _RUN.fullmatch(item['run'])
                    and item['phase'] == 'CLAIMED',
                    'ARTICLE_JOURNAL_ENTRY_INVALID')
            require_sha(item['proposal_sha256'])
            require_sha(item['main_sha'], 40)
            require_sha(item['request_sha256'])
            # No transition, deletion, reset, or provider receipt is accepted here.
    return document


def reserve_review_claim(document, proposal, operation, request, *, epoch,
                         main_sha, run):
    """Plan one immutable intent, keyed by canonical slug + operation.

    A new proposal, head, or run cannot re-open an unresolved claim for the
    same canonical source. Exact repeat means OBSERVE_ONLY, never SEND_AGAIN.
    Deploy is deliberately not implemented here: it requires independent
    observed merge and artifact admission in a separately reviewed adapter.
    """
    pid = proposal_id(proposal)
    policy = proposal['policy_sha256']
    _journal(document, policy, epoch)
    require_sha(main_sha, 40)
    require(operation == 'merge', 'ARTICLE_DEPLOY_ADAPTER_NOT_ADMITTED')
    require(main_sha == proposal['base_sha']
            and isinstance(run, str) and _RUN.fullmatch(run),
            'ARTICLE_JOURNAL_RUN_OR_BASE_INVALID')
    exact = {'method': 'PUT',
             'path': f'/repos/{REPO}/pulls/{proposal["pr"]}/merge',
             'body': {'sha': proposal['head_sha'], 'merge_method': 'merge'}}
    require(request == exact, 'ARTICLE_JOURNAL_REQUEST_INVALID')
    slug = proposal['source']['slug']
    entry = {'proposal_sha256': pid, 'source': deepcopy(proposal['source']),
             'main_sha': main_sha, 'request_sha256': digest(request),
             'run': run, 'phase': 'CLAIMED'}
    previous = document['entries'].get(slug, {}).get(operation)
    if previous is not None:
        # The original run is not required for observation, but a different
        # proposal, source, base or request is a hold, not a new reservation.
        require(all(previous[k] == entry[k] for k in entry if k != 'run'),
                'ARTICLE_PRIOR_INTENT_UNRESOLVED')
        return 'OBSERVE_ONLY', deepcopy(document)
    out = deepcopy(document)
    out['entries'][slug] = {'merge': entry}
    return 'CLAIM_REQUIRED', out


def prepare_ref_cas(*, document, proposed, proposal, request, epoch, main_sha,
                    run, repo_id, state_sha, old_commit, new_commit, old_tree, new_tree):
    """Build native atomic main+state CAS input from observed Git facts.

    Pure request planner, NEVER sends it. The old/new complete recursive tree
    observations must differ only at the exact journal path. Git commit must
    have the observed state as its sole parent. The actual gateway must obtain
    all facts afresh through the independent trusted GitHub transport.
    """
    decision, expected = reserve_review_claim(
        document, proposal, 'merge', request, epoch=epoch, main_sha=main_sha, run=run)
    require(decision == 'CLAIM_REQUIRED' and expected == proposed,
            'ARTICLE_JOURNAL_TRANSITION_INVALID')
    require(isinstance(repo_id, str) and bool(repo_id), 'ARTICLE_REPO_ID_MISSING')
    require_sha(state_sha, 40)
    require(isinstance(old_commit, dict) and old_commit.get('sha') == state_sha
            and isinstance(old_commit.get('tree'), dict), 'ARTICLE_STATE_OLD_COMMIT_MISMATCH')
    require(isinstance(new_commit, dict), 'ARTICLE_STATE_COMMIT_INVALID')
    sha = new_commit.get('sha')
    require_sha(sha, 40)
    parents = new_commit.get('parents')
    require(sha != state_sha and isinstance(parents, list) and len(parents) == 1
            and isinstance(parents[0], dict) and parents[0].get('sha') == state_sha,
            'ARTICLE_STATE_COMMIT_PARENT_CHANGED')

    def entries(tree):
        require(isinstance(tree, dict) and tree.get('truncated') is False
                and isinstance(tree.get('tree'), list), 'ARTICLE_STATE_TREE_INCOMPLETE')
        require_sha(tree.get('sha'), 40)
        out = {}
        for item in tree['tree']:
            require(isinstance(item, dict) and isinstance(item.get('path'), str)
                    and item['path'] not in out, 'ARTICLE_STATE_TREE_INVALID')
            require_sha(item.get('sha'), 40)
            # Compare complete tree entries, including empty directories,
            # symlinks and submodules. Only the journal's ancestor tree hash
            # can legitimately change.
            kind, mode = item.get('type'), item.get('mode')
            require((kind, mode) in {('tree', '040000'), ('blob', '100644'),
                    ('blob', '100755'), ('blob', '120000'), ('commit', '160000')},
                    'ARTICLE_STATE_TREE_INVALID')
            ancestor = kind == 'tree' and PATH.startswith(item['path'] + '/')
            out[item['path']] = (kind, mode, None if ancestor else item['sha'])
        return out

    old, new = entries(old_tree), entries(new_tree)
    require(old_commit['tree'].get('sha') == old_tree['sha'],
            'ARTICLE_STATE_OLD_COMMIT_MISMATCH')
    require(isinstance(new_commit.get('tree'), dict)
            and new_commit['tree'].get('sha') == new_tree['sha'],
            'ARTICLE_STATE_TREE_COMMIT_MISMATCH')
    require(old.get(PATH) == ('blob', '100644', _git_blob((canonical_json(document)+'\n').encode()))
            and new.get(PATH) == ('blob', '100644', _git_blob((canonical_json(proposed)+'\n').encode())),
            'ARTICLE_STATE_BLOB_CHANGED')
    require({k: v for k, v in old.items() if k != PATH}
            == {k: v for k, v in new.items() if k != PATH},
            'ARTICLE_STATE_OTHER_PATH_CHANGED')
    mutation_id = digest({'main': main_sha, 'before': state_sha, 'after': sha,
                          'proposal': proposal_id(proposal)})
    return {'query': UPDATE_REFS, 'variables': {'input': {
        'repositoryId': repo_id, 'clientMutationId': mutation_id,
        'refUpdates': [
            {'name': 'refs/heads/main', 'beforeOid': main_sha,
             'afterOid': main_sha, 'force': False},
            {'name': 'refs/heads/'+REF, 'beforeOid': state_sha,
             'afterOid': sha, 'force': False},
        ]}}}
