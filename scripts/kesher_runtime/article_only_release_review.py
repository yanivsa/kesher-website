"""Review-only contract for an article-scoped cooperative release route.

NOT a live authority or native exclusion proof. The existing Schema-6 gate is
unchanged. No provider POST/PUT, production command, workflow, or credential is
created by this module. Native observations must be obtained independently.
The SQLite journal is exclusively a sandbox acceptance fixture, not a distributed
fence. Production requires a separately approved policy and durable CAS port.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
import re
from .cloudflare_pages import PROJECT, PROJECT_ID
from .identity import SourceIdentity, canonical_json, digest, identity_from_dict, require_sha

REPO = 'yanivsa/kesher-website'
ENVIRONMENT = 'kesher-article-release'
WORKFLOW = '.github/workflows/kesher-article-release.yml'
CHECK = 'article-only-trusted'
SCOPE = {
    1474: 'child-photo-consent-sharenting-family-privacy',
    1501: 'parents-phone-distraction-child-connection',
    1503: 'parenting-perfectionism-social-media-pressure',
    1506: 'adhd-homework-after-divorce',
    1509: 'returning-to-routine-after-infidelity',
    1515: 'children-curiosity-learning-through-discovery',
    1518: 'gta-6-parental-boundaries',
    1524: 'parenting-clothing-boundaries-by-age',
    1532: 'marital-satisfaction-choosing-your-partner',
    1537: 'black-friday-kids-shopping-boundaries',
    1545: 'family-gathering-conflict-children',
}
FIELDS = {'schema','repo','policy_sha256','base_sha','reviewed_code_sha','pr',
          'head_sha','tree_sha','pr_body_sha256','source','hero_sha256',
          'build_sha256','cloudflare_project_id','cloudflare_account_id','firefly_evidence_sha256'}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def proposal_id(p):
    require(isinstance(p,dict) and set(p)==FIELDS and p['schema']=='kesher-article-only-review-v2' and p['repo']==REPO,'ARTICLE_SCOPE_INVALID')
    for k in ('base_sha','reviewed_code_sha','head_sha','tree_sha'):
        require_sha(p[k],40)
    for k in ('policy_sha256','pr_body_sha256','hero_sha256','build_sha256','firefly_evidence_sha256'):
        require_sha(p[k])
    require(p['base_sha']==p['reviewed_code_sha'],'ARTICLE_TRUSTED_BASE_CHANGED')
    source=identity_from_dict(p['source'])
    require(isinstance(source,SourceIdentity) and type(p['pr']) is int and SCOPE.get(p['pr'])==source.slug,'ARTICLE_SOURCE_OUTSIDE_SCOPE')
    for k in ('cloudflare_project_id','cloudflare_account_id'):
        require(isinstance(p[k],str) and p[k].strip()==p[k] and 0<len(p[k])<=128,'ARTICLE_RESOURCE_ID_INVALID')
    return digest(p)


def verify_approval(p, *, run, reviews, environment, expected_run_id):
    """Validate shape and binding of native protected review facts, not activate."""
    return _verify_native_review(proposal_id(p),p['reviewed_code_sha'],'kesher-article-only:',run=run,reviews=reviews,environment=environment,expected_run_id=expected_run_id)


def _verify_native_review(pid, revision, prefix, *, run, reviews, environment, expected_run_id):
    require_sha(pid); require_sha(revision,40)
    require(type(expected_run_id) is int and expected_run_id>0 and isinstance(run,dict) and type(run.get('id')) is int and run['id']==expected_run_id and type(run.get('run_attempt')) is int and run['run_attempt']==1 and run.get('event')=='workflow_dispatch' and run.get('head_branch')=='main' and run.get('head_sha')==revision and run.get('path')==WORKFLOW and run.get('display_title')==prefix+pid and run.get('status')=='in_progress','ARTICLE_NATIVE_RUN_MISMATCH')
    require(isinstance(environment,dict) and environment.get('name')==ENVIRONMENT and environment.get('deployment_branch_policy')=={'protected_branches':True,'custom_branch_policies':False},'ARTICLE_ENVIRONMENT_NOT_PROTECTED')
    require(environment.get('can_admins_bypass') is False,'ARTICLE_ENVIRONMENT_ADMIN_BYPASS_NOT_EXCLUDED')
    rules=environment.get('protection_rules')
    require(isinstance(rules,list) and len(rules)==2 and all(isinstance(x,dict) for x in rules) and {x.get('type') for x in rules}=={'required_reviewers','branch_policy'},'ARTICLE_ENVIRONMENT_RULES_INVALID')
    rule=next(x for x in rules if x['type']=='required_reviewers')
    require(rule.get('prevent_self_review') is True and isinstance(rule.get('reviewers'),list) and len(rule['reviewers'])==1 and rule['reviewers'][0].get('type')=='User' and (rule['reviewers'][0].get('reviewer') or {}).get('login')=='yanivsa','ARTICLE_OWNER_REVIEWER_MISSING')
    require(isinstance(reviews,list) and all(isinstance(x,dict) and isinstance(x.get('environments'),list) and all(isinstance(y,dict) for y in x['environments']) for x in reviews),'ARTICLE_REVIEW_RESPONSE_INVALID')
    matching=[x for x in reviews if any(y.get('name')==ENVIRONMENT for y in x['environments'])]
    require(len(matching)==1 and matching[0].get('state','').lower()=='approved' and (matching[0].get('user') or {}).get('login')=='yanivsa','ARTICLE_NATIVE_OWNER_APPROVAL_MISSING')
    return {'proposal_sha256':pid,'run_id':expected_run_id,'run_attempt':1,'environment':ENVIRONMENT,'review_only':True}



def verify_pre_pr_snapshot(receipt, *, run, source, snapshot_sha256, reviewed_run_sha, expected_run_id, catalog, daily_trend_issue=None):
    """Revalidate exact text snapshot before a future trusted image admission.

    The caller must obtain the run and receipt through the native repository
    artifact transport, and independently approve the exact run revision and
    complete post digest. These checks do not establish transport trust, photo
    provenance, a native fence, provider authorization or permission to write.
    A snapshot cannot expand the existing article-only release SCOPE.
    For a daily receipt the caller must also independently retrieve the exact
    owner-authored TrendBrief issue from this repository. Reparse its current
    content against the catalog and compare the full prepared text snapshot.
    """
    require(isinstance(source, SourceIdentity), 'ARTICLE_SNAPSHOT_SOURCE_REQUIRED')
    require_sha(snapshot_sha256)
    require_sha(reviewed_run_sha, 40)
    require(type(expected_run_id) is int and expected_run_id > 0
            and isinstance(run, dict)
            and type(run.get('id')) is int and run['id'] == expected_run_id
            and type(run.get('run_attempt')) is int and run['run_attempt'] == 1
            and run.get('path') == '.github/workflows/kesher-publish-request.yml'
            and run.get('head_branch') == 'main'
            and run.get('head_sha') == reviewed_run_sha
            and run.get('event') == 'workflow_dispatch'
            and run.get('status') == 'completed' and run.get('conclusion') == 'success'
            and (run.get('repository') or {}).get('full_name') == REPO
            and (run.get('head_repository') or {}).get('full_name') == REPO,
            'ARTICLE_SNAPSHOT_RUN_MISMATCH')
    require(isinstance(receipt, dict)
            and receipt.get('request_root') == str(expected_run_id)
            and receipt.get('request_issue') == ''
            and type(receipt.get('recovery_attempt')) is int
            and receipt['recovery_attempt'] == 0
            and receipt.get('action') in ('run_now', 'daily')
            and receipt.get('slot') == source.slot
            and receipt.get('slug') == source.slug
            and receipt.get('source_sha256') == source.content_sha256
            and receipt.get('article_url') == 'https://kesher.saharoni.com/blog/' + source.slug
            and receipt.get('branch') == 'content/kesher-' + source.slug + '-' + source.content_sha256[:12]
            and receipt.get('phase') == 'pre_pr_image_hold'
            and receipt.get('status') == 'editorial_candidate_ready_image_authority_required'
            and receipt.get('hero_status') == 'pre_pr_image_verification_required'
            and receipt.get('stage_only') is True and receipt.get('dry_run') is False
            and receipt.get('snapshot_only') is True
            and receipt.get('requires_revalidation_before_consumption') is True
            and receipt.get('contract_complete') is False
            and receipt.get('publication_authorized') is False
            and not any(key in receipt for key in ('pr_number', 'pr_url', 'preserved_remote_head')),
            'ARTICLE_SNAPSHOT_RECEIPT_MISMATCH')
    post = receipt.get('candidate_post')
    require(isinstance(post, dict)
            and post.get('id') == post.get('slug') == source.slug
            and post.get('date') == source.slot
            and post.get('title') == receipt.get('title')
            and post.get('controllerManaged') is True
            and not any(key.startswith('image') for key in post)
            and digest(post) == snapshot_sha256,
            'ARTICLE_SNAPSHOT_POST_MISMATCH')
    from scripts.kesher_cloud_article_generator import compute_article_sha256, validate_article_candidate
    from scripts.kesher_editorial_quality import candidate_errors
    require(compute_article_sha256(post) == source.content_sha256,
            'ARTICLE_SNAPSHOT_SOURCE_CHANGED')
    require(isinstance(catalog, list) and all(isinstance(row, dict) for row in catalog),
            'ARTICLE_SNAPSHOT_CATALOG_INVALID')
    if receipt['action'] == 'daily':
        issue_number = receipt.get('trend_brief_issue')
        require(type(issue_number) is int and issue_number > 0
                and run.get('display_title') == 'Kesher Publish (daily) - ' + source.slot
                and isinstance(daily_trend_issue, dict)
                and type(daily_trend_issue.get('number')) is int
                and daily_trend_issue['number'] == issue_number
                and 'pull_request' not in daily_trend_issue,
                'ARTICLE_SNAPSHOT_DAILY_TREND_IDENTITY_MISMATCH')
        from scripts.kesher_daily_trend import parse_issue
        original = parse_issue(daily_trend_issue, source.slot, catalog)
        # Match the publisher's intentional removal of untrusted image fields.
        prepared = {key: value for key, value in original.items()
                    if not key.startswith('image')}
        require(digest(prepared) == snapshot_sha256 and prepared == post,
                'ARTICLE_SNAPSHOT_DAILY_TREND_CHANGED')
    else:
        require(daily_trend_issue is None and 'trend_brief_issue' not in receipt,
                'ARTICLE_SNAPSHOT_DAILY_TREND_IDENTITY_MISMATCH')
    validate_article_candidate(post)
    require(not candidate_errors(post, catalog), 'ARTICLE_SNAPSHOT_EDITORIAL_HOLD')
    return {'status': 'PRE_PR_SNAPSHOT_REVALIDATED_REVIEW_ONLY',
            'source': source.to_dict(), 'run_id': expected_run_id,
            'reviewed_run_sha': reviewed_run_sha, 'snapshot_sha256': snapshot_sha256,
            'review_only': True, 'publication_authorized': False,
            'contract_complete': False, 'hero_status': 'pre_pr_image_verification_required'}



def _automated_check_evidence(*, proposal_sha, revision, context, checks, check_app_id):
    """Validate authenticated native check observations; never mint authority.

    The future trusted gateway must obtain the complete inventory directly
    from GitHub and pin the app identity in independently approved policy.
    A GitHub Actions green run, caller-supplied receipt, or manual approval
    alone is not this check. No human-review or environment guard is removed.
    """
    require_sha(proposal_sha)
    require_sha(revision, 40)
    require(type(check_app_id) is int and check_app_id > 0
            and isinstance(checks, dict)
            and type(checks.get('total_count')) is int
            and isinstance(checks.get('check_runs'), list)
            and checks['total_count'] == len(checks['check_runs'])
            and all(isinstance(c, dict) and type(c.get('id')) is int
                    and c['id'] > 0 for c in checks['check_runs'])
            and len({c['id'] for c in checks['check_runs']}) == len(checks['check_runs']),
            'ARTICLE_AUTOMATED_CHECK_INVENTORY_INVALID')
    matching = [c for c in checks['check_runs'] if c.get('name') == context]
    require(len(matching) == 1, 'ARTICLE_AUTOMATED_CHECK_AMBIGUOUS')
    check = matching[0]
    app = check.get('app')
    require(isinstance(app, dict) and type(app.get('id')) is int
            and app['id'] == check_app_id
            and check.get('head_sha') == revision
            and check.get('external_id') == proposal_sha
            and check.get('status') == 'completed'
            and check.get('conclusion') == 'success',
            'ARTICLE_AUTOMATED_CHECK_NOT_PROVEN')
    return {'status': 'AUTOMATED_QA_EVIDENCE_REVIEW_ONLY',
            'proposal_sha256': proposal_sha, 'revision': revision,
            'check_id': check['id'], 'check_app_id': check_app_id,
            'check_context': context, 'review_only': True,
            'publication_authorized': False, 'contract_complete': False}


def verify_automated_merge_qa(p, *, checks, check_app_id, approved_policy_sha256):
    """Rehearse per-source machine QA separately from native human approval."""
    pid = proposal_id(p)
    require_sha(approved_policy_sha256)
    require(p['policy_sha256'] == approved_policy_sha256,
            'ARTICLE_AUTOMATED_POLICY_CHANGED')
    return _automated_check_evidence(
        proposal_sha=pid, revision=p['head_sha'], context=CHECK,
        checks=checks, check_app_id=check_app_id)


def verify_automated_deploy_qa(p, *, merge, archive, main_sha, checks,
                               check_app_id, approved_policy_sha256):
    """Rehearse fresh machine QA of exact post-merge build, not pre-merge CI."""
    dp = deployment_proposal(p, merge=merge, archive=archive, main_sha=main_sha)
    require_sha(approved_policy_sha256)
    require(dp['policy_sha256'] == approved_policy_sha256,
            'ARTICLE_AUTOMATED_POLICY_CHANGED')
    return _automated_check_evidence(
        proposal_sha=digest(dp), revision=main_sha,
        context='article-only-deploy-trusted',
        checks=checks, check_app_id=check_app_id)



def verify_protection(branch,protection,*,expected_base,check_app_id):
    """Required native safeguards, before the later reviewed merge adapter."""
    require_sha(expected_base,40)
    require(isinstance(branch,dict) and branch.get('name')=='main' and branch.get('protected') is True and (branch.get('commit') or {}).get('sha')==expected_base,'ARTICLE_PROTECTED_BASE_CHANGED')
    require(isinstance(protection,dict) and (protection.get('enforce_admins') or {}).get('enabled') is True,'ARTICLE_ADMIN_BYPASS_NOT_EXCLUDED')
    checks=protection.get('required_status_checks') or {}
    require(type(check_app_id) is int and check_app_id>0 and checks.get('strict') is True and isinstance(checks.get('checks'),list) and checks['checks'].count({'context':CHECK,'app_id':check_app_id})==1 and sum(isinstance(x,dict) and x.get('context')==CHECK for x in checks['checks'])==1,'ARTICLE_TRUSTED_STRICT_CHECK_MISSING')
    reviews=protection.get('required_pull_request_reviews') or {}
    count=reviews.get('required_approving_review_count')
    require(type(count) is int and count>=1 and reviews.get('dismiss_stale_reviews') is True and reviews.get('bypass_pull_request_allowances')=={'users':[],'teams':[],'apps':[]},'ARTICLE_NATIVE_PR_REVIEW_MISSING')
    require(all((protection.get(k) or {}).get('enabled') is False for k in ('allow_force_pushes','allow_deletions')),'ARTICLE_REF_PROTECTION_MISSING')


def _bound_pr(p, pr):
    proposal_id(p)
    require(isinstance(pr,dict) and type(pr.get('number')) is int and pr['number']==p['pr'] and isinstance(pr.get('head'),dict) and isinstance(pr.get('base'),dict),'ARTICLE_PR_IDENTITY_MISMATCH')
    head,base=pr['head'],pr['base']
    require((head.get('repo') or {}).get('full_name')==REPO and (base.get('repo') or {}).get('full_name')==REPO and base.get('ref')=='main' and head.get('sha')==p['head_sha'] and isinstance(head.get('ref'),str) and head['ref'].startswith('content/kesher-') and digest(pr.get('body') or '')==p['pr_body_sha256'],'ARTICLE_PR_IDENTITY_MISMATCH')


def verify_firefly_binding(p, evidence):
    """A proposed native review cannot be replayed with a different image proof.

    This checks the binding only; it never promotes review-only evidence to
    an approved trust policy or receipt. The gateway must compute it afresh
    from the immutable originals before any production effect.
    """
    proposal_id(p)
    require(isinstance(evidence,dict) and digest(evidence)==p['firefly_evidence_sha256'], 'ARTICLE_FIREFLY_EVIDENCE_CHANGED')
    for key in ('pr','base_sha','head_sha','tree_sha','source'):
        require(evidence.get(key)==p[key], 'ARTICLE_FIREFLY_EVIDENCE_CHANGED')
    require(evidence.get('proposed_hero_sha256')==p['hero_sha256'] and evidence.get('source_sha256')==p['source']['content_sha256'] and evidence.get('slug')==p['source']['slug'] and evidence.get('verification_method')=='fresh_normalized_head' and evidence.get('review_only') is True and evidence.get('production_image_receipt') is False and evidence.get('publication_authorized') is False and (evidence.get('screening') or {}).get('eligible_for_independent_review') is True,'ARTICLE_FIREFLY_EVIDENCE_CHANGED')
    for key in ('fresh_report_sha256','original_sha256','normalized_post_sha256','trust_anchors_sha256','verifier_sha256','previous_review_sha256'):
        require_sha(evidence.get(key))


def prepare_native_merge(p, *, pr, checks, main_sha, check_app_id, firefly_evidence):
    """Construct a review-only native API request. Does NOT send it.

    Caller must separately establish policy, fresh environment approval,
    native protection, exact trusted candidate validation and a durable claim.
    The protected PR API checks the head SHA; strict native status checks and
    the trusted check producer must enforce base freshness. A response alone
    is not evidence that the actual resulting tree is the approved tree.
    """
    verify_firefly_binding(p,firefly_evidence)
    _bound_pr(p,pr)
    require(main_sha==p['base_sha'] and pr['base'].get('sha')==main_sha and pr.get('state')=='open' and pr.get('draft') is False and pr.get('merged') is False and pr.get('mergeable') is True and pr.get('mergeable_state')=='clean','ARTICLE_PR_NOT_READY')
    require(type(check_app_id) is int and check_app_id>0 and isinstance(checks,dict) and type(checks.get('total_count')) is int and isinstance(checks.get('check_runs'),list) and checks['total_count']==len(checks['check_runs']) and all(isinstance(c,dict) for c in checks['check_runs']),'ARTICLE_CHECK_INVENTORY_INCOMPLETE')
    match=[c for c in checks['check_runs'] if c.get('name')==CHECK]
    require(len(match)==1 and (match[0].get('app') or {}).get('id')==check_app_id and match[0].get('head_sha')==p['head_sha'] and match[0].get('external_id')==proposal_id(p) and match[0].get('status')=='completed' and match[0].get('conclusion')=='success','ARTICLE_TRUSTED_CHECK_NOT_PROVEN')
    return {'method':'PUT','path':f'/repos/{REPO}/pulls/{p["pr"]}/merge','body':{'sha':p['head_sha'],'merge_method':'merge'}}


def observe_native_admission(p, *, github, pages, root, verifier, anchors, check_app_id, expected_run_id):
    """Obtain real GitHub/Pages observations, never accept caller-made receipts.

    No mutation. This is the native admission portion of the proposed gateway,
    NOT an activated authority: durable claims, trusted build, policy approval
    and installed independent fencing remain mandatory before any effect.
    """
    from scripts.kesher_backlog_hero_review import verify_normalized_candidate
    from .deployment_artifact import COMPATIBILITY
    proposal_id(p)
    api='/repos/'+REPO
    branch=github.request('GET',api+'/branches/main')
    protection=github.request('GET',api+'/branches/main/protection')
    verify_protection(branch,protection,expected_base=p['base_sha'],check_app_id=check_app_id)
    pr=github.request('GET',api+'/pulls/'+str(p['pr']))
    _bound_pr(p,pr)
    proof=verify_normalized_candidate(root,pr=p['pr'],base_sha=p['base_sha'],head_sha=p['head_sha'],verifier=verifier,anchors=anchors)
    verify_firefly_binding(p,proof)
    project=pages.project()
    require(pages.account_id==p['cloudflare_account_id'] and p['cloudflare_project_id']==PROJECT_ID and project.get('id')==PROJECT_ID and project.get('name')==PROJECT and project.get('production_branch')=='main' and project.get('compatibility')==COMPATIBILITY,'ARTICLE_PAGES_SCOPE_MISMATCH')
    require(type(expected_run_id) is int and expected_run_id>0,'ARTICLE_NATIVE_RUN_MISMATCH')
    run_path=api+'/actions/runs/'+str(expected_run_id)
    approval=verify_approval(p,run=github.request('GET',run_path),reviews=github.request('GET',run_path+'/approvals'),environment=github.request('GET',api+'/environments/'+ENVIRONMENT),expected_run_id=expected_run_id)
    # Read every check page; a partial inventory cannot prove uniqueness.
    checks=[];total=None
    for page in range(1,101):
        row=github.request('GET',api+'/commits/'+p['head_sha']+f'/check-runs?filter=all&per_page=100&page={page}')
        count=row.get('total_count');items=row.get('check_runs')
        require(type(count) is int and count>=0 and isinstance(items,list) and len(items)<=100 and (total is None or total==count),'ARTICLE_CHECK_INVENTORY_INCOMPLETE')
        total=count;checks.extend(items)
        if len(checks)>=total:break
        require(bool(items),'ARTICLE_CHECK_INVENTORY_INCOMPLETE')
    require(len(checks)==total and all(isinstance(c,dict) and type(c.get('id')) is int for c in checks) and len({c['id'] for c in checks})==len(checks),'ARTICLE_CHECK_INVENTORY_INCOMPLETE')
    # Fresh ref, protection and PR reads after the verifier and remote calls.
    main=github.request('GET',api+'/git/ref/heads/main')['object']['sha']
    verify_protection(github.request('GET',api+'/branches/main'),github.request('GET',api+'/branches/main/protection'),expected_base=main,check_app_id=check_app_id)
    request=prepare_native_merge(p,pr=github.request('GET',api+'/pulls/'+str(p['pr'])),checks={'total_count':total,'check_runs':checks},main_sha=main,check_app_id=check_app_id,firefly_evidence=proof)
    return {'proposal_sha256':proposal_id(p),'approval':approval,'request':request,'firefly_evidence_sha256':digest(proof),'review_only':True,'publication_authorized':False,'contract_complete':False}


def observe_native_merge(p, *, pr, commit, main_sha):
    """Check actual GitHub PR and commit observations, not a merge API ACK."""
    _bound_pr(p,pr)
    require(pr.get('state')=='closed' and pr.get('merged') is True,'ARTICLE_NATIVE_MERGE_NOT_OBSERVED')
    sha=pr.get('merge_commit_sha');require_sha(sha,40)
    require(sha==main_sha and sha not in {p['base_sha'],p['head_sha']} and isinstance(commit,dict) and commit.get('sha')==sha and (commit.get('tree') or {}).get('sha')==p['tree_sha'],'ARTICLE_MERGED_TREE_OR_MAIN_CHANGED')
    parents=commit.get('parents')
    require(isinstance(parents,list) and len(parents)==2 and all(isinstance(x,dict) for x in parents) and [x.get('sha') for x in parents]==[p['base_sha'],p['head_sha']],'ARTICLE_MERGE_PARENTS_CHANGED')
    return {'proposal_sha256':proposal_id(p),'merge_sha':sha,'tree_sha':p['tree_sha'],'public_article_verified':False,'contract_complete':False,'review_only':True}


def deployment_proposal(p, *, merge, archive, main_sha):
    """Bind a *post-merge* build observation to the previously reviewed tree.

    Existing archive descriptors include the commit SHA, so the pre-merge
    preview digest cannot authorize the eventual archive. The archive facts
    must come from independently verified artifact bytes and native run data.
    This review-only function does not obtain or certify those facts itself.
    """
    pid=proposal_id(p);require_sha(main_sha,40)
    expected={'proposal_sha256':pid,'merge_sha':main_sha,'tree_sha':p['tree_sha'],'public_article_verified':False,'contract_complete':False,'review_only':True}
    require(isinstance(merge,dict) and merge==expected and main_sha not in {p['base_sha'],p['head_sha']},'ARTICLE_PAGES_MERGE_MISMATCH')
    require(isinstance(archive,dict) and set(archive)=={'code_sha','build_sha256','source','tree_sha','artifact_id','publication_manifest_sha256'} and archive['code_sha']==main_sha and archive['tree_sha']==p['tree_sha'] and archive['source']==p['source'] and type(archive['artifact_id']) is int and archive['artifact_id']>0,'ARTICLE_PAGES_ARCHIVE_MISMATCH')
    require_sha(archive['build_sha256']);require_sha(archive['publication_manifest_sha256'])
    require(p['cloudflare_project_id']==PROJECT_ID and re.fullmatch(r'[0-9a-f]{32}',p['cloudflare_account_id']),'ARTICLE_PAGES_SCOPE_MISMATCH')
    return {'schema':'kesher-article-deploy-review-v1','repo':REPO,'merge_proposal_sha256':pid,'policy_sha256':p['policy_sha256'],'account_id':p['cloudflare_account_id'],'project_id':PROJECT_ID,'archive':dict(archive)}


def verify_deployment_approval(dp, *, run, reviews, environment, expected_run_id):
    """Review-only binding to a fresh protected run on the post-merge main."""
    require(isinstance(dp,dict) and dp.get('schema')=='kesher-article-deploy-review-v1' and dp.get('repo')==REPO and isinstance(dp.get('archive'),dict),'ARTICLE_DEPLOY_PROPOSAL_INVALID')
    return _verify_native_review(digest(dp),dp['archive']['code_sha'],'kesher-article-deploy:',run=run,reviews=reviews,environment=environment,expected_run_id=expected_run_id)


def prepare_pages_request(p, *, merge, main_sha, archive, deployment_review):
    """Construct review-only Pages intent after exact post-merge archive review."""
    dp=deployment_proposal(p,merge=merge,archive=archive,main_sha=main_sha)
    pid=digest(dp)
    require(isinstance(deployment_review,dict) and set(deployment_review)=={'proposal_sha256','run_id','run_attempt','environment','review_only'} and deployment_review['proposal_sha256']==pid and type(deployment_review['run_id']) is int and deployment_review['run_id']>0 and type(deployment_review['run_attempt']) is int and deployment_review['run_attempt']==1 and deployment_review['environment']==ENVIRONMENT and deployment_review['review_only'] is True,'ARTICLE_POSTMERGE_REVIEW_MISMATCH')
    return {'account_id':dp['account_id'],'project_id':PROJECT_ID,'project_name':PROJECT,'code_sha':main_sha,'build_sha256':archive['build_sha256'],'marker':'kesher-article-only:'+pid}


class ReviewJournal:
    """Local fixture: persist one-shot intent; only observe an uncertain effect."""
    def __init__(self,path:Path):
        self.db=sqlite3.connect(str(path),isolation_level=None,timeout=5)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS effects(proposal TEXT, operation TEXT, request TEXT NOT NULL, receipt TEXT, PRIMARY KEY(proposal,operation))')

    def close(self): self.db.close()

    def _validate(self,pid,operation,request):
        require_sha(pid)
        require(operation in ('merge','deploy') and isinstance(request,dict) and bool(request),'ARTICLE_EFFECT_INVALID')
        return canonical_json(request)

    def begin(self,pid,operation,request):
        encoded=self._validate(pid,operation,request)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT request FROM effects WHERE proposal=? AND operation=?',(pid,operation)).fetchone()
            if row:
                require(row[0]==encoded,'ARTICLE_EFFECT_REQUEST_CHANGED')
                decision='OBSERVE_ONLY'
            else:
                if operation=='deploy':
                    prior=self.db.execute("SELECT receipt FROM effects WHERE proposal=? AND operation='merge'",(pid,)).fetchone()
                    require(prior and prior[0],'ARTICLE_MERGE_NOT_OBSERVED')
                self.db.execute('INSERT INTO effects(proposal,operation,request) VALUES(?,?,?)',(pid,operation,encoded))
                decision='SEND_ONCE'
            self.db.execute('COMMIT');return decision
        except BaseException:
            self.db.execute('ROLLBACK');raise

    def observe(self,pid,operation,request,receipt):
        encoded=self._validate(pid,operation,request)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            row=self.db.execute('SELECT request,receipt FROM effects WHERE proposal=? AND operation=?',(pid,operation)).fetchone()
            require(row and row[0]==encoded,'ARTICLE_OBSERVATION_NO_EXACT_INTENT')
            if receipt is not None:
                require(isinstance(receipt,dict) and receipt.get('verified') is True and receipt.get('request_sha256')==digest(request),'ARTICLE_OBSERVATION_MISMATCH')
                value=canonical_json(receipt)
                require(row[1] is None or row[1]==value,'ARTICLE_OBSERVATION_CONFLICT')
                self.db.execute('UPDATE effects SET receipt=? WHERE proposal=? AND operation=?',(value,pid,operation))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK');raise
