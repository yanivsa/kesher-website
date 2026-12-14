"""Compose native protected admission and durable claim for #1557.

This is an uninstalled review adapter, not the Schema-6 cutover host or an
alternative production authority. No merge, deployment, media mutation,
bootstrap, credential discovery, or live entrypoint. An independent native
boundary and approved policy must be supplied by the administrator.
"""
from __future__ import annotations

from .article_only_release_review import (
    ENVIRONMENT, REPO, _bound_pr, observe_native_admission, observe_native_merge,
    deployment_proposal, prepare_pages_request, proposal_id, require,
    verify_deployment_approval,
)
from .article_release_journal_review import NativeReviewJournal
from .identity import digest, require_sha
from .github import _unique_object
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

    def prepare_deployment_review(self, proposal, *, artifact_id, run_id, download):
        """Separate the article/Pages path from all media-provider operations.

        Require an exact persisted merge intent, observed resulting main/tree,
        verified archived build and a separate native protected deployment review.
        No NotebookLM, Jules or YouTube authentication is consulted. This is
        admission only: a production Pages effect still requires the independently
        installed boundary, durable deployment intent and predecessor settlement.
        """
        before = self.reconcile_merge(proposal)
        require(before['status'] == 'MERGE_OBSERVED_REVIEW_ONLY',
                'ARTICLE_DEPLOY_REQUIRES_OBSERVED_MERGE')
        merge = before['merge']
        main = merge['merge_sha']
        archive = verify_native_build_archive(proposal, github=self.github,
            merged_sha=main, artifact_id=artifact_id, download=download)
        dp = deployment_proposal(proposal, merge=merge, archive=archive, main_sha=main)
        require(type(run_id) is int and run_id > 0, 'ARTICLE_NATIVE_RUN_MISMATCH')
        api = '/repos/'+REPO
        path = api+'/actions/runs/'+str(run_id)
        def read_approval():
            return verify_deployment_approval(dp, run=self.github.request('GET',path),
                reviews=self.github.request('GET',path+'/approvals'),
                environment=self.github.request('GET',api+'/environments/'+ENVIRONMENT),
                expected_run_id=run_id)
        self.journal._guard()
        review = read_approval()
        from .article_deploy import _project
        _project(self.pages)
        require(self.pages.account_id == dp['account_id'],
                'ARTICLE_PAGES_SCOPE_MISMATCH')
        if self.reconcile_merge(proposal) != before or read_approval() != review:
            raise StateConflict('ARTICLE_DEPLOY_ADMISSION_DRIFT')
        self.journal._guard()
        request = prepare_pages_request(proposal, merge=merge, main_sha=main,
            archive=archive, deployment_review=review)
        return {'status':'DEPLOY_ADMISSION_REVIEW_ONLY', 'request':request,
                'archive':archive, 'approval':review, 'media_required':False,
                'publication_authorized':False, 'contract_complete':False,
                'review_only':True}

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


def read_native_pre_pr_snapshot(*, github, download, artifact_id, expected_run_id,
                                source, snapshot_sha256, reviewed_run_sha, catalog):
    """Recover the exact staged article using the existing native artifact transport.

    The reviewed host supplies the catalog, expected identities and download
    transport, as with the existing build reader. No writes, provider call,
    release scope expansion or publication authority are granted here.
    """
    import hashlib
    import json
    import tempfile
    import zipfile
    from pathlib import Path
    from .article_only_release_review import verify_pre_pr_snapshot

    require(type(expected_run_id) is int and expected_run_id > 0
            and type(artifact_id) is int and artifact_id > 0,
            'ARTICLE_SNAPSHOT_ARTIFACT_ID_INVALID')
    require_sha(reviewed_run_sha, 40)
    require_sha(snapshot_sha256)
    api = '/repos/' + REPO
    repo = github.request('GET', api)
    repo_id = repo.get('id')
    require(repo.get('full_name') == REPO and type(repo_id) is int and repo_id > 0,
            'ARTICLE_SNAPSHOT_REPOSITORY_INVALID')
    path = api + '/actions/artifacts/' + str(artifact_id)
    metadata = github.request('GET', path)
    owner = metadata.get('workflow_run') or {}
    size = metadata.get('size_in_bytes')
    service_digest = metadata.get('digest')
    require(metadata.get('id') == artifact_id
            and metadata.get('name') == 'kesher-publish-result-' + str(expected_run_id)
            and metadata.get('expired') is False
            and owner.get('id') == expected_run_id
            and owner.get('repository_id') == repo_id
            and owner.get('head_repository_id') == repo_id
            and owner.get('head_sha') == reviewed_run_sha
            and owner.get('head_branch') == 'main'
            and type(size) is int and 0 < size <= 1024 * 1024
            and isinstance(service_digest, str) and service_digest.startswith('sha256:'),
            'ARTICLE_SNAPSHOT_ARTIFACT_IDENTITY_INVALID')
    require_sha(service_digest[7:])
    run_path = api + '/actions/runs/' + str(expected_run_id) + '/attempts/1'
    run = github.request('GET', run_path)
    require(run.get('id') == expected_run_id and run.get('run_attempt') == 1
            and run.get('head_sha') == reviewed_run_sha
            and run.get('head_branch') == 'main'
            and run.get('event') == 'workflow_dispatch'
            and run.get('path') == '.github/workflows/kesher-publish-request.yml'
            and run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and (run.get('repository') or {}).get('id') == repo_id
            and (run.get('head_repository') or {}).get('id') == repo_id,
            'ARTICLE_SNAPSHOT_RUN_MISMATCH')
    with tempfile.TemporaryDirectory(prefix='kesher-snapshot-') as directory:
        archive = Path(directory) / 'receipt.zip'
        download(artifact_id, archive)
        require(archive.is_file() and not archive.is_symlink()
                and archive.stat().st_size == size
                and hashlib.sha256(archive.read_bytes()).hexdigest() == service_digest[7:],
                'ARTICLE_SNAPSHOT_SERVICE_DIGEST_MISMATCH')
        with zipfile.ZipFile(archive) as zipped:
            rows = zipped.infolist()
            require(len(rows) == 1 and rows[0].filename == 'kesher-publish-result.json'
                    and 0 < rows[0].file_size <= 1024 * 1024
                    and not rows[0].flag_bits & 1,
                    'ARTICLE_SNAPSHOT_ARCHIVE_INVALID')
            receipt = json.loads(zipped.read(rows[0]), object_pairs_hook=_unique_object)
    require(isinstance(receipt, dict), 'ARTICLE_SNAPSHOT_RECEIPT_MISMATCH')
    issue_path = None
    issue = None
    if receipt.get('action') == 'daily':
        number = receipt.get('trend_brief_issue')
        require(type(number) is int and number > 0,
                'ARTICLE_SNAPSHOT_DAILY_TREND_IDENTITY_MISMATCH')
        issue_path = api + '/issues/' + str(number)
        issue = github.request('GET', issue_path)
    report = verify_pre_pr_snapshot(receipt, run=run, source=source,
        snapshot_sha256=snapshot_sha256, reviewed_run_sha=reviewed_run_sha,
        expected_run_id=expected_run_id, catalog=catalog, daily_trend_issue=issue)
    require(github.request('GET', path) == metadata
            and github.request('GET', run_path) == run
            and (issue_path is None or github.request('GET', issue_path) == issue),
            'ARTICLE_SNAPSHOT_NATIVE_READBACK_CHANGED')
    return {'review': report, 'artifact_id': artifact_id,
            'archive_sha256': service_digest[7:],
            'candidate_post': receipt['candidate_post']}


def prepare_native_pre_pr_stock_image(*, image_worker, **snapshot_args):
    """Rehearse existing owned-image selection for an exact native snapshot.

    The reviewed host supplies the existing V4 worker from its trusted checkout.
    Local selection reads the current hero catalog, checks duplicates and
    applies the existing topic-fit rules. This path makes no provider request
    and returns no authority to create a PR or deploy.
    """
    from scripts.kesher_article_contract import article_sha256
    from scripts.kesher_cloud_article_generator import compute_article_sha256

    snapshot = read_native_pre_pr_snapshot(**snapshot_args)
    source = snapshot_args['source']
    post = snapshot['candidate_post']
    candidate = image_worker.local_fallback(
        REPO, post, snapshot_args['reviewed_run_sha'], '', [])
    if candidate is None:
        return {**snapshot, 'image_status': 'NO_ELIGIBLE_OWNED_IMAGE'}
    require(candidate.provider == 'Local', 'ARTICLE_SNAPSHOT_OWNED_IMAGE_REQUIRED')
    prepared_post, image_path, evidence = image_worker.v3.prepare_image_attachment(
        post, candidate)
    require(evidence['Image Article ID'] == source.slug
            and evidence['Image Article SHA-256'] == article_sha256(prepared_post)
            and compute_article_sha256(prepared_post) == source.content_sha256,
            'ARTICLE_SNAPSHOT_IMAGE_BINDING_MISMATCH')
    return {**snapshot, 'image_status': 'OWNED_IMAGE_PREPARED_REVIEW_ONLY',
            'prepared_post': prepared_post, 'image_path': image_path,
            'image_bytes': candidate.data, 'image_evidence': evidence}


def verify_native_build_archive(proposal, *, github, merged_sha, artifact_id, download):
    """Read an exact successful main build and verify its complete archived bytes.

    The trusted host supplies the repository-scoped artifact download transport.
    Neither a caller-created archive descriptor nor a build on a candidate branch
    can authorize a production deployment. This does not publish or grant authority.
    """
    import json
    import re
    import tempfile
    import zipfile
    from pathlib import Path
    from . import deployment_artifact as artifact

    pid = proposal_id(proposal)
    require_sha(merged_sha, 40)
    require(type(artifact_id) is int and artifact_id > 0,
            'ARTICLE_BUILD_ARTIFACT_ID_INVALID')
    api = '/repos/'+REPO
    repo = github.request('GET', api)
    repo_id = repo.get('id')
    require(repo.get('full_name') == REPO and type(repo_id) is int and repo_id > 0,
            'ARTICLE_BUILD_REPOSITORY_INVALID')
    path = api+'/actions/artifacts/'+str(artifact_id)
    metadata = github.request('GET', path)
    owner = metadata.get('workflow_run') or {}
    run_id = owner.get('id')
    size = metadata.get('size_in_bytes')
    service_digest = metadata.get('digest')
    require(metadata.get('id') == artifact_id
            and metadata.get('name') == 'kesher-article-build-'+pid
            and metadata.get('expired') is False
            and type(run_id) is int and run_id > 0
            and owner.get('repository_id') == repo_id
            and owner.get('head_repository_id') == repo_id
            and owner.get('head_sha') == merged_sha
            and owner.get('head_branch') == 'main'
            and type(size) is int and 0 < size <= artifact.MAX_BYTES
            and isinstance(service_digest, str)
            and re.fullmatch(r'sha256:[0-9a-f]{64}', service_digest),
            'ARTICLE_BUILD_ARTIFACT_IDENTITY_INVALID')
    from .article_only_release_review import WORKFLOW
    run_path = api+'/actions/runs/'+str(run_id)+'/attempts/1'
    run = github.request('GET', run_path)
    require(run.get('id') == run_id and run.get('run_attempt') == 1
            and run.get('head_sha') == merged_sha and run.get('head_branch') == 'main'
            and run.get('event') == 'workflow_dispatch'
            and run.get('path') == WORKFLOW
            and run.get('display_title') == 'kesher-article-build:'+pid
            and run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and (run.get('repository') or {}).get('id') == repo_id
            and (run.get('head_repository') or {}).get('id') == repo_id,
            'ARTICLE_BUILD_PRODUCER_INVALID')
    with tempfile.TemporaryDirectory(prefix='kesher-article-build-review-') as directory:
        root = Path(directory)
        archive = root/'archive.zip'
        download(artifact_id, archive)
        require(archive.is_file() and not archive.is_symlink()
                and archive.stat().st_size == size
                and artifact.sha256_file(archive) == service_digest[7:],
                'ARTICLE_BUILD_SERVICE_DIGEST_MISMATCH')
        with zipfile.ZipFile(archive) as zipped:
            rows = zipped.infolist()
            names = [row.filename for row in rows]
            require(0 < len(rows) <= artifact.MAX_FILES+1
                    and len(set(names)) == len(names)
                    and 'deployment.json' in names
                    and sum(row.file_size for row in rows) <= artifact.MAX_BYTES
                    and all(row.file_size <= artifact.MAX_FILE_BYTES and not row.is_dir()
                            and not row.flag_bits & 1 for row in rows),
                    'ARTICLE_BUILD_ARCHIVE_INVALID')
            encoded = zipped.read('deployment.json')
            descriptor = json.loads(encoded, object_pairs_hook=_unique_object)
        require(isinstance(descriptor, dict)
                and set(descriptor) == {'schema_version','repository','code_sha',
                                        'source','compatibility','files'}
                and type(descriptor['schema_version']) is int
                and descriptor['schema_version'] == 1
                and descriptor['repository'] == REPO
                and descriptor['code_sha'] == merged_sha
                and descriptor['source'] == proposal['source']
                and descriptor['compatibility'] == artifact.COMPATIBILITY
                and isinstance(descriptor['files'], dict),
                'ARTICLE_BUILD_DESCRIPTOR_INVALID')
        files = descriptor['files']
        require(artifact.REQUIRED <= files.keys()
                and all(isinstance(row,dict) and set(row)=={'size','sha256'}
                        and type(row['size']) is int
                        and 0 <= row['size'] <= artifact.MAX_FILE_BYTES
                        and isinstance(row['sha256'],str)
                        and re.fullmatch(r'[0-9a-f]{64}',row['sha256'])
                        for row in files.values()),
                'ARTICLE_BUILD_FILE_INVENTORY_INVALID')
        manifest_name = 'dist/.well-known/kesher-publication.json'
        manifest_sha = files[manifest_name]['sha256']
        request = {'repository': REPO, 'code_sha': merged_sha,
                   'source': proposal['source'], 'build_sha256': digest(descriptor),
                   'file_count': len(files), 'total_bytes': sum(row['size'] for row in files.values()),
                   'publication_manifest_sha256': manifest_sha}
        artifact._check_archive(archive, request,
            {'size_bytes': size, 'archive_sha256': service_digest[7:]}, root/'verified')
        manifest = json.loads((root/'verified'/manifest_name).read_bytes(),
                              object_pairs_hook=_unique_object)
        slug = proposal['source']['slug']
        row = manifest['articles'][slug]
        require(manifest.get('schema_version') == 1
                and manifest.get('deploy_sha') == merged_sha
                and row.get('identity') == proposal['source']
                and (row.get('hero') or {}).get('sha256') == proposal['hero_sha256'],
                'ARTICLE_BUILD_PUBLICATION_MANIFEST_MISMATCH')
        hero_path = row['hero']['path']
        # Match the production manifest builder's two supported route layouts.
        # Even identical bytes at both aliases are an ambiguous canonical build.
        rendered = [path for path in ('dist/blog/'+slug+'/index.html',
                                     'dist/blog/'+slug+'.html') if path in files]
        require(len(rendered) == 1 and isinstance(row.get('html_sha256'), str)
                and files[rendered[0]]['sha256'] == row['html_sha256']
                and isinstance(hero_path, str)
                and hero_path.startswith('/images/generated/blog/')
                and files.get('dist'+hero_path,{}).get('sha256') == proposal['hero_sha256'],
                'ARTICLE_BUILD_RENDER_OR_HERO_MISMATCH')
    require(github.request('GET',path) == metadata
            and github.request('GET',run_path) == run,
            'ARTICLE_BUILD_NATIVE_READBACK_CHANGED')
    return {'code_sha': merged_sha, 'tree_sha': proposal['tree_sha'],
            'source': proposal['source'], 'artifact_id': artifact_id,
            'build_sha256': request['build_sha256'],
            'publication_manifest_sha256': manifest_sha}
