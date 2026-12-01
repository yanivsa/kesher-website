"""Exact backlog image evidence, review only. No authority, receipt or provider write.

Re-run the pinned verifier on the exact retained bytes under the explicitly
unapproved interim trust list. Existing article/image admission stays unchanged.
A crop inherits only a reproducible pixel relation, not the original signature.
"""
from __future__ import annotations
import hashlib
import io
import json
import re
import platform
from pathlib import Path
import subprocess
import tempfile
from PIL import Image, __version__ as pillow_version
from scripts.kesher_article_contract import ARTICLE_PUBLICATION_PATHS, article_sha256
from scripts.kesher_article_only_sandbox import (BASE, BRIEFS, CATALOG, PREPARED_REVISION, PREPARED_FOLDER,
    append_reviewed_post, git, load_json, reviewed_candidate, trusted_data, validate_scope)
from scripts.kesher_runtime.identity import digest, require_sha
from scripts.kesher_daily_pipeline import source_metadata
from scripts.kesher_firefly_provenance_review import screen

VERIFIER_SHA='d6979d6035d8e2ae76e70da5447cd744a6e5949e2e1a6df9e5c616071c3eec81'
LINUX_VERIFIER_SHA='bb51c17777d8a4c4ea458f65016e239da906ae8d28a7331a8c53b2dc2e01c62d'
LINUX_ARCHIVE_SHA='af5494722fc8c3f239980f36ceb3acf496d1481850d356a4bb34777b33b08043'
ANCHORS_SHA='db57e50b9bd4e4c786cbb91f38fd85e2af6a9d5412438a8cddcc42688df07ae5'
# Fixed, review-only candidate revisions. No data from a candidate may change
# the reviewed scope, original image hash or source revision.
REVISIONS={
    1518:('df23954502aa8f311a9a745ca9b7740982a78f95','b3ace818c70baf041f6416ada949b8eb429cda0fdb6178c1446d1158b1f06577'),
    1515:('72539bc48266a2e1bb461f28a4df889425a48b09','b752ef07a547d805a2d56ffee772e54f17eaaf74b396563de4ad1b96ea161472'),
    1474:('f66eec7c82df2ddae7bb430502d379cdbd512f9a','e2319dabc2c2616b5febecf0143525afc9372dce31381dc1038f301d6e84c792'),
    1545:('8d7e979581402230d64cb789d9295f2bea6bce1c','d32dc4ff9228c6ce1c9e3c8d1293bc6cb0778fb2011edc90c8b7cbb0507f5c56'),
}
ORIGINALS={
    1518:('ecf5c4539eed729466d56869ff3f9b57bfb83174','research/media-recovery-review-20261201/firefly-1518-preserved','0b90488c7721607b3cda90e824662076eb242b5c5681e16cf08bf6205234eb2e','fd93aeea7499bc04391ab5af5c81e6d5b7fe8c11c603e68d8a9099bd103e303e'),
    1515:('ecf5c4539eed729466d56869ff3f9b57bfb83174','research/media-recovery-review-20261201/firefly-1515-preserved','f2d4619130148986eb8d2146c23c40ee68bf770eef162c565acb63f0c747dbca','2b2907161755babfc2502fdee1dc41603f796f9cf6837ca655cd67984977e384'),
    1474:('f22984bb20bc572b3ee5c6b88c21718aaed498db','research/media-recovery-review-20261201/firefly-1474-preserved','21c31b07ccfe362d3e85d612760b0f1a38b1b9262839bd8b78638b9b6b7d19f9','1570da8de09d755e29b4900d2d981493999b5076aa3b8418b4e29bb82d0147e8'),
    1545:('df28e088106537f2edd6add2079e6bfac3a6badb','research/media-recovery-review-20261130/firefly-1545-preserved','87e3c55c80825890a2276b8803f20bf4575af9ab09ff5c35d474b7830d3ad0bf','37924756dc350bf18310775d8e2564a7aecf9b10a1d54b323245da49f72f1505'),
}

def sha(x): return hashlib.sha256(x).hexdigest()
def require(ok, code):
    if not ok: raise ValueError(code)

def exact_crop(original, derivative):
    require(pillow_version=='12.3.0','REVIEW_ENCODER_NOT_PINNED')
    with Image.open(io.BytesIO(original)) as im:
        w,h=im.size; require(w%16==0,'REVIEW_NONEXACT_CROP_WIDTH'); target_h=w*9//16
        require(h>=target_h and (h-target_h)%2==0,'REVIEW_NONEXACT_CROP_HEIGHT')
        top=(h-target_h)//2; box=(0,top,w,top+target_h)
        buffer=io.BytesIO(); im.convert('RGB').crop(box).save(buffer,format='JPEG',quality=95,subsampling=0,optimize=False,progressive=False)
    require(buffer.getvalue()==derivative,'REVIEW_DERIVATIVE_BYTES_MISMATCH')
    return list(box)

def verifier_pin():
    if platform.system() == "Darwin":
        return VERIFIER_SHA
    if platform.system() == "Linux" and platform.machine() == "x86_64":
        return LINUX_VERIFIER_SHA
    raise ValueError("REVIEW_VERIFIER_PLATFORM_UNSUPPORTED")

def verify_bytes(original, *, verifier, anchors):
    # Caller chooses reviewed local tool paths, not candidate-controlled code.
    executable=verifier.read_bytes(); require(sha(executable)==verifier_pin(),'REVIEW_VERIFIER_DIGEST_MISMATCH')
    anchor_bytes=anchors.read_bytes(); require(sha(anchor_bytes)==ANCHORS_SHA,'REVIEW_ANCHORS_DIGEST_MISMATCH')
    with tempfile.TemporaryDirectory(prefix='kesher-hero-review-') as d:
        root=Path(d); image=root/'image.jpg'; image.write_bytes(original)
        # Execute the exact bytes that were hashed, not a mutable source path.
        binary=root/'c2patool'; binary.write_bytes(executable); binary.chmod(0o500)
        settings=root/'settings.json'; settings.write_text(json.dumps({'trust':{'trust_anchors':anchor_bytes.decode()},'verify':{'verify_trust':True}}))
        proc=subprocess.run([str(binary),str(image),'--settings',str(settings)],capture_output=True,timeout=60)
        try: report=load_json(proc.stdout); result=screen(report)
        except (ValueError,TypeError,AttributeError,KeyError): return {'eligible_for_independent_review':False,'hold':'NO_VALID_C2PA_REPORT'},None
        if proc.returncode: return {'eligible_for_independent_review':False,'hold':'VERIFIER_NONZERO'},None
        return result,sha(proc.stdout)

def bind(brief,post,original,hero,*,result,report_sha,derivation):
    require(re.fullmatch(r'[0-9a-f]{40}',brief['head']) and post.get('id')==brief['slug'],'REVIEW_ARTICLE_IDENTITY_MISMATCH')
    source=source_metadata(post)
    require(source['slug']==brief['slug'] and source['date']==brief['slot'] and source['content_sha256']==brief['content_sha256'],'REVIEW_SOURCE_MISMATCH')
    with Image.open(io.BytesIO(hero)) as im: w,h=im.size; im.load()
    require(w*9==h*16 and w>=640,'REVIEW_HERO_GEOMETRY_INVALID')
    require((sha(original)==sha(hero) and derivation is None) or (derivation is not None and exact_crop(original,hero)==derivation),'REVIEW_LINEAGE_MISMATCH')
    return {'pr':brief['pr'],'head_sha':brief['head'],'source_sha256':brief['content_sha256'],'article_record_sha256':article_sha256(post),'slug':brief['slug'],'article_id':post['id'],'hero_path':'public'+post['image'],'original_sha256':sha(original),'proposed_hero_sha256':sha(hero),'dimensions':[w,h],'derivation_crop':derivation,'verifier_sha256':verifier_pin(),'trust_anchors_sha256':ANCHORS_SHA,'fresh_report_sha256':report_sha,'screening':result,'visual_approval':False,'production_image_receipt':False,'publication_authorized':False,'review_only':True}

def candidate_revision(root, brief):
    """Admit only an explicitly pinned one-parent review revision."""
    old=brief['head']; pr=brief['pr']
    if pr not in REVISIONS:
        return brief
    head,source_sha=REVISIONS[pr]
    require(git(root,'rev-parse',head+'^').decode().strip()==old,'REVIEW_CANDIDATE_PARENT_CHANGED')
    require(git(root,'rev-list','--parents','-n','1',head).decode().split()==[head,old],'REVIEW_CANDIDATE_PARENT_CHANGED')
    return {**brief,'head':head,'content_sha256':source_sha,'previous_head':old,'previous_source_sha256':brief['content_sha256']}


def run(root,verifier,anchors, *, prior_review=None):
    briefs=load_json(git(root,'show',BRIEFS))['candidates'];validate_scope(briefs); rows=[]
    # Reuse earlier cryptographic observations only for exactly unchanged
    # rows, and only in this non-authoritative review output. A live admission
    # must verify the original bytes again with its approved trust policy.
    earlier={}
    if prior_review is not None:
        require(prior_review.get('review_only') is True and prior_review.get('publication_authorized') is False and prior_review.get('base_sha')==BASE,'REVIEW_PREVIOUS_REPORT_INVALID')
        old_rows=prior_review.get('rows');require(isinstance(old_rows,list) and len(old_rows)==11,'REVIEW_PREVIOUS_REPORT_INVALID')
        earlier={x['pr']:x for x in old_rows};require(len(earlier)==11,'REVIEW_PREVIOUS_REPORT_INVALID')
    for original_brief in briefs:
        b=candidate_revision(root,original_brief)
        posts=load_json(trusted_data(root,b['head'],CATALOG));matches=[p for p in posts if p.get('id')==b['slug']];require(len(matches)==1,'REVIEW_ARTICLE_ID_AMBIGUOUS');post=matches[0]
        path=post.get('image','');require(re.fullmatch(r'/images/generated/blog/[a-zA-Z0-9_.-]+',path) and '..' not in path,'REVIEW_UNSAFE_HERO_PATH');candidate=trusted_data(root,b['head'],'public'+path);crop=None
        if b['pr'] in ORIGINALS:
            require(set(git(root,'diff','--name-only',original_brief['head'],b['head']).decode().splitlines())=={CATALOG,'public'+path},'REVIEW_CANDIDATE_SCOPE_CHANGED')
            ref,folder,expected_original,expected_hero=ORIGINALS[b['pr']];require(re.fullmatch(r'[0-9a-f]{40}',ref),'REVIEW_UNPINNED_ORIGINAL_REF')
            original=trusted_data(root,ref,folder+'/original.jpg');hero=trusted_data(root,ref,folder+'/review-16x9.jpg')
            require(sha(original)==expected_original and sha(hero)==expected_hero,'REVIEW_RETAINED_BYTES_CHANGED');crop=exact_crop(original,hero)
            require(candidate==hero,'REVIEW_CURRENT_CANDIDATE_HERO_MISMATCH')
        else: original=hero=candidate
        cached=earlier.get(b['pr']) if b['pr'] not in REVISIONS else None
        if cached is not None:
            require(cached.get('head_sha')==b['head'] and cached.get('source_sha256')==b['content_sha256'] and cached.get('article_record_sha256')==article_sha256(post) and cached.get('original_sha256')==sha(original) and cached.get('proposed_hero_sha256')==sha(hero) and cached.get('verifier_sha256')==verifier_pin() and cached.get('trust_anchors_sha256')==ANCHORS_SHA and cached.get('publication_authorized') is False and cached.get('production_image_receipt') is False,'REVIEW_CACHED_BINDING_CHANGED')
            result,report_sha=cached['screening'],cached['fresh_report_sha256'];method='reused_exact_prior_review'
        else:
            result,report_sha=verify_bytes(original,verifier=verifier,anchors=anchors);method='fresh_pinned_verifier'
        row=bind(b,post,original,hero,result=result,report_sha=report_sha,derivation=crop);row.update(current_pr_hero_sha256=sha(candidate),previous_head_sha=original_brief['head'],previous_source_sha256=original_brief['content_sha256'],verification_method=method);rows.append(row)
        print('HERO_REVIEW',b['pr'],result.get('eligible_for_independent_review'),method,flush=True)
    require(len({r['proposed_hero_sha256'] for r in rows})==11,'REVIEW_DUPLICATE_HERO')
    return {'review_only':True,'publication_authorized':False,'trust_policy':'CAI interim list; not production approved','base_sha':BASE,'rows':rows}

def verify_normalized_candidate(root, *, pr, base_sha, head_sha, verifier, anchors):
    """Rebind the immutable reviewed article and Firefly original to a fresh head.

    Read Git objects as data, not candidate code. This is an independent byte
    check, not a production receipt or permission to merge. The trusted build
    must separately regenerate and compare derived site files, and the native
    protection/approval gate must independently observe the same base and head.
    """
    require(type(pr) is int, 'REVIEW_SCOPE_INVALID')
    require_sha(base_sha,40); require_sha(head_sha,40)
    require(base_sha != head_sha,'REVIEW_NORMALIZED_HEAD_INVALID')
    prepared=load_json(trusted_data(root,PREPARED_REVISION,PREPARED_FOLDER+'prepared-backlog-candidates.json'))
    proof=load_json(trusted_data(root,PREPARED_REVISION,PREPARED_FOLDER+'prepared-backlog-hero-review.json'))
    rows=[r for r in prepared['rows'] if r['pr']==pr]; proofs=[r for r in proof['rows'] if r['pr']==pr]
    require(len(rows)==len(proofs)==1,'REVIEW_SCOPE_INVALID')
    row,evidence=rows[0],proofs[0]
    post,path,hero=reviewed_candidate(root,row,evidence)
    old_head=row['prepared_head']
    parents=git(root,'rev-list','--parents','-n','1',head_sha).decode().split()
    require(parents==[head_sha,base_sha,old_head],'REVIEW_NORMALIZED_PARENT_CHANGED')
    paths=set(git(root,'diff','--name-only','--no-renames','-z',base_sha,head_sha).decode().rstrip('\0').split('\0'))
    require({CATALOG,path}<=paths<=ARTICLE_PUBLICATION_PATHS|{path},'REVIEW_NORMALIZED_SCOPE_CHANGED')
    for changed in paths:
        trusted_data(root,head_sha,changed)  # rejects deletion/symlink/executable
    require(not git(root,'ls-tree',base_sha,'--',path),'REVIEW_EXISTING_HERO_OVERWRITE')
    base_posts=load_json(trusted_data(root,base_sha,CATALOG));new_posts=load_json(trusted_data(root,head_sha,CATALOG))
    expected=append_reviewed_post(base_posts,post,{p['id'] for p in base_posts})
    require(new_posts==expected,'REVIEW_NORMALIZED_CATALOG_CHANGED')
    require(trusted_data(root,head_sha,path)==hero,'REVIEW_NORMALIZED_HERO_CHANGED')
    crop=None
    if pr in ORIGINALS:
        ref,folder,expected_original,expected_hero=ORIGINALS[pr]
        original=trusted_data(root,ref,folder+'/original.jpg')
        require(sha(original)==expected_original and sha(hero)==expected_hero,'REVIEW_RETAINED_BYTES_CHANGED')
        crop=exact_crop(original,hero)
    else:
        original=hero
    require(sha(original)==row['original_sha256']==evidence['original_sha256'],'REVIEW_ORIGINAL_CHANGED')
    result,report_sha=verify_bytes(original,verifier=verifier,anchors=anchors)
    require(result.get('eligible_for_independent_review') is True,'REVIEW_SIGNATURE_NOT_VERIFIED')
    require_sha(report_sha)
    b={'pr':pr,'head':head_sha,'slug':row['slug'],'slot':row['slot'],'content_sha256':row['source_sha256']}
    bound=bind(b,post,original,hero,result=result,report_sha=report_sha,derivation=crop)
    tree=git(root,'rev-parse',head_sha+'^{tree}').decode().strip();require_sha(tree,40)
    bound.update(base_sha=base_sha,tree_sha=tree,previous_head_sha=old_head,
        previous_review_sha256=digest(evidence),normalized_post_sha256=digest(post),
        source={'type':'source','slot':row['slot'],'slug':row['slug'],'content_sha256':row['source_sha256']},
        derived_artifacts_revalidation_required=True,verification_method='fresh_normalized_head')
    return bound


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--verifier',type=Path,required=True);p.add_argument('--anchors',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--prior-review',type=Path);a=p.parse_args()
    require(not a.output.exists(),'REVIEW_OUTPUT_EXISTS')
    r=run(Path.cwd(),a.verifier,a.anchors,prior_review=load_json(a.prior_review.read_bytes()) if a.prior_review else None);a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
