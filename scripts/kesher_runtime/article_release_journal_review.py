"""Native GitHub persistence primitive for the proposed article-only route.

Unwired review candidate. No bootstrap, activation, merge, deploy, provider
call or live CLI. The administrator's independently reviewed transport and
access boundary are mandatory. A returned claim is NOT release authorization.
"""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass

from .article_only_release_review import REPO, require
from .article_release_cas_review import (
    PATH, REF, _git_blob, _journal, prepare_ref_cas, reserve_review_claim,
)
from .github import GitHubError, _unique_object
from .identity import canonical_json, require_sha
from .state import StateConflict


@dataclass(frozen=True)
class JournalSnapshot:
    main_sha: str
    state_sha: str
    tree_sha: str
    blob_sha: str
    encoded: str

    @property
    def document(self):
        return json.loads(self.encoded, object_pairs_hook=_unique_object)


class NativeReviewJournal:
    """Persist one merge claim via native CAS, never send the merge itself.

    The access guard must be supplied by an independently installed authority.
    It is not implemented by this module, nor is a callback's existence proof
    of native fencing. No production entrypoint instantiates this class.
    """

    def __init__(self, github, *, access_guard, policy_sha, epoch):
        require(callable(access_guard), 'ARTICLE_JOURNAL_GUARD_REQUIRED')
        require_sha(policy_sha)
        self.github, self.guard = github, access_guard
        self.policy_sha, self.epoch = policy_sha, epoch
        self.api = '/repos/' + REPO

    def _guard(self):
        # The independently reviewed boundary must refuse or raise on drift.
        require(self.guard(repo=REPO, policy_sha256=self.policy_sha,
                           epoch=self.epoch) is None,
                'ARTICLE_JOURNAL_GUARD_INVALID')

    def _ref(self, name):
        row = self.github.request('GET', self.api+'/git/ref/heads/'+name)
        require(row.get('ref') == 'refs/heads/'+name
                and row['object'].get('type') == 'commit',
                'ARTICLE_JOURNAL_REF_INVALID')
        sha = row['object']['sha']
        require_sha(sha, 40)
        return sha

    def _commit(self, sha):
        row = self.github.request('GET', self.api+'/git/commits/'+sha)
        require(row.get('sha') == sha, 'ARTICLE_JOURNAL_COMMIT_INVALID')
        require_sha(row['tree']['sha'], 40)
        return row

    def _tree(self, sha):
        row = self.github.request('GET', self.api+'/git/trees/'+sha+'?recursive=1')
        require(row.get('sha') == sha and row.get('truncated') is False
                and isinstance(row.get('tree'), list), 'ARTICLE_JOURNAL_TREE_INVALID')
        return row

    def load(self, *, main_sha):
        require_sha(main_sha, 40)
        self._guard()
        require(self._ref('main') == main_sha, 'ARTICLE_JOURNAL_MAIN_CHANGED')
        state = self._ref(REF)
        commit = self._commit(state)
        tree = self._tree(commit['tree']['sha'])
        entries = [item for item in tree['tree'] if item.get('path') == PATH]
        require(len(entries) == 1 and entries[0].get('mode') == '100644'
                and entries[0].get('type') == 'blob',
                'ARTICLE_JOURNAL_NOT_BOOTSTRAPPED_OR_INVALID')
        sha = entries[0]['sha']
        require_sha(sha, 40)
        blob = self.github.request('GET', self.api+'/git/blobs/'+sha)
        require(blob.get('sha') == sha and blob.get('encoding') == 'base64'
                and isinstance(blob.get('content'), str), 'ARTICLE_JOURNAL_BLOB_INVALID')
        raw = base64.b64decode(''.join(blob['content'].split()), validate=True)
        require(len(raw) <= 1_000_000 and blob.get('size') == len(raw)
                and _git_blob(raw) == sha, 'ARTICLE_JOURNAL_BLOB_INVALID')
        doc = json.loads(raw, object_pairs_hook=_unique_object)
        _journal(doc, self.policy_sha, self.epoch)
        encoded = canonical_json(doc)
        require(raw == (encoded+'\n').encode(), 'ARTICLE_JOURNAL_NONCANONICAL')
        self._guard()
        if self._ref('main') != main_sha or self._ref(REF) != state:
            raise StateConflict('ARTICLE_JOURNAL_SNAPSHOT_DRIFT')
        return JournalSnapshot(main_sha, state, tree['sha'], sha, encoded)

    def claim(self, loaded, proposal, request, *, run):
        require(isinstance(loaded, JournalSnapshot), 'ARTICLE_JOURNAL_SNAPSHOT_REQUIRED')
        require(proposal.get('policy_sha256') == self.policy_sha,
                'ARTICLE_JOURNAL_POLICY_MISMATCH')
        if self.load(main_sha=loaded.main_sha) != loaded:
            raise StateConflict('ARTICLE_JOURNAL_SNAPSHOT_DRIFT')
        args = dict(epoch=self.epoch, main_sha=loaded.main_sha, run=run)
        decision, proposed = reserve_review_claim(loaded.document, proposal, 'merge',
                                                  request, **args)
        if decision == 'OBSERVE_ONLY':
            return decision, loaded
        raw = (canonical_json(proposed)+'\n').encode()
        self._guard()
        blob = self.github.request('POST', self.api+'/git/blobs',
            {'content':base64.b64encode(raw).decode(), 'encoding':'base64'})['sha']
        require(blob == _git_blob(raw), 'ARTICLE_JOURNAL_WRITTEN_BLOB_MISMATCH')
        tree = self.github.request('POST', self.api+'/git/trees',
            {'base_tree':loaded.tree_sha,'tree':[{'path':PATH,'mode':'100644',
                                                 'type':'blob','sha':blob}]})['sha']
        require_sha(tree, 40)
        commit = self.github.request('POST', self.api+'/git/commits',
            {'message':'state: article-only review claim','tree':tree,
             'parents':[loaded.state_sha]})['sha']
        require_sha(commit, 40)
        old_commit = self._commit(loaded.state_sha)
        new_commit = self._commit(commit)
        old_tree = self._tree(loaded.tree_sha)
        new_tree = self._tree(tree)
        repo = self.github.request('GET', self.api)
        require(repo.get('full_name') == REPO, 'ARTICLE_JOURNAL_REPO_MISMATCH')
        cas = prepare_ref_cas(document=loaded.document, proposed=proposed,
            proposal=proposal, request=request, repo_id=repo.get('node_id'),
            state_sha=loaded.state_sha, old_commit=old_commit,
            new_commit=new_commit, old_tree=old_tree, new_tree=new_tree, **args)
        self._guard()
        if self._ref('main') != loaded.main_sha or self._ref(REF) != loaded.state_sha:
            raise StateConflict('ARTICLE_JOURNAL_PRE_CAS_DRIFT')
        # Exactly one CAS invocation. Never retry a lost acknowledgement.
        result = self.github.request('POST', '/graphql', cas)
        if result.get('errors'):
            raise StateConflict('ARTICLE_JOURNAL_CAS_REJECTED')
        if (result.get('data', {}).get('updateRefs', {}).get('clientMutationId')
                != cas['variables']['input']['clientMutationId']):
            raise GitHubError(None, 'Article journal CAS acknowledgement unknown',
                              uncertain=True)
        observed = self.load(main_sha=loaded.main_sha)
        if observed.state_sha != commit or observed.blob_sha != blob or observed.document != proposed:
            raise StateConflict('ARTICLE_JOURNAL_READBACK_CHANGED')
        return 'CLAIMED_REVIEW_ONLY', observed
