"""Read-only protected merge diagnostics; never an authorization or send route."""
from .article_merge import _check_pr, _main
from .article_validation import validation_for_pr
from .identity import digest, require_sha
from .github import GitHubError
from .jules import JulesError
from .state import StateInvalid

APP_ID = 15368


def inspect_readiness(github, repo, state, slot, inputs, *, required_context):
    """Context is an explicit proposed owner policy, not evidence of approval.

    Existing production ports cannot attest exclusive policy administration
    and writer/PR metadata fencing. Therefore every receipt remains HOLD.
    """
    blockers = {'NATIVE_EXCLUSIVE_WRITER_POLICY_FENCE_UNAVAILABLE',
                'OWNER_POLICY_APPROVAL_NOT_VERIFIED',
                'NATIVE_STRICT_MERGE_ENFORCEMENT_NOT_VERIFIED'}
    evidence = {}
    api = '/repos/' + repo
    base, head = inputs['validation_base_sha'], inputs['pr_head_sha']
    def get(path):
        return github.request('GET', api + path)
    def snapshot():
        return {
            'main': _main(github, repo),
            'repo': get(''),
            'branch': get('/branches/main'),
            'protection': get('/branches/main/protection'),
            'rules': get('/rules/branches/main?per_page=100&page=1'),
            'pr': get('/pulls/' + inputs['pr_number']),
        }
    def stable(s):
        # Ignore unrelated counters and volatile PR mergeability computations.
        p = s['pr']
        r = s['repo']
        b = s['branch']
        return dict(main=s['main'], repo={k:r.get(k) for k in
                    ('id','node_id','archived','default_branch','allow_merge_commit')},
                    branch={k:b.get(k) for k in ('name','protected','commit')},
                    protection=s['protection'], rules=s['rules'],
                    pr={k:p.get(k) for k in ('number','state','draft','merged','title','body','head','base')})
    try:
        require_sha(base, 40)
        require_sha(head, 40)
        if not isinstance(required_context, str) or not required_context.strip():
            raise ValueError('required context')
        first = snapshot()
        evidence['snapshot_sha256'] = digest(stable(first))
        if first['main'] != base:
            blockers.add('MAIN_CHANGED')
        r, b, p = first['repo'], first['branch'], first['protection']
        if (r.get('archived') is not False or r.get('default_branch') != 'main'
                or r.get('allow_merge_commit') is not True or not r.get('node_id')
                or b.get('name') != 'main' or b.get('protected') is not True
                or b.get('commit', {}).get('sha') != base):
            blockers.add('REPOSITORY_OR_BRANCH_POLICY_INVALID')
        checks = p.get('required_status_checks') or {}
        if (checks.get('strict') is not True
                or checks.get('contexts') != [required_context]
                or checks.get('checks') != [{'context': required_context, 'app_id': APP_ID}]):
            blockers.add('STRICT_APP_CHECK_POLICY_REQUIRED')
        if (p.get('enforce_admins', {}).get('enabled') is not True
                or any(p.get(k, {}).get('enabled') is not False for k in
                       ('allow_force_pushes','allow_deletions','required_linear_history','lock_branch'))
                or p.get('required_pull_request_reviews') is not None
                or p.get('restrictions') is not None
                or p.get('bypass_pull_request_allowances') not in (None, {})):
            blockers.add('CLASSIC_POLICY_UNSUPPORTED')
        if first['rules'] != []:
            blockers.add('APPLICABLE_RULES_NOT_EMPTY_OR_UNKNOWN')
        pr = first['pr']
        branch = _check_pr(pr, repo, inputs, base)
        commit = get('/git/commits/' + head)
        tree = commit['tree']['sha']
        require_sha(tree, 40)
        if commit.get('sha') != head or [x.get('sha') for x in commit['parents']] != [base]:
            blockers.add('HEAD_SOLE_PARENT_REQUIRED')
        validation = validation_for_pr(state, github, repo, slot, pr, base)
        v = validation.get('evidence', {})
        if (validation.get('status') != 'verified'
                or any(v.get(k) != value for k,value in dict(base_sha=base, head_sha=head,
                    tree_sha=tree, pr_number=int(inputs['pr_number']),
                    body_sha256=inputs['pr_body_sha256']).items())):
            blockers.add('EXACT_CANONICAL_CI_REQUIRED')
        def check_snapshot():
            row = get('/commits/' + head + '/check-runs?filter=all&per_page=100&page=1')
            runs = row['check_runs']
            if type(row['total_count']) is not int or row['total_count'] != len(runs) or len(runs) >= 100:
                raise StateInvalid('INCOMPLETE_CHECK_INVENTORY')
            matches = [x for x in runs if x.get('name') == required_context]
            if (len(matches) != 1 or matches[0].get('head_sha') != head
                    or matches[0].get('app', {}).get('id') != APP_ID
                    or matches[0].get('status') != 'completed'
                    or matches[0].get('conclusion') != 'success'
                    or type(matches[0].get('id')) is not int):
                blockers.add('EXACT_REQUIRED_CHECK_NOT_VERIFIED')
            return matches
        c1 = check_snapshot()
        c2 = check_snapshot()
        if c1 != c2 or stable(first) != stable(snapshot()):
            blockers.add('READBACK_CHANGED')
        evidence.update(base_sha=base, head_sha=head, tree_sha=tree, branch=branch,
                        pr_number=inputs['pr_number'], required_context=required_context,
                        required_app_id=APP_ID, validation_sha256=digest(validation),
                        check_runs_sha256=digest(c1))
    except (GitHubError, JulesError, StateInvalid, OSError, ValueError, KeyError, TypeError, AttributeError):
        blockers.add('READBACK_INVALID_OR_UNAVAILABLE')
    receipt = dict(schema_version=1, status='HOLD', publication_authorized=False,
                   native_merge_authorized=False, blockers=sorted(blockers), evidence=evidence)
    return {**receipt, 'receipt_sha256': digest(receipt)}
