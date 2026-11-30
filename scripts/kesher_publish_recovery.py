#!/usr/bin/env python3
"""Bounded, exact-identity recovery for the single KESHER publisher queue.

Only the existing controller schedules retries. Receipts come from the exact
main-branch publisher run, not from an arbitrary workflow, title or artifact.
No media or article creation occurs in this coordinator.
"""
from __future__ import annotations

import argparse
import io
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.kesher_cloud_publisher import GitHubActionsClient

WORKFLOW = 'kesher-publish-request.yml'
WORKFLOW_PATH = '.github/workflows/' + WORKFLOW
ACTIVE = {'queued', 'in_progress', 'waiting', 'requested', 'pending'}
MAX_RETRIES = 3
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
SHA = re.compile(r'[0-9a-f]{64}')
ID = re.compile(r'[1-9][0-9]*')
ISSUE_TITLE = re.compile(r'^Kesher Publish from Issue #([1-9][0-9]*):')
RECOVERY_TITLE = re.compile(r'^Kesher Publish recovery #([1-9][0-9]*)$')


def api(repo, endpoint, *, raw=False):
    args = ['gh', 'api']
    if raw:
        args += ['-H', 'Accept: application/vnd.github.raw+json']
    args.append(f'/repos/{repo}/{endpoint}')
    return json.loads(subprocess.check_output(args, text=True, timeout=45))


def valid_run(run):
    return (run.get('path', '').split('@')[0] == WORKFLOW_PATH
            and run.get('head_branch') == 'main'
            and run.get('status') == 'completed'
            and run.get('event') in {'issues', 'workflow_dispatch'})


def read_receipt(client, run):
    if not valid_run(run):
        raise ValueError('RECOVERY_RUN_NOT_TRUSTED')
    run_id = int(run['id'])
    try:
        data = client.get_run_artifact_zip(run_id, f'kesher-publish-result-{run_id}')
    except RuntimeError as exc:
        if str(exc).startswith('ARTIFACT_NOT_FOUND:'):
            return None
        raise
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        info = archive.getinfo('kesher-publish-result.json')
        if info.file_size > 1024 * 1024:
            raise ValueError('RECOVERY_RECEIPT_TOO_LARGE')
        receipt = json.loads(archive.read(info))
    if not isinstance(receipt, dict):
        raise ValueError('RECOVERY_RECEIPT_INVALID')
    return receipt



def unstarted_receipt(run, jobs, issue_for):
    """Recover only a root whose mutating publisher step provably never ran."""
    if not valid_run(run) or run.get('conclusion') not in {'failure', 'cancelled', 'timed_out'}:
        return None
    if run.get('run_attempt', 1) != 1 or jobs.get('total_count') != len(jobs.get('jobs', [])):
        return None
    for job in jobs['jobs']:
        steps = job.get('steps') or []
        publisher = [step for step in steps if step.get('name') == 'Execute Kesher Cloud Publisher']
        if not publisher or any(step.get('conclusion') != 'skipped' for step in publisher):
            return None
    title = run.get('display_title', '')
    data = dict(request_root=str(run['id']), request_issue='', recovery_attempt=0,
                status='error', contract_complete=False, dry_run=False, stage_only=False)
    daily = re.fullmatch(r'Kesher Publish \(daily\) - (\d{4}-\d{2}-\d{2})', title)
    # Without a receipt, the dispatch inputs are unavailable. Only the
    # existing scheduler's bot dispatch is known to be live, not a manual
    # dry-run or staging request with the same run name.
    if run.get('event') == 'workflow_dispatch' and daily and (run.get('actor') or {}).get('login') == 'github-actions[bot]':
        return dict(data, action='daily', slot=daily.group(1))
    match = ISSUE_TITLE.match(title)
    if run.get('event') != 'issues' or not match:
        return None
    issue = issue_for(int(match.group(1)))
    if issue.get('state') != 'open' or issue.get('author_association') not in {'OWNER', 'MEMBER', 'COLLABORATOR'}:
        return None
    # Same single-line fields accepted by IssueOps. A changed issue is not
    # replayed without its original checkpoint.
    if issue.get('updated_at', '') > run.get('created_at', ''):
        return None
    topic = re.sub(r'^\[publish\]\s*|^publish:\s*|^הפעלת פרסום:\s*', '', issue.get('title', ''), flags=re.I).strip()
    action = 'run_now'
    slot = datetime.fromisoformat(issue['created_at'].replace('Z', '+00:00')).astimezone(ZoneInfo('Asia/Jerusalem')).date().isoformat()
    payload = dict(topic_brief=topic, idea_id='', primary_keyword='')
    for line in (issue.get('body') or '').splitlines():
        key, sep, value = line.partition(':')
        key, value = key.strip().lower(), value.strip()
        if not sep:
            continue
        if key == 'action':
            action = value
        elif key == 'slot':
            slot = value
        elif key in {'stage_only', 'dry_run'} and value.lower() == 'true':
            return None
        elif key in {'topic_brief', 'topic', 'brief'} and value:
            payload['topic_brief'] = value
        elif key in {'idea_id', 'slug'}:
            payload['idea_id'] = value
        elif key in {'primary_keyword', 'keyword'}:
            payload['primary_keyword'] = value
    if action != 'run_now' or not payload['topic_brief']:
        return None
    return dict(data, action=action, slot=slot, request_issue=match.group(1), request_payload=payload)


def complete_receipt(data, *, issue=None):
    """Never close an Issue on dry run, staging, missing links or false completion."""
    if not isinstance(data, dict) or data.get('contract_complete') is not True:
        return False
    if data.get('status') not in {'success', 'already_complete'} or data.get('action') not in {'daily', 'run_now', 'resume'}:
        return False
    if data.get('stage_only') is not False or data.get('dry_run') is not False:
        return False
    if issue is not None and str(data.get('request_issue', '')) != str(issue):
        return False
    slug = data.get('slug')
    source = data.get('source_sha256')
    if not isinstance(slug, str) or not SLUG.fullmatch(slug) or not isinstance(source, str) or not SHA.fullmatch(source):
        return False
    if data.get('article_url') != f'https://kesher.saharoni.com/blog/{slug}':
        return False
    long = re.fullmatch(r'https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})', str(data.get('long_video_url', '')))
    short = re.fullmatch(r'https://www\.youtube\.com/shorts/([A-Za-z0-9_-]{11})', str(data.get('short_video_url', '')))
    return bool(long and short and long.group(1) != short.group(1))


def retry_identity(receipt, run, lookup_run):
    """Verify lineage, reject legacy/incomplete identity, cap automatic retries."""
    if not isinstance(receipt, dict) or receipt.get('action') not in {'daily', 'run_now', 'resume'}:
        return None
    if receipt.get('dry_run') is not False or receipt.get('stage_only') is not False:
        return None
    # These are input/authority holds, not transient runner failures. A new
    # researched TrendBrief or genuine protected admission is required.
    if (receipt.get('action') == 'daily'
            and str(receipt.get('error') or '').startswith('DAILY_EDITORIAL_INPUT_REQUIRED')):
        return None
    if receipt.get('status') in {'editorial_candidate_ready_image_authority_required',
                                 'candidate_pr_pending_ci_and_authority',
                                 'candidate_pr_exists',
                                 'published_article_pending_protected_authority',
                                 'protected_repair_authority_required'}:
        return None
    root = str(receipt.get('request_root', ''))
    issue = str(receipt.get('request_issue', ''))
    attempt = receipt.get('recovery_attempt')
    slug = str(receipt.get('slug', ''))
    sha = str(receipt.get('source_sha256', ''))
    slot = str(receipt.get('slot', ''))
    if not ID.fullmatch(root) or (issue and not ID.fullmatch(issue)) or type(attempt) is not int or not 0 <= attempt < MAX_RETRIES:
        return None
    try:
        if datetime.strptime(slot, '%Y-%m-%d').date().isoformat() != slot:
            return None
    except ValueError:
        return None
    payload = {}
    if SLUG.fullmatch(slug) and SHA.fullmatch(sha):
        action = 'resume'
    elif not slug and not sha and receipt.get('action') == 'daily' and not issue:
        action = 'daily'
    elif not slug and not sha and receipt.get('action') == 'run_now' and issue:
        action = 'run_now'
        original = receipt.get('request_payload')
        if not isinstance(original, dict) or not original.get('topic_brief'):
            return None
        payload = {key: str(original.get(key, '')) for key in ('topic_brief', 'idea_id', 'primary_keyword')}
    else:
        return None
    root_run = run if root == str(run['id']) else lookup_run(int(root))
    if not valid_run(root_run):
        return None
    if (attempt == 0) != (root == str(run['id'])):
        return None
    if attempt and (run.get('event') != 'workflow_dispatch' or not RECOVERY_TITLE.fullmatch(run.get('display_title', ''))):
        return None
    if issue:
        match = ISSUE_TITLE.match(root_run.get('display_title', ''))
        if root_run.get('event') != 'issues' or not match or match.group(1) != issue:
            return None
    elif root_run.get('event') != 'workflow_dispatch':
        return None
    return {'action': action, 'slot': slot, 'target_slug': slug,
            'expected_source_sha': sha, 'issue_number': issue, 'request_root': root,
            'recovery_attempt': str(attempt + 1), 'stage_only': 'false', 'dry_run': 'false', **payload}


def choose_recovery(runs, receipt_for, lookup_run, issue_open, *, today, now, planning_allowed=None):
    """Newest receipt per root wins; complete or exhausted roots cannot replay."""
    if any(r.get('status') in ACTIVE for r in runs):
        return None
    seen = set()
    for run in runs:
        if not valid_run(run):
            continue
        # Do not spend runner time enumerating ancient artifacts.
        updated = datetime.fromisoformat(run['updated_at'].replace('Z', '+00:00'))
        if updated < now - timedelta(days=3):
            continue
        receipt = receipt_for(run)
        if not receipt:
            continue
        root = str(receipt.get('request_root', ''))
        if not ID.fullmatch(root) or root in seen:
            continue
        seen.add(root)
        issue = str(receipt.get('request_issue', ''))
        if issue and (not ID.fullmatch(issue) or not issue_open(int(issue))):
            continue
        # A valid completed issue that remains open (e.g. report failure) needs
        # only an exact audit/resume, not a replacement article.
        if complete_receipt(receipt) and not issue:
            continue
        if run.get('conclusion') not in {'failure', 'timed_out', 'cancelled', 'success'}:
            continue
        if updated > now - timedelta(minutes=5):
            continue
        target = retry_identity(receipt, run, lookup_run)
        if not target or not (today - timedelta(days=2) <= datetime.strptime(target['slot'], '%Y-%m-%d').date() <= today):
            continue
        # A pending retry may have been cancelled before it could save a receipt.
        # Bound repeat dispatches of the same parent even in that case.
        prior = sum(1 for r in runs if (m := RECOVERY_TITLE.fullmatch(r.get('display_title', ''))) and m.group(1) == str(run['id']))
        if prior >= MAX_RETRIES:
            continue
        # Skip blocked identity-less daily roots rather than starving older
        # exact-source recovery requests behind them.
        if (target['action'] == 'daily'
                and (planning_allowed is None or not planning_allowed(target['slot']))):
            continue
        return int(run['id']), target
    return None


def catalog_and_candidates(repo, slot):
    sha = api(repo, 'branches/main')['commit']['sha']
    occupied = set()
    for path in ('src/data/posts.json', 'src/data/postsRecent.json'):
        posts = api(repo, f'contents/{path}?ref={sha}', raw=True)
        if not isinstance(posts, list) or any(not isinstance(p, dict) or not isinstance(p.get('date'), str) for p in posts):
            raise ValueError(f'Invalid article catalog: {path}')
        occupied.update(p.get('slug') or p.get('id') or '<unknown>' for p in posts if p['date'] == slot)
    prs = api(repo, 'pulls?state=open&per_page=100')
    if not isinstance(prs, list) or len(prs) >= 100 or any(not isinstance(p, dict) for p in prs):
        raise ValueError('RECOVERY_CANDIDATE_INVENTORY_INCOMPLETE')
    candidates = [p for p in prs if (p.get('head') or {}).get('ref', '').startswith('content/kesher-')
                  and f'Publication slot: `{slot}`' in (p.get('body') or '')]
    return occupied, candidates


def daily_candidate_blockers(candidates, runs, receipt_for, *, slot, now):
    """Exclude only exact, successfully staged custom IssueOps candidates.

    An unknown, expired or conflicting identity remains a blocker. This is
    only for fresh daily planning; recovery keeps its original stricter gate.
    """
    if not candidates:
        return []
    pending = {p['number']: p for p in candidates}
    custom = set()
    conflicting = set()
    for run in runs:
        if not valid_run(run):
            continue
        updated = datetime.fromisoformat(run['updated_at'].replace('Z', '+00:00'))
        if updated < now - timedelta(days=3):
            continue
        receipt = receipt_for(run)
        if not isinstance(receipt, dict) or receipt.get('slot') != slot:
            continue
        number = receipt.get('pr_number')
        if type(number) is not int or number not in pending:
            continue
        pr = pending[number]
        slug = str(receipt.get('slug', ''))
        sha = str(receipt.get('source_sha256', ''))
        branch = (pr.get('head') or {}).get('ref', '')
        body = pr.get('body') or ''
        match = ISSUE_TITLE.match(run.get('display_title', ''))
        exact = (SLUG.fullmatch(slug) and SHA.fullmatch(sha)
                 and branch == f'content/kesher-{slug}-{sha[:12]}'
                 and f'Source slug: `{slug}`' in body
                 and f'NotebookLM source SHA256: `{sha}`' in body
                 and f'Publication slot: `{slot}`' in body)
        if (exact and run.get('event') == 'issues' and match
                and run.get('conclusion') == 'success'
                and receipt.get('action') == 'run_now'
                and receipt.get('stage_only') is True
                and receipt.get('dry_run') is False
                and receipt.get('contract_complete') is False
                and receipt.get('status') in {'candidate_pr_pending_ci_and_authority', 'candidate_pr_exists'}
                and str(receipt.get('request_issue', '')) == match.group(1)
                and str(receipt.get('request_root', '')) == str(run['id'])
                and type(receipt.get('recovery_attempt')) is int
                and receipt['recovery_attempt'] == 0):
            custom.add(number)
        else:
            conflicting.add(number)
    return [pr for pr in candidates if pr['number'] not in custom - conflicting]


def scheduled_staging_decision(*, local, reviewed_main, actual_main, workflow_state,
                               runs, pulls, posts, trend):
    """Plan *candidate-only* work independently of the legacy mutating tick.

    No recovery, provider, release or legacy-state effect. Hold on uncertainty
    or any unresolved article candidate, even if from another slot.
    """
    def hold(reason):
        return {'allow': 'false', 'reason': reason}
    if (not re.fullmatch(r'[a-f0-9]{40}', str(reviewed_main))
            or actual_main != reviewed_main or workflow_state != 'active'):
        return hold('staging_scheduler_identity_changed')
    if local.hour < 1:
        return hold('before_daily_window')
    if (not isinstance(runs, list) or len(runs) >= 100
            or any(not isinstance(x, dict) or x.get('status') not in
                   ACTIVE | {'completed'} for x in runs)):
        return hold('publisher_inventory_incomplete')
    if any(x['status'] in ACTIVE for x in runs):
        return hold('publisher_active')
    if (not isinstance(pulls, list) or len(pulls) >= 100
            or any(not isinstance(x, dict) or not isinstance(x.get('head'), dict)
                   or not isinstance(x['head'].get('ref'), str)
                   or not isinstance(x.get('title'), str) for x in pulls)):
        return hold('candidate_inventory_incomplete')
    if any(x['head']['ref'].startswith(('content/', 'owner/'))
           or x['title'].startswith(('Publish Kesher article:', 'KESHER parenting article:')) for x in pulls):
        return hold('existing_candidate_backlog')
    if (not isinstance(posts, list) or any(not isinstance(p, dict)
            or not isinstance(p.get('date'), str) for p in posts)):
        return hold('catalog_inventory_incomplete')
    slot = local.date().isoformat()
    if any(p['date'] == slot for p in posts):
        return hold('slot_already_occupied')
    attempts = [x for x in runs
                if x.get('display_title') == f'Kesher Scheduled Editorial Stage - {slot}'
                and (x.get('actor') or {}).get('login') == 'github-actions[bot]']
    if len(attempts) >= 3:
        return hold('daily_staging_attempt_budget_exhausted')
    if not isinstance(trend, tuple) or len(trend) != 2 or not isinstance(trend[1], dict):
        return hold('validated_editorial_input_required')
    return {'allow': 'true', 'slot': slot, 'stage_only': 'true'}


def trend_identity(trend):
    number, post = trend
    if type(number) is not int or number < 1 or not isinstance(post, dict):
        raise ValueError('INVALID_STAGING_TREND_IDENTITY')
    return f"{number}:" + hashlib.sha256(json.dumps(post, sort_keys=True, ensure_ascii=False,
                                                  separators=(',', ':')).encode()).hexdigest()


def select_staging(repo, local, client, *, downstream=False):

    from scripts.kesher_cloud_article_generator import load_all_posts
    from scripts.kesher_daily_trend import load_daily_trend
    sha = os.environ.get('GITHUB_SHA', '')
    expected_path = WORKFLOW_PATH if downstream else '.github/workflows/kesher-content-controller.yml'
    expected_event = 'workflow_dispatch' if downstream else 'schedule'
    self_id = None
    upstream_id = os.environ.get('GITHUB_RUN_ID', '')
    upstream_attempt = os.environ.get('GITHUB_RUN_ATTEMPT', '')
    if downstream:
        raw_id = os.environ.get('GITHUB_RUN_ID', '')
        if (not ID.fullmatch(raw_id) or os.environ.get('GITHUB_ACTOR') != 'github-actions[bot]'
                or os.environ.get('GITHUB_RUN_ATTEMPT') != '1'):
            return {'allow':'false','reason':'staging_scheduler_wrong_invocation'}
        self_id = int(raw_id)
        identity_parts = os.environ.get('SCHEDULER_IDENTITY', '').split(':')
        if len(identity_parts) != 5 or identity_parts[0] != sha:
            return {'allow':'false','reason':'staging_input_changed'}
        upstream_id, upstream_attempt = identity_parts[1:3]
    if not ID.fullmatch(upstream_id) or upstream_attempt != '1':
        return {'allow':'false','reason':'staging_scheduler_wrong_invocation'}
    if (repo != 'yanivsa/kesher-website'
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'
            or os.environ.get('GITHUB_WORKFLOW_REF') != repo + '/' + expected_path + '@refs/heads/main'
            or os.environ.get('GITHUB_EVENT_NAME') != expected_event):
        return {'allow':'false','reason':'staging_scheduler_wrong_invocation'}
    if downstream:
        upstream = api(repo, f'actions/runs/{upstream_id}')
        try:
            created = datetime.fromisoformat(upstream['created_at'].replace('Z','+00:00'))
            same_slot = created.tzinfo is not None and created.astimezone(local.tzinfo).date() == local.date()
        except (KeyError, TypeError, AttributeError, ValueError):
            same_slot = False
        if (upstream.get('id') != int(upstream_id) or upstream.get('workflow_id') != 337960554
                or upstream.get('event') != 'schedule' or not same_slot
                or upstream.get('path', '').split('@')[0] != '.github/workflows/kesher-content-controller.yml'
                or upstream.get('head_sha') != sha or upstream.get('head_branch') != 'main'
                or upstream.get('run_attempt') != int(upstream_attempt)):
            return {'allow':'false','reason':'staging_upstream_run_unverified'}
        jobs = api(repo, f'actions/runs/{upstream_id}/attempts/{upstream_attempt}/jobs?per_page=100')
        rows = jobs.get('jobs')
        if not isinstance(rows,list) or jobs.get('total_count') != len(rows):
            return {'allow':'false','reason':'staging_upstream_job_unverified'}
        scheduler = [job for job in rows if job.get('name') == 'nightly_daily']
        steps = scheduler[0].get('steps',[]) if len(scheduler) == 1 else []
        dispatch = [step for step in steps if step.get('name') == 'Dispatch candidate-only KESHER daily request']
        if len(dispatch) != 1 or not (dispatch[0].get('status') == 'in_progress'
                                     or dispatch[0].get('conclusion') == 'success'):
            return {'allow':'false','reason':'staging_upstream_job_unverified'}
    main = api(repo, 'branches/main')['commit']['sha']
    state = api(repo, 'actions/workflows/337960554').get('state')
    day_start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    day_query = day_start.strftime('%Y-%m-%dT%H:%M:%SZ')
    history = api(repo, f'actions/workflows/{WORKFLOW}/runs?created=%3E%3D{day_query}&per_page=100')
    runs = history.get('workflow_runs')
    if not isinstance(runs,list) or history.get('total_count') != len(runs):
        return {'allow':'false','reason':'publisher_inventory_incomplete'}
    if downstream:
        exact = [x for x in runs if x.get('id') == self_id]
        if len(exact) != 1 or exact[0].get('head_sha') != sha or exact[0].get('head_branch') != 'main':
            return {'allow':'false','reason':'staging_current_run_unverified'}
        runs = [x for x in runs if x.get('id') != self_id]
    for status in sorted(ACTIVE):
        page = api(repo, f'actions/workflows/{WORKFLOW}/runs?status={status}&per_page=100')
        rows = page.get('workflow_runs')
        if (not isinstance(rows, list) or page.get('total_count') != len(rows)
                or any(x.get('id') != self_id or self_id is None for x in rows)):
            return {'allow':'false','reason':'publisher_active_or_inventory_unknown'}
    # Fetch the complete bounded open-PR inventory, not a slot-only subset.
    pulls = api(repo, 'pulls?state=open&per_page=100')
    posts = load_all_posts()
    args = dict(local=local, reviewed_main=sha, actual_main=main,
                workflow_state=state, runs=runs, pulls=pulls, posts=posts)
    early = scheduled_staging_decision(**args, trend=None)
    if early['reason'] != 'validated_editorial_input_required':
        return early
    # All active release/provider jobs are holds, even when the legacy job failed.
    for worker in ('kesher-daily-video.yml','kesher-short-v4.yml','deploy.yml',
                   'kesher-media-worker.yml','kesher-article-worker.yml',
                   'kesher-article-merge.yml'):
        for status in sorted(ACTIVE):
            data = api(repo, f'actions/workflows/{worker}/runs?status={status}&per_page=100')
            if data.get('total_count') != 0 or data.get('workflow_runs') != []:
                return {'allow':'false','reason':'child_active_or_inventory_unknown'}
    try:
        trend = load_daily_trend(client, local.date().isoformat(), posts)
    except (OSError, ValueError, TypeError, KeyError):
        return {'allow':'false','reason':'validated_editorial_input_required'}
    # Recheck exact current revision and registered scheduler before dispatch.
    args['actual_main'] = api(repo, 'branches/main')['commit']['sha']
    args['workflow_state'] = api(repo, 'actions/workflows/337960554').get('state')
    decision = scheduled_staging_decision(**args, trend=trend)
    if decision['allow'] == 'true':
        identity = ':'.join((sha, upstream_id, upstream_attempt, trend_identity(trend)))
        for previous in runs:
            if (previous.get('display_title') != f"Kesher Scheduled Editorial Stage - {decision['slot']}"
                    or (previous.get('actor') or {}).get('login') != 'github-actions[bot]'
                    or previous.get('conclusion') != 'success'
                    or previous.get('head_sha') != sha or previous.get('run_attempt') != 1
                    or not valid_run(previous)):
                continue
            prior = read_receipt(client, previous)
            if (isinstance(prior, dict)
                    and prior.get('status') == 'editorial_candidate_ready_image_authority_required'
                    and prior.get('contract_complete') is False
                    and prior.get('publication_authorized') is False
                    and prior.get('stage_only') is True
                    and prior.get('snapshot_only') is True
                    and prior.get('requires_revalidation_before_consumption') is True
                    and prior.get('slot') == decision['slot']
                    and prior.get('candidate_post') == trend[1]
                    and re.fullmatch(sha + r':[1-9][0-9]*:1:' + re.escape(trend_identity(trend)),
                                     str(prior.get('scheduler_identity', '')))):
                return {'allow':'false','reason':'exact_editorial_artifact_already_staged'}
        if downstream:
            if (os.environ.get('SCHEDULER_IDENTITY') != identity or
                    os.environ.get('SCHEDULER_SLOT') != decision['slot']):
                return {'allow':'false','reason':'staging_input_changed'}
            # This route prepares an editorial artifact, not a PR with an
            # unapproved fallback photo. No provider or repository mutations.
            decision['candidate_post'] = trend[1]
        decision['scheduler_identity'] = identity
    return decision


def scheduled_stage_receipt(repo, local, client):
    decision = select_staging(repo, local, client, downstream=True)
    post = decision.pop('candidate_post', None)
    return {'action': 'daily', 'slot': local.date().isoformat(),
            'status': ('editorial_candidate_ready_image_authority_required'
                       if decision['allow'] == 'true' else decision['reason']),
            'stage_only': True, 'contract_complete': False,
            'publication_authorized': False, 'candidate_post': post,
            'snapshot_only': True, 'requires_revalidation_before_consumption': True,
            'scheduler_identity': decision.get('scheduler_identity', '')}


def output(fields):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as stream:
        for key, value in fields.items():
            delimiter = uuid.uuid4().hex
            stream.write(f'{key}<<{delimiter}\n{value}\n{delimiter}\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['select', 'select-staging', 'scheduled-stage', 'resolve', 'report'])
    parser.add_argument('--run-id', type=int)
    parser.add_argument('--receipt')
    parser.add_argument('--issue', default='')
    args = parser.parse_args()
    repo = os.environ.get('GITHUB_REPOSITORY', 'yanivsa/kesher-website')
    if args.mode == 'report':
        try:
            data = json.loads(Path(args.receipt).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            data = {}
        valid = os.environ.get('PUBLISH_OUTCOME') == 'success' and complete_receipt(data, issue=args.issue)
        if valid:
            body = ('### ✅ תהליך הפרסום הושלם ואומת\n\n'
                    f'- מאמר: {data["article_url"]}\n- וידאו: {data["long_video_url"]}\n- שורט: {data["short_video_url"]}\n'
                    f'- מקור: `{data["source_sha256"]}`\n- ריצה: https://github.com/{repo}/actions/runs/{os.environ["GITHUB_RUN_ID"]}')
            subprocess.run(['gh', 'issue', 'close', args.issue, '--repo', repo, '--reason', 'completed', '--comment', body], check=True)
        else:
            print('::notice::Issue remains open: no complete three-link receipt.')
            subprocess.run(['gh', 'issue', 'comment', args.issue, '--repo', repo, '--body',
                f'טרם הושלם חוזה הפרסום המלא. הבקשה נשארת פתוחה. ריצה: https://github.com/{repo}/actions/runs/{os.environ["GITHUB_RUN_ID"]}'], check=True)
            if os.environ.get('PUBLISH_OUTCOME') == 'success' and (
                not isinstance(data, dict) or not data.get('action') or
                (data.get('action') in {'daily', 'run_now', 'resume'} and not (data.get('stage_only') is True or data.get('dry_run') is True))
            ):
                return 1
        return 0
    client = GitHubActionsClient(os.environ['GH_TOKEN'], repo)
    lookup_run = lambda run_id: api(repo, f'actions/runs/{run_id}')
    def issue_open(num):
        item = api(repo, f'issues/{num}')
        return item.get('state') == 'open' and item.get('author_association') in {'OWNER', 'MEMBER', 'COLLABORATOR'}
    def receipt_for(run):
        receipt = read_receipt(client, run)
        if receipt is not None:
            return receipt
        if run.get('conclusion') in {'failure', 'cancelled', 'timed_out'} and not RECOVERY_TITLE.fullmatch(run.get('display_title', '')):
            return unstarted_receipt(run, api(repo, f"actions/runs/{run['id']}/jobs?filter=all&per_page=100"),
                                     lambda num: api(repo, f'issues/{num}'))
        return None

    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo('Asia/Jerusalem'))
    if args.mode == 'select-staging':
        output(select_staging(repo, local, client))
        return 0
    if args.mode == 'scheduled-stage':
        receipt = scheduled_stage_receipt(repo, local, client)
        Path(args.receipt).write_text(json.dumps(receipt, ensure_ascii=False), encoding='utf-8')
        return 0
    runs = api(repo, f'actions/workflows/{WORKFLOW}/runs?per_page=100')['workflow_runs']
    if args.mode == 'resolve':
        run = lookup_run(args.run_id)
        receipt = receipt_for(run)
        identity = retry_identity(receipt, run, lookup_run)
        if not identity or (identity['issue_number'] and not issue_open(int(identity['issue_number']))):
            raise ValueError('RECOVERY_IDENTITY_NOT_ADMITTED')
        if not (local.date() - timedelta(days=2) <= datetime.strptime(identity['slot'], '%Y-%m-%d').date() <= local.date()):
            raise ValueError('RECOVERY_SLOT_EXPIRED')
        # Ensure no other attempt of this root has already completed after the
        # selected parent. Concurrent publisher jobs remain serialized.
        for newer in runs:
            if newer.get('id') == args.run_id:
                break
            if valid_run(newer):
                other = read_receipt(client, newer)
                if other and str(other.get('request_root', '')) == identity['request_root']:
                    raise ValueError('RECOVERY_PARENT_SUPERSEDED')
        if identity['action'] == 'daily':
            occupied, candidates = catalog_and_candidates(repo, identity['slot'])
            if occupied:
                raise ValueError('RECOVERY_PLANNING_SLOT_ALREADY_OCCUPIED')
            if candidates:
                raise ValueError('RECOVERY_PLANNING_SLOT_HAS_OPEN_CANDIDATE')
        if identity['action'] == 'resume' and isinstance(receipt.get('candidate_post'), dict):
            path = Path(os.environ['RUNNER_TEMP']) / 'kesher-recovery-candidate.json'
            path.write_text(json.dumps(receipt['candidate_post'], ensure_ascii=False), encoding='utf-8')
            identity['article_json'] = str(path)
        output(identity)
        return 0
    if any(r.get('status') in ACTIVE for r in runs):
        output({'allow': 'false', 'reason': 'publisher_active'})
        return 0
    for worker in ('kesher-daily-video.yml', 'kesher-short-v4.yml', 'deploy.yml'):
        if any(r.get('status') in ACTIVE for r in api(repo, f'actions/workflows/{worker}/runs?per_page=30')['workflow_runs']):
            output({'allow': 'false', 'reason': 'child_active'})
            return 0
    slot = local.date().isoformat()
    occupied, candidates = catalog_and_candidates(repo, slot)
    # The scheduled 01:00 request is retried on a later canonical tick if it
    # was blocked by an in-flight IssueOps request. It never starts a second
    # article for a populated slot or an open candidate.
    daily_seen = any(r.get('display_title') == f'Kesher Publish (daily) - {slot}'
                     and (r.get('actor') or {}).get('login') == 'github-actions[bot]' for r in runs)
    if (local.hour >= 1 and not occupied and not daily_seen
            and not daily_candidate_blockers(candidates, runs, receipt_for, slot=slot, now=now)):
        output({'allow': 'true', 'slot': slot, 'recovery_run_id': ''})
        return 0
    def planning_allowed(target_slot):
        existing, pending = catalog_and_candidates(repo, target_slot)
        return not existing and not pending

    choice = choose_recovery(runs, receipt_for, lookup_run, issue_open,
                             today=local.date(), now=now,
                             planning_allowed=planning_allowed)
    if choice:
        run_id, identity = choice
        output({'allow': 'true', 'slot': identity['slot'], 'recovery_run_id': run_id})
        return 0
    output({'allow': 'false', 'reason': 'no_safe_work'})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
