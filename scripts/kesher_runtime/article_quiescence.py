"""Shared article settling gate for legacy Jules and exact Master-owned PRs."""
import re

from .identity import digest
from .jules import JulesError, session_name

SOURCE_CONTEXT = {'source': 'sources/github/yanivsa/kesher-website', 'githubRepoContext': {'startingBranch': 'main'}}
MASTER_ORIGIN = 'Kesher-Origin: master-active-supervisor'
MASTER_BRANCH = re.compile(r'^master/kesher-article/[0-9]{4}-[0-9]{2}-[0-9]{2}-[^/\s]+$')


def is_master_article_pr(pr: dict) -> bool:
    """Recognize only an explicitly marked Master branch; either signal alone fails closed."""
    if not isinstance(pr, dict):
        return False
    head = pr.get('head') or {}
    body = pr.get('body') or ''
    return (isinstance(head.get('ref'), str) and MASTER_BRANCH.fullmatch(head['ref']) is not None
            and isinstance(body, str) and any(line.strip() == MASTER_ORIGIN for line in body.splitlines()))


def canonical_writer_pr(context, pr: dict) -> bool:
    """Only an exact durable creation receipt proves canonical writer ownership."""
    head = pr.get('head') or {}
    if (head.get('ref') != 'canonical/kesher-article/' + context.target.slot
            or (head.get('repo') or {}).get('full_name') != context.store.repo
            or (pr.get('base') or {}).get('ref') != 'main' or pr.get('state') != 'open'):
        return False
    for row in context.store.load().state['commands'].values():
        effect = row['effects'].get('free_writer_pr')
        if row['target'] != context.target.to_dict() or not effect or not effect.get('receipt'):
            continue
        receipt, request = effect['receipt'], effect['request']
        if (receipt.get('number') == pr.get('number') and receipt.get('branch') == head['ref']
                and request.get('branch') == head['ref'] and isinstance(pr.get('body'), str)
                and all(pr['body'].splitlines().count(line) == 1 for line in request.get('body', '').splitlines())
                and request.get('body', '').startswith('Kesher-Origin: canonical-free-writer\n')):
            return True
    return False


def assert_article_quiescent(context, api, pr: dict, *, settled_head_sha=None) -> list[str]:
    """Prove the exact PR is safe to mutate; Master PRs do not depend on Jules."""
    settled_head_sha = settled_head_sha or pr['head']['sha']
    if is_master_article_pr(pr) or canonical_writer_pr(context, pr):
        evidence = {'number': pr['number'], 'head_sha': pr['head']['sha'],
                    'settled_head_sha': settled_head_sha, 'origin': 'master-active-supervisor' if is_master_article_pr(pr) else 'canonical-free-writer', 'sessions': []}
        context.checkpoint('article_quiescence_' + digest(evidence)[:24], evidence, phase='STARTED')
        return []

    state = context.store.load().state
    proofs = [receipt['evidence'] for command in state['commands'].values()
              if command['target'] == context.target.to_dict() and command['outcome'] == 'succeeded'
              for name, receipt in command['receipts'].items() if name == 'article_pr_settled'
              and receipt['evidence'].get('number') == pr['number']
              and receipt['evidence'].get('head_sha') == settled_head_sha]
    if not proofs:
        raise JulesError('JULES_PENDING')
    names = {name for proof in proofs for name in proof['sessions']}
    names.update(session_name(row) for row in api.sessions()
                 if row.get('title') == 'Kesher article ' + context.target.slot)
    for name in sorted(names):
        row = api.get(name)
        if (session_name(row) != name or row.get('sourceContext') != SOURCE_CONTEXT
                or row.get('title') != 'Kesher article ' + context.target.slot):
            raise JulesError('JULES_IDENTITY_MISMATCH')
        if row.get('state') not in {'COMPLETED', 'FAILED'}:
            raise JulesError('JULES_PENDING')
    evidence = {'number': pr['number'], 'head_sha': pr['head']['sha'],
                'settled_head_sha': settled_head_sha, 'sessions': sorted(names)}
    context.checkpoint('article_quiescence_' + digest(evidence)[:24], evidence, phase='STARTED')
    return sorted(names)
