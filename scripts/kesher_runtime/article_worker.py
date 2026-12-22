"""Command-bound article session creation and quiescence before PR mutation.

One invocation observes once and exits. The canonical controller owns backoff,
semantic stall detection and repair. A visible PR is not permission to mutate a
branch while its Jules session is still running.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path

from .article_verification import GitHubArticleReader
from .github import GitHubError
from .identity import SlotIdentity, digest, require_sha
from .jules import Jules, JulesError, session_name
from .state import ClaimRejected, StateConflict, StateInvalid
from .worker_entry import actions_admission

REPOSITORY = 'yanivsa/kesher-website'
from .article_quiescence import SOURCE_CONTEXT, assert_article_quiescent, is_master_article_pr, canonical_writer_pr
class LazyJules:
    """Construct the legacy provider only if a legacy PR actually needs it."""
    def __init__(self, factory):
        self._factory = factory
        self._instance = None

    def _get(self):
        if self._instance is None:
            self._instance = self._factory()
        return self._instance

    def __getattr__(self, name):
        return getattr(self._get(), name)


class ArticleRepository:
    def __init__(self, github, repo=REPOSITORY):
        if repo != REPOSITORY:
            raise ValueError('Unsupported article repository')
        self.github, self.repo = github, repo
        self.reader = GitHubArticleReader(github, repo)

    def pages(self, path):
        result = []
        for page in range(1, 101):
            rows = self.github.request('GET', f'/repos/{self.repo}/{path}&per_page=100&page={page}')
            if not isinstance(rows, list):
                raise StateInvalid('Invalid article PR inventory')
            result.extend(rows)
            if len(rows) < 100:
                return result
        raise StateInvalid('Incomplete article PR inventory')

    def snapshot(self, slot: str) -> dict:
        SlotIdentity(slot)
        main = self.github.request('GET', f'/repos/{self.repo}/git/ref/heads/main')['object']['sha']
        require_sha(main, 40)
        posts = self.reader.catalog(main)
        published = [post for post in posts if post.get('date') == slot]
        ids = {post['id'] for post in posts}
        prs = []
        for pr in self.pages('pulls?state=open'):
            if not str(pr.get('title', '')).startswith('Publish Kesher article:'):
                continue
            paths = [row['filename'] for row in self.pages(f'pulls/{pr["number"]}/files?')]
            if 'src/data/posts.json' not in paths:
                continue
            head = pr['head']['sha']; require_sha(head, 40)
            head_posts = json.loads(self.reader.content(head, 'src/data/posts.json'))
            candidates = [post for post in head_posts if post.get('date') == slot and post.get('id') not in ids]
            if not candidates:
                continue
            if (len(candidates) != 1 or pr.get('base', {}).get('ref') != 'main'
                    or (pr['head'].get('repo') or {}).get('full_name') != self.repo):
                raise JulesError('ARTICLE_PR_IDENTITY_MISMATCH')
            prs.append({'number': pr['number'], 'head_sha': head, 'slot': slot, 'pull': pr})
        if self.github.request('GET', f'/repos/{self.repo}/git/ref/heads/main')['object']['sha'] != main:
            raise StateConflict('Main changed during article inventory')
        return {'main_sha': main, 'published': published, 'prs': prs, 'posts': posts}


def _result(context, result: dict) -> dict:
    context.checkpoint('execution_result', result, phase='STARTED' if result['status'] == 'waiting' else 'OUTPUT_CREATED')
    return result


def _waiting(context, name: str | None, *, failure_class='JULES_PENDING') -> dict:
    return _result(context, {'status': 'waiting', 'failure_class': failure_class, 'session_name': name})


def _ready(context, pr: dict, names: list[str]) -> dict:
    context.checkpoint('article_pr_settled', {**pr, 'sessions': sorted(names)}, phase='OUTPUT_CREATED')
    return _result(context, {'status': 'pr_ready', 'pr_number': pr['number'], 'pr_head_sha': pr['head_sha']})


def _outputs(row: dict) -> list[int]:
    numbers = []
    for output in row.get('outputs') or []:
        pr = output.get('pullRequest')
        if not pr:
            continue
        match = re.fullmatch(r'https://github\.com/yanivsa/kesher-website/pull/([1-9][0-9]*)', str(pr.get('url', '')))
        if not match:
            raise JulesError('JULES_OUTPUT_IDENTITY_MISMATCH')
        numbers.append(int(match[1]))
    if len(set(numbers)) > 1:
        raise JulesError('DUPLICATE_PR')
    return sorted(set(numbers))


def run_normalization(context, api, repository) -> dict:
    from .article_normalize_worker import GitNormalization, normalize_article
    command = context._owned(context.store.load().state)
    number = command['inputs'].get('pr_number', '')
    if not re.fullmatch(r'[1-9][0-9]*', number):
        raise StateInvalid('Normalization needs an exact PR number')
    github = repository.github
    main = github.request('GET', f'/repos/{repository.repo}/git/ref/heads/main')['object']['sha']
    if main != context.code_sha:
        raise JulesError('CODE_CHANGED')
    pr = github.request('GET', f'/repos/{repository.repo}/pulls/{number}')
    branch = GitNormalization(Path.cwd())
    if branch._git('remote', 'get-url', 'origin').removesuffix('.git') != 'https://github.com/' + REPOSITORY:
        raise StateInvalid('Unexpected production article remote')
    result = normalize_article(context, pr, branch,
        prove_quiescent=lambda current: assert_article_quiescent(context, api, current))
    return _result(context, {'status': 'normalized', **result})


def run_image(context, api, repository) -> dict:
    from .article_image_worker import GitImageBranch, GitHubImageBlobs, GitHubImagePull, attach_image, select_image
    from .article_images import provider_functions
    command = context._owned(context.store.load().state)
    number = command['inputs'].get('pr_number', '')
    if not re.fullmatch(r'[1-9][0-9]*', number):
        raise StateInvalid('Image attachment needs an exact PR number')
    github = repository.github
    if github.request('GET', f'/repos/{repository.repo}/git/ref/heads/main')['object']['sha'] != context.code_sha:
        raise JulesError('CODE_CHANGED')
    branch = GitImageBranch(Path.cwd())
    if branch.git._git('remote', 'get-url', 'origin').removesuffix('.git') != 'https://github.com/' + REPOSITORY:
        raise StateInvalid('Unexpected production article remote')
    pull = GitHubImagePull(github, repository.repo, int(number))
    providers, blobs = provider_functions(Path.cwd()), GitHubImageBlobs(github, repository.repo)
    used = branch.used_hashes()
    result = attach_image(context, pull.get(), branch, pull,
        lambda post: select_image(context, post, int(number), providers, blobs, used),
        prove_quiescent=lambda current: assert_article_quiescent(context, api, current,
            settled_head_sha=command['inputs']['pr_head_sha']))
    return _result(context, {'status': 'image_attached', **result})


def _prior(context, name, *, field='receipts'):
    rows = [row[field][name] for row in context.store.load().state['commands'].values()
            if row['target'] == context.target.to_dict() and name in row[field]]
    values = {digest(row['evidence'] if field == 'receipts' else row['request']):
              row['evidence'] if field == 'receipts' else row['request'] for row in rows}
    if len(values) > 1:
        raise StateInvalid('Conflicting canonical article intents')
    return next(iter(values.values()), None)


def _draft(context, repository, snapshot, generate):
    from scripts.kesher_autonomous_writer import RouterQuotaWait, RouterAuthBlocked
    from scripts.kesher_daily_pipeline import source_metadata
    from scripts.kesher_cloud_article_generator import validate_article_candidate
    from scripts.kesher_editorial_quality import candidate_errors
    from scripts.kesher_daily_trend import ARTICLE_FIELDS
    draft = _prior(context, 'free_writer_draft')
    if draft is None:
        try:
            post = generate(context.target.slot, existing_posts=snapshot['posts'])
        except RouterQuotaWait as exc:
            return _result(context, {'status': 'waiting', 'failure_class': 'WRITER_QUOTA_WAIT', 'retry_at': exc.retry_at})
        except RouterAuthBlocked:
            raise JulesError('AUTH_SCOPE_INVALID') from None
        if not isinstance(post, dict):
            raise JulesError('WRITER_EDITORIAL_RETRY')
        allowed = ARTICLE_FIELDS | {'id', 'slug', 'date', 'updatedAt', 'author', 'controllerManaged', 'editorialBacklogId'}
        if set(post) - allowed or post.get('id') != post.get('slug') or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', str(post.get('slug', ''))) or post.get('date') != context.target.slot:
            raise StateInvalid('FREE_WRITER_DRAFT_IDENTITY_INVALID')
        post = dict(post)
        post.pop('imageAlt', None)  # text-only draft; protected image worker owns alt text
        validate_article_candidate(post)
        if candidate_errors(post, snapshot['posts']):
            raise JulesError('WRITER_EDITORIAL_RETRY')
        draft = {'slot': context.target.slot, 'main_sha': snapshot['main_sha'], 'post': post,
                 'source_sha256': source_metadata(post)['content_sha256']}
        context.checkpoint('free_writer_draft', draft, phase='OUTPUT_CREATED')
    if (draft['slot'] != context.target.slot or draft['main_sha'] != snapshot['main_sha']
            or draft['source_sha256'] != source_metadata(draft['post'])['content_sha256']):
        raise JulesError('ARTICLE_DRAFT_BASE_CHANGED')
    return draft


def _stage(context, repository, snapshot, draft):
    github, base = repository.github, f'/repos/{repository.repo}'
    command = context._owned(context.store.load().state, require_current=True)
    branch = 'canonical/kesher-article/' + context.target.slot
    post = draft['post']
    title = 'Publish Kesher article: ' + post['title']
    body = ('Kesher-Origin: canonical-free-writer\nPublication slot: `' + context.target.slot +
            '`\nCanonical article slug: `' + post['slug'] + '`\nNotebookLM source SHA256: `' + draft['source_sha256'] + '`')
    def current():
        observed = repository.snapshot(context.target.slot)
        if observed['main_sha'] != context.code_sha or observed['published'] or observed['prs']:
            raise JulesError('ARTICLE_PR_CHANGED')
        context._owned(context.store.load().state, require_current=True)
    def read_ref():
        row = github.request('GET', base + '/git/ref/heads/' + branch, allow_404=True)
        return row['object']['sha'] if row else None
    previous = _prior(context, 'free_writer_ref', field='effects')
    if previous is None:
        if read_ref() is not None:
            raise JulesError('ARTICLE_ORPHAN_REF_UNADMITTED')
        current()
        historical = json.loads(repository.reader.content(context.code_sha, 'src/data/posts.json'))
        if not isinstance(historical, list):
            raise StateInvalid('Invalid exact article catalog')
        encoded = (json.dumps([post, *historical], ensure_ascii=False, indent=2) + '\n').encode()
        parent = github.request('GET', base + '/git/commits/' + context.code_sha)
        tree = parent['tree']['sha']; require_sha(tree, 40)
        blob = github.request('POST', base + '/git/blobs', {'content': base64.b64encode(encoded).decode(), 'encoding': 'base64'})['sha']; require_sha(blob, 40)
        new_tree = github.request('POST', base + '/git/trees', {'base_tree': tree, 'tree': [{'path': 'src/data/posts.json', 'mode': '100644', 'type': 'blob', 'sha': blob}]})['sha']; require_sha(new_tree, 40)
        author = {'name': 'Kesher Canonical Writer', 'email': 'actions@users.noreply.github.com', 'date': command['created_at']}
        commit = github.request('POST', base + '/git/commits', {'message': title, 'tree': new_tree, 'parents': [context.code_sha], 'author': author, 'committer': author})['sha']; require_sha(commit, 40)
        previous = {'branch': branch, 'head_sha': commit, 'main_sha': context.code_sha, 'source_sha256': draft['source_sha256']}
    if previous['branch'] != branch or previous['main_sha'] != context.code_sha or previous['source_sha256'] != draft['source_sha256']:
        raise JulesError('ARTICLE_DRAFT_BASE_CHANGED')
    decision = context.begin_effect('free_writer_ref', previous)
    head = read_ref()
    if head is None and decision.execute:
        current()
        # create-only ref: never update or force-push a previous candidate.
        github.request('POST', base + '/git/refs', {'ref': 'refs/heads/' + branch, 'sha': previous['head_sha']})
        head = read_ref()
    if head != previous['head_sha']:
        raise JulesError('ARTICLE_ORPHAN_REF_UNADMITTED')
    context.complete_effect('free_writer_ref', {'head_sha': head})
    request = {**previous, 'title': title, 'body': body}
    decision = context.begin_effect('free_writer_pr', request)
    if not decision.execute:
        # An unanswered PR request may have succeeded. Only exact inventory can adopt it.
        raise JulesError('ARTICLE_PR_CREATE_UNCERTAIN')
    current()
    github.request('POST', base + '/pulls', {'title': title, 'body': body, 'head': branch, 'base': 'main'})
    observed = repository.snapshot(context.target.slot)
    if len(observed['prs']) != 1:
        raise JulesError('ARTICLE_PR_CREATE_UNCERTAIN')
    return _adopt_free_pr(context, observed['prs'][0])


def _adopt_free_pr(context, pr):
    request = _prior(context, 'free_writer_pr', field='effects')
    pull = pr.get('pull') or {}
    if (not request or (pull.get('head') or {}).get('ref') != request['branch']
            or pull.get('body') != request['body'] or pull.get('title') != request['title']
            or pr['head_sha'] != request['head_sha']):
        raise JulesError('ARTICLE_PR_CHANGED')
    context.begin_effect('free_writer_pr', request)
    context.complete_effect('free_writer_pr', {'number': pr['number'], 'head_sha': pr['head_sha'], 'branch': request['branch']})
    return _ready(context, {k: pr[k] for k in ('number', 'head_sha', 'slot')}, [])


def run_article(context, api, repository, *, generate=None) -> dict:
    state = context.store.load().state
    command = context._owned(state)
    if not isinstance(context.target, SlotIdentity) or command['operation'] not in {'create_article', 'settle_article'}:
        raise ClaimRejected('Unsupported article worker operation')
    snapshot = repository.snapshot(context.target.slot)
    if snapshot['main_sha'] != context.code_sha:
        raise JulesError('CODE_CHANGED')
    if len(snapshot['published']) > 1:
        raise JulesError('SOURCE_AMBIGUOUS')
    if snapshot['published']:
        return _result(context, {'status': 'article_merged', 'main_sha': snapshot['main_sha'], 'post_sha256': digest(snapshot['published'][0])})
    if len(snapshot['prs']) > 1:
        raise JulesError('DUPLICATE_PR')
    pr = snapshot['prs'][0] if snapshot['prs'] else None
    legacy_owned = any(name.startswith('jules_create_') for row in state['commands'].values()
                       if row['target'] == context.target.to_dict() for name in row['effects'])
    if pr:
        expected = command['inputs']
        if expected and (expected.get('pr_number') != str(pr['number']) or expected.get('pr_head_sha') != pr['head_sha']):
            raise JulesError('ARTICLE_PR_CHANGED')
        exact = {k: pr[k] for k in ('number', 'head_sha', 'slot')}
        context.checkpoint('article_progress', exact, phase='MEANINGFUL_PROGRESS')
        pull = pr.get('pull') or {}
        if canonical_writer_pr(context, pull):
            return _ready(context, exact, [])
        if _prior(context, 'free_writer_pr', field='effects'):
            return _adopt_free_pr(context, pr)
        if is_master_article_pr(pull):
            return _ready(context, exact, [])
        # Legacy provider is strictly read-only. Never create/continue a session.
        names = []
        for listed in api.sessions():
            if listed.get('title') != 'Kesher article ' + context.target.slot:
                continue
            row = api.get(session_name(listed))
            if row.get('sourceContext') != SOURCE_CONTEXT:
                raise JulesError('JULES_IDENTITY_MISMATCH')
            numbers = _outputs(row)
            if numbers and numbers != [pr['number']]:
                raise JulesError('JULES_OUTPUT_IDENTITY_MISMATCH')
            names.append(session_name(row))
            if row.get('state') not in {'COMPLETED', 'FAILED'}:
                return _waiting(context, row['name'])
        return _ready(context, exact, names)
    if command['operation'] == 'settle_article':
        raise JulesError('ARTICLE_PR_MISSING')
    if legacy_owned:
        # An old external request with no observed PR is not permission to replace it.
        raise JulesError('LEGACY_ARTICLE_REQUEST_UNSETTLED')
    if generate is None:
        from scripts.kesher_autonomous_writer import generate_autonomous_article
        generate = generate_autonomous_article
    draft = _draft(context, repository, snapshot, generate)
    if draft.get('status') == 'waiting':
        return draft
    return _stage(context, repository, snapshot, draft)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command_id')
    args = parser.parse_args(argv)
    context = None
    try:
        admission = actions_admission(args.command_id, attach=True)
        context = admission.context
        api = LazyJules(lambda: Jules(os.environ.get('JULES_API_KEY', '')))
        repository = ArticleRepository(context.store.github)
        if admission.command['operation'] == 'normalize_article':
            result = run_normalization(context, api, repository)
        elif admission.command['operation'] == 'attach_image':
            result = run_image(context, api, repository)
        else:
            result = run_article(context, api, repository)
        context.finish()
        print('ARTICLE_COMMAND_RESULT:' + result['status'])
        return 0
    except (JulesError, GitHubError, StateInvalid, StateConflict, OSError, ValueError) as exc:
        failure = exc.failure_class if isinstance(exc, JulesError) else 'TRANSIENT_API' if isinstance(exc, (GitHubError, OSError, StateConflict)) else 'WORKER_FAILED'
        if context is not None:
            try:
                context.finish(failure={'class': failure})
            except (GitHubError, StateInvalid, StateConflict):
                pass  # Controller reconciles the exact run; never report success.
        print('ARTICLE_COMMAND_FAILED:' + failure, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
