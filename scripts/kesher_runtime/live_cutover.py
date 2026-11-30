"""Compose the real service runner without substituting provider attestations.

The independent service administrator installs native resource observers and
their isolation/revocation boundary. Unsupported providers use PrerequisitePort;
they cannot be bypassed using a receipt file. All Git/Actions mutation credentials
stay in GuardedGitHub. The client cannot select ports or migration evidence.
"""
import base64
import copy
import hashlib
import json

from .authority_topology import GitHubAuthorityObserver, executable_digest, inventory, policy
from .cutover_gateway import GuardedGitHub
from .exclusion import ExclusionFence, REQUIRED_RESOURCES
from .git_exclusion import GitHubResourceExclusion
from .github import _unique_object
from .handover_github import GitHubHandover
from .identity import digest, require_sha
from .production_cutover import CutoverRuntime, reconcile_registrations
from .state import StateInvalid


def verify_historical_sources(github, repo, main_sha, records):
    """Bind every retained source to its exact ancestor commit and catalog blob.

    Material review authenticates the supplied manifest, not its Git origin.
    Fetch the immutable service data before importing it; never infer historical
    ownership from a slug/date or allow an arbitrary path to become source evidence.
    """
    from scripts.kesher_daily_pipeline import PipelineError, combine_post_catalogs, source_metadata
    from .identity import SourceIdentity

    require_sha(main_sha, 40)
    if not isinstance(records, list):
        raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_MATERIAL_INVALID')
    api = '/repos/' + repo
    seen, ancestors, catalogs = set(), set(), {}
    for record in records:
        try:
            commit, blob, source = record['commit_sha'], record['blob_sha'], record['source']
            path = record.get('path', 'src/data/posts.json')
            require_sha(commit, 40); require_sha(blob, 40)
            if path not in {'src/data/posts.json', 'src/data/postsRecent.json'}:
                raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_PATH_INVALID')
            identity = SourceIdentity(source['date'], source['slug'], source['content_sha256'])
            if identity.key in seen:
                raise StateInvalid('CUTOVER_DUPLICATE_HISTORICAL_SOURCE')
            seen.add(identity.key)
            if commit not in ancestors:
                comparison = github.request('GET', api + '/compare/' + commit + '...' + main_sha + '?per_page=1&page=1')
                if (comparison.get('base_commit', {}).get('sha') != commit
                        or comparison.get('merge_base_commit', {}).get('sha') != commit
                        or type(comparison.get('behind_by')) is not int or comparison['behind_by'] != 0
                        or type(comparison.get('ahead_by')) is not int
                        or (commit == main_sha and (comparison.get('status') != 'identical' or comparison['ahead_by'] != 0))
                        or (commit != main_sha and (comparison.get('status') != 'ahead' or comparison['ahead_by'] < 1))):
                    raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_NOT_MAIN_ANCESTOR')
                ancestors.add(commit)
            if commit not in catalogs:
                # Contents may dereference a symlink. Bind each exact path to a
                # regular Git tree blob at the immutable ancestor, before
                # accepting any Contents response.
                committed = github.request('GET', api + '/git/commits/' + commit)
                tree_sha = committed['tree']['sha']
                require_sha(tree_sha, 40)
                if committed.get('sha') != commit:
                    raise StateInvalid('CUTOVER_HISTORICAL_TREE_MISMATCH')
                tree = github.request('GET', api + '/git/trees/' + tree_sha + '?recursive=1')
                if (tree.get('sha') != tree_sha or tree.get('truncated') is not False
                        or not isinstance(tree.get('tree'), list)):
                    raise StateInvalid('CUTOVER_HISTORICAL_TREE_MISMATCH')
                observed = {}
                for catalog_path in ('src/data/posts.json', 'src/data/postsRecent.json'):
                    entries = [entry for entry in tree['tree'] if entry.get('path') == catalog_path]
                    if (len(entries) != 1 or entries[0].get('type') != 'blob'
                            or entries[0].get('mode') != '100644'):
                        raise StateInvalid('CUTOVER_HISTORICAL_TREE_PATH_INVALID')
                    tree_blob = entries[0].get('sha')
                    require_sha(tree_blob, 40)
                    row = github.request('GET', api + '/contents/' + catalog_path + '?ref=' + commit)
                    actual_blob = row.get('sha')
                    require_sha(actual_blob, 40)
                    if (row.get('type') != 'file' or actual_blob != tree_blob
                            or (catalog_path == path and actual_blob != blob)):
                        raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_BLOB_MISMATCH')
                    if row.get('encoding') == 'none':
                        row = github.request('GET', api + '/git/blobs/' + actual_blob)
                    if row.get('sha') != actual_blob or row.get('encoding') != 'base64':
                        raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_BLOB_MISMATCH')
                    raw = base64.b64decode(''.join(row['content'].split()), validate=True)
                    if hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() != actual_blob:
                        raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_BLOB_MISMATCH')
                    posts = json.loads(raw, object_pairs_hook=_unique_object)
                    if not isinstance(posts, list) or any(not isinstance(post, dict) for post in posts):
                        raise StateInvalid('CUTOVER_HISTORICAL_CATALOG_INVALID')
                    observed[catalog_path] = (actual_blob, posts)
                try:
                    combine_post_catalogs(observed['src/data/posts.json'][1],
                                          observed['src/data/postsRecent.json'][1])
                except PipelineError as exc:
                    raise StateInvalid('CUTOVER_HISTORICAL_CATALOG_AMBIGUOUS') from exc
                catalogs[commit] = observed
            actual_blob, posts = catalogs[commit][path]
            matches = [post for post in posts if (post.get('slug') or post.get('id')) == identity.slug]
            if actual_blob != blob:
                raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_BLOB_MISMATCH')
            if len(matches) != 1 or source_metadata(matches[0]) != source:
                raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_MISMATCH')
        except StateInvalid:
            raise
        except (KeyError, TypeError, ValueError, AttributeError, PipelineError) as exc:
            raise StateInvalid('CUTOVER_HISTORICAL_SOURCE_MATERIAL_INVALID') from exc


class OriginalMigrationInputs:
    """Reconstruct frozen inputs from the journal's exact ORIGINAL Git blob.

    Sources/archives/retained floor are independently approved private custody
    material. They never come from HTTP clients. After STATE_IMPORTED, the
    current Schema-6 document is never treated as legacy migration input.
    """
    def __init__(self, github, repo, *, main_sha, material, approved_digest):
        require_sha(main_sha,40); require_sha(approved_digest)
        if (set(material)&{'controller','controller_sha','main_sha'} or digest(material)!=approved_digest):
            raise StateInvalid('CUTOVER_REVIEWED_MIGRATION_MATERIAL_REQUIRED')
        self.github,self.repo,self.main_sha=github,repo,main_sha
        self.material=copy.deepcopy(material)
        self.approved_digest=approved_digest

    def verify_historical(self):
        if digest(self.material) != self.approved_digest:
            raise StateInvalid('CUTOVER_REVIEWED_MIGRATION_MATERIAL_REQUIRED')
        verify_historical_sources(self.github, self.repo, self.main_sha,
                                  self.material.get('historical_sources', []))

    def __call__(self, loaded):
        h=loaded.state.get('handover')
        if h:
            sha=h['basis']['legacy_blob_sha']; require_sha(sha,40)
            blob=self.github.request('GET','/repos/'+self.repo+'/git/blobs/'+sha)
            if blob.get('sha') != sha or blob.get('encoding') != 'base64':
                raise StateInvalid('CUTOVER_ORIGINAL_BLOB_REQUIRED')
            raw=base64.b64decode(''.join(blob['content'].split()),validate=True)
            if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=sha:
                raise StateInvalid('CUTOVER_ORIGINAL_BLOB_BYTES_CHANGED')
            controller=json.loads(raw,object_pairs_hook=_unique_object)
        else: controller,sha=loaded.state,loaded.blob_sha
        if controller.get('schema_version') != 5 or 'handover' in controller:
            raise StateInvalid('CUTOVER_ORIGINAL_LEGACY_INPUT_REQUIRED')
        self.verify_historical()
        return dict(copy.deepcopy(self.material),controller=controller,controller_sha=sha,main_sha=self.main_sha)


def build_runtime(*, github, repo, root, epoch, owner, bindings, boundary,
                  external_ports, review, key_binding, registered_bindings,
                  separation_observer, material, closure, key):
    """Independent gateway bootstrap; no live effects during construction.

    review is administrator-approved code/evidence metadata, NOT a resource
    attestation. Native boundary/port observers must independently establish the
    actual service protections on each call. Neither approval metadata nor an
    authenticated caller substitutes for their proofs.
    """
    if set(external_ports)!=set(REQUIRED_RESOURCES)-{'github'} or not callable(separation_observer):
        raise StateInvalid('CUTOVER_COMPLETE_NATIVE_PORTS_REQUIRED')
    rules=policy(root); definitions=inventory(root,rules)
    if (review.get('repo')!=repo or review['policy_sha256']!=digest({'policy':rules,'definitions':definitions})
            or review['code_sha256']!=executable_digest(root)
            or review['closed_evidence_sha256']!=closure['retained_evidence']
            or review['registrations_sha256']!=digest(registered_bindings)):
        raise StateInvalid('CUTOVER_INDEPENDENT_INSTALLED_REVIEW_REQUIRED')
    pinned=copy.deepcopy(rules)
    if set(registered_bindings)!=set(rules['workflows'])|set(rules.get('registrations',{})):
        raise StateInvalid('CUTOVER_COMPLETE_REGISTRATION_BINDINGS_REQUIRED')
    for path,identity in registered_bindings.items():
        if path in rules['workflows']:
            original=rules['workflows'][path].get('registration_id')
            if original is not None and original!=identity:raise StateInvalid('CUTOVER_REGISTRATION_REBOUND')
            pinned['workflows'][path]['registration_id']=identity
        elif rules['registrations'][path]['id']!=identity:raise StateInvalid('CUTOVER_REGISTRATION_REBOUND')
    temporary=ExclusionFence(repo,epoch,owner,dict.fromkeys(bindings),bindings)
    targets={identity:path for path,identity in registered_bindings.items()
             if path in pinned.get('registrations',{}) or
             pinned['workflows'][path]['role'] in {'retired','emergency_bridge','retiring_dispatcher'}}
    guarded=GuardedGitHub(github,repo=repo,policy=temporary._policy('github'),approval=review,boundary=boundary,
                         retirement_targets=targets)
    reader=GitHubAuthorityObserver(guarded,repo,root,fence=None)
    def registered():return reconcile_registrations(reader.pages('actions/workflows','workflows'),pinned)
    git_port=GitHubResourceExclusion(guarded,repo,main_sha=review['main_sha'],policy=temporary._policy('github'),
        rules=pinned,registered=registered,guard=boundary,separation=separation_observer,
        separation_binding={k:review[k] for k in ('repo','policy_sha256','code_sha256')} |
                           {'resource_bindings_sha256':digest(bindings)},protected_resources=bindings)
    class LiveFence(ExclusionFence):
        def observe(self, observed_repo):
            # Fresh actual service separation readback before each observation.
            context=separation_observer()
            self.resource_separation=copy.deepcopy(context.get('proofs'))
            git_port.targets()
            return super().observe(observed_repo)
    fence=LiveFence(repo,epoch,owner,dict(external_ports,github=git_port),bindings,review=review,key_binding=key_binding)
    observer=GitHubAuthorityObserver(guarded,repo,root,fence=fence)
    backend=GitHubHandover(guarded,repo,observer=observer,fence=fence)
    supplier=OriginalMigrationInputs(guarded,repo,main_sha=review['main_sha'],material=material,
                                   approved_digest=review['migration_material_sha256'])
    def check_infrastructure():
        # Validate historical material before any native exclusion or drain write.
        supplier.verify_historical()
        return git_port.targets()
    return CutoverRuntime(fence=fence,backend=backend,inputs=supplier,closure=closure,key=key,
                          infrastructure_check=check_infrastructure)
