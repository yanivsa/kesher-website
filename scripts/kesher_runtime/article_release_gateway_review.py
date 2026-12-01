"""Compose native protected admission and durable claim for #1557.

This is an uninstalled review adapter, not the Schema-6 cutover host or an
alternative production authority. No merge, deployment, media mutation,
bootstrap, credential discovery, or live entrypoint. An independent native
boundary and approved policy must be supplied by the administrator.
"""
from __future__ import annotations

from .article_only_release_review import (
    ENVIRONMENT, REPO, _bound_pr, observe_native_admission, observe_native_merge,
    proposal_id, require,
)
from .article_release_journal_review import NativeReviewJournal
from .identity import digest, require_sha
from .state import StateConflict


class ArticleReleaseAdmission:
    """Bind a fresh protected review to the native source-scoped CAS journal.

    The administrator must separately attest the persistent authority
    boundary and trusted check producer. The access guard cannot be replaced
    by a configuration boolean or a caller-supplied approval receipt.
    A claim outcome never conveys permission to dispatch a provider effect.
    """

    def __init__(self, github, pages, *, access_guard, policy_sha, epoch,
                 root, verifier, anchors, check_app_id):
        require(type(check_app_id) is int and check_app_id > 0,
                'ARTICLE_TRUSTED_CHECK_APP_REQUIRED')
        self.github, self.pages = github, pages
        self.root, self.verifier, self.anchors = root, verifier, anchors
        self.check_app_id = check_app_id
        self.journal = NativeReviewJournal(github, access_guard=access_guard,
                                           policy_sha=policy_sha, epoch=epoch)

    def _admit(self, proposal, run_id):
        pid = proposal_id(proposal)
        require(proposal['policy_sha256'] == self.journal.policy_sha,
                'ARTICLE_JOURNAL_POLICY_MISMATCH')
        require(type(run_id) is int and run_id > 0,
                'ARTICLE_NATIVE_RUN_MISMATCH')
        self.journal._guard()
        report = observe_native_admission(
            proposal, github=self.github, pages=self.pages, root=self.root,
            verifier=self.verifier, anchors=self.anchors,
            check_app_id=self.check_app_id, expected_run_id=run_id)
        require(report['proposal_sha256'] == pid
                and report['approval'] == {
                    'proposal_sha256': pid, 'run_id': run_id,
                    'run_attempt': 1, 'environment': ENVIRONMENT,
                    'review_only': True}
                and report['firefly_evidence_sha256'] == proposal['firefly_evidence_sha256']
                and report['review_only'] is True
                and report['publication_authorized'] is False
                and report['contract_complete'] is False,
                'ARTICLE_ADMISSION_BINDING_CHANGED')
        self.journal._guard()
        return report

    def prepare_merge_claim(self, proposal, *, run_id):
        """Read native review, persist a one-time intent, recheck admission.

        No caller-supplied approval, request or snapshot is accepted. The
        journal stays claimed if post-CAS verification fails; never retry or
        clear a claim to compensate for uncertainty.
        """
        first = self._admit(proposal, run_id)
        loaded = self.journal.load(main_sha=proposal['base_sha'])
        status, saved = self.journal.claim(loaded, proposal, first['request'],
                                           run=f'{run_id}:1')
        if status == 'CLAIMED_REVIEW_ONLY':
            if self._admit(proposal, run_id) != first:
                raise StateConflict('ARTICLE_POSTCLAIM_ADMISSION_CHANGED')
            if self.journal.load(main_sha=proposal['base_sha']) != saved:
                raise StateConflict('ARTICLE_POSTCLAIM_JOURNAL_CHANGED')
        else:
            require(status == 'OBSERVE_ONLY', 'ARTICLE_UNKNOWN_CLAIM_RESULT')
        return {'status': status, 'proposal_sha256': proposal_id(proposal),
                'state_sha': saved.state_sha, 'journal_blob_sha': saved.blob_sha,
                'request_sha256': digest(first['request']),
                'publication_authorized': False, 'contract_complete': False,
                'review_only': True}

    def reconcile_merge(self, proposal):
        """Read a prior claim and actual GitHub merge, without sending anything.

        This observation is not a persisted settlement and does not admit a
        Pages request. A later reviewed deployment adapter must bind both.
        """
        pid = proposal_id(proposal)
        require(proposal['policy_sha256'] == self.journal.policy_sha,
                'ARTICLE_JOURNAL_POLICY_MISMATCH')
        self.journal._guard()
        main = self.journal._ref('main')
        saved = self.journal.load(main_sha=main)
        entry = saved.document['entries'].get(proposal['source']['slug'], {}).get('merge')
        expected_request = {
            'method': 'PUT', 'path': f'/repos/{REPO}/pulls/{proposal["pr"]}/merge',
            'body': {'sha': proposal['head_sha'], 'merge_method': 'merge'}}
        require(isinstance(entry, dict) and entry['proposal_sha256'] == pid
                and entry['source'] == proposal['source']
                and entry['main_sha'] == proposal['base_sha']
                and entry['request_sha256'] == digest(expected_request),
                'ARTICLE_OBSERVATION_NO_EXACT_INTENT')
        api = '/repos/'+REPO
        pr = self.github.request('GET', api+'/pulls/'+str(proposal['pr']))
        _bound_pr(proposal, pr)
        if pr.get('state') == 'open' and pr.get('merged') is False:
            if self.journal.load(main_sha=main) != saved:
                raise StateConflict('ARTICLE_MERGE_OBSERVATION_DRIFT')
            return {'status': 'OBSERVE_ONLY', 'proposal_sha256': pid,
                    'publication_authorized': False, 'contract_complete': False,
                    'review_only': True}
        sha = pr.get('merge_commit_sha')
        require_sha(sha, 40)
        commit = self.github.request('GET', api+'/git/commits/'+sha)
        proof = observe_native_merge(proposal, pr=pr, commit=commit, main_sha=main)
        if self.journal.load(main_sha=main) != saved:
            raise StateConflict('ARTICLE_MERGE_OBSERVATION_DRIFT')
        return {'status': 'MERGE_OBSERVED_REVIEW_ONLY', 'merge': proof,
                'state_sha': saved.state_sha, 'publication_authorized': False,
                'contract_complete': False, 'review_only': True}
