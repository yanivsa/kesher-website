#!/usr/bin/env python3
"""Offline, data-only rehearsal of article-first release. Never a release authority.

The existing one-source-per-day runtime is untouched. The proposed backlog
batch is keyed by immutable (date, slug, source digest), not date alone.
No provider credentials, production dispatch, merge, upload or approval API.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from scripts.kesher_runtime.identity import SourceIdentity, digest, require_sha
from scripts.kesher_article_contract import ARTICLE_PUBLICATION_PATHS, article_sha256
from scripts.kesher_daily_pipeline import source_metadata
from scripts.kesher_runtime.article_verification import validate_rendered_html

BASE = '79696ce0f4c4ec43c703ae2cdfc748536005697f'
BRIEFS = 'df28e088106537f2edd6add2079e6bfac3a6badb:research/media-recovery-review-20261130/nine-candidate-media-briefs.json'
SCOPE = {1474,1501,1503,1506,1509,1515,1518,1524,1532,1537,1545}
CATALOG = 'src/data/posts.json'


def require(ok, reason):
    if not ok: raise ValueError(reason)


def git(root, *args):
    return subprocess.check_output(['git','-C',str(root),*args],timeout=45)


def load_json(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'DUPLICATE_JSON_KEY')
            result[key]=value
        return result
    def reject(value): raise ValueError('NONFINITE_JSON')
    def finite(value):
        number=float(value)
        require(math.isfinite(number),'NONFINITE_JSON')
        return number
    return json.loads(raw,object_pairs_hook=unique,parse_constant=reject,parse_float=finite)


def validate_scope(briefs):
    require(len(briefs)==11 and {b['pr'] for b in briefs}==SCOPE,'SCOPE_CHANGED')
    identities=[]
    for b in briefs:
        require_sha(b['head'],40)
        require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',b['slug']),'UNSAFE_SLUG')
        identity=SourceIdentity(b['slot'],b['slug'],b['content_sha256'])
        require(hashlib.sha256(b['source_body'].encode()).hexdigest()==identity.content_sha256,'SOURCE_BRIEF_CHANGED')
        identities.append(identity)
    require(len({i.slug for i in identities})==11 and len({i.key for i in identities})==11,'DUPLICATE_SOURCE')
    return identities


def trusted_data(root, head, path):
    require_sha(head,40)
    entry=git(root,'ls-tree',head,'--',path).decode().strip().split('\t')
    require(len(entry)==2 and entry[1]==path and entry[0].split()[:2]==['100644','blob'],'NONREGULAR_CANDIDATE_FILE')
    return git(root,'show',head+':'+path)


def plan(root, briefs, base_posts, existing_ids):
    identities=validate_scope(briefs)
    images=set(); hashes=set(); output=[]; additions=[]
    for b,i in zip(briefs,identities):
        require(i.slug not in existing_ids,'SOURCE_ALREADY_IN_CATALOG')
        posts=load_json(trusted_data(root,b['head'],CATALOG))
        match=[p for p in posts if p.get('id')==i.slug]
        require(len(match)==1,'CANDIDATE_ID_AMBIGUOUS')
        post=match[0]; source=source_metadata(post)
        require(source['date']==i.slot and source['slug']==i.slug and source['content_sha256']==i.content_sha256,'CANDIDATE_SOURCE_CHANGED')
        require(not any(post.get(k) for k in ('video','youtubeVideoId','youtubeShortId','shortYoutubeId')),'CANDIDATE_MEDIA_PRESENT')
        hero=post.get('image','')
        require(re.fullmatch(r'/images/generated/blog/[a-zA-Z0-9_.-]+',hero) and '..' not in hero,'UNSAFE_HERO')
        hero_path='public'+hero
        require(hero_path not in images,'DUPLICATE_HERO_PATH')
        require(not git(root,'ls-tree',BASE,'--',hero_path),'EXISTING_HERO_OVERWRITE')
        content=trusted_data(root,b['head'],hero_path); image_sha=hashlib.sha256(content).hexdigest()
        require(image_sha not in hashes,'DUPLICATE_HERO_BYTES')
        images.add(hero_path);hashes.add(image_sha)
        additions.append((post,hero_path,content))
        output.append({'pr':b['pr'],'head_sha':b['head'],'identity':i.to_dict(),'post_sha256':digest(post),'canonical_url':source['canonical_url'],'hero_path':hero_path,'hero_sha256':image_sha,'image_provider':post.get('imageProvider'),'quality_status':'REVIEW_REQUIRED','media_required_for_article_preview':False})
    return base_posts+[a[0] for a in additions],additions,output


def stage(root, manifest):
    require(git(root,'rev-parse','HEAD').decode().strip()==BASE,'TRUSTED_BASE_CHANGED')
    require(not git(root,'status','--porcelain','--untracked-files=all'),'SANDBOX_NOT_CLEAN')
    require(not manifest.exists(),'SANDBOX_MANIFEST_EXISTS')
    require(manifest.resolve().is_relative_to(root.resolve()) is False,'MANIFEST_MUST_BE_OUTSIDE_CHECKOUT')
    briefs=load_json(git(root,'show',BRIEFS))['candidates']
    base=load_json((root/CATALOG).read_bytes())
    current=load_json(subprocess.check_output(['node','-e','process.stdout.write(JSON.stringify(require("./scripts/load-posts.cjs").loadPosts()))'],cwd=root,timeout=45))
    posts,adds,records=plan(root,briefs,base,{p['id'] for p in current})
    for _,path,blob in adds:
        target=root/path
        require(not target.exists() and not target.is_symlink() and target.parent.resolve().is_relative_to(root.resolve()),'HERO_DESTINATION_UNSAFE')
    for _,path,blob in adds:
        target=root/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(blob)
    (root/CATALOG).write_text(json.dumps(posts,ensure_ascii=False,indent=2)+'\n')
    report={'schema':'article-only-sandbox-v1','base_sha':BASE,'publication_authorized':False,'contract_complete':False,'provider_mutations':False,'articles':records,'prior_catalog_sha256':digest(base),'staged_catalog_sha256':digest(posts)}
    manifest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('SANDBOX_STAGED',len(records))


def verify(root,manifest):
    report=load_json(manifest.read_bytes()); require(report['schema']=='article-only-sandbox-v1' and report['publication_authorized'] is False and report['base_sha']==BASE,'MANIFEST_INVALID')
    posts=load_json((root/CATALOG).read_bytes());require(digest(posts)==report['staged_catalog_sha256'],'STAGED_CATALOG_CHANGED')
    by_id={p['id']:p for p in posts}
    require(len(by_id)==len(posts),'DUPLICATE_POST_ID')
    ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'}
    sitemap=ET.parse(root/'dist/sitemap.xml').getroot()
    locs={}
    for row in sitemap.findall('s:url',ns):
        loc=row.findtext('s:loc',namespaces=ns);require(loc not in locs,'DUPLICATE_SITEMAP_URL');locs[loc]=row.findtext('s:lastmod',namespaces=ns)
    results=[]
    for record in report['articles']:
        i=SourceIdentity(**{k:v for k,v in record['identity'].items() if k!='type'});post=by_id[i.slug]
        require(digest(post)==record['post_sha256'],'STAGED_POST_CHANGED')
        html=(root/'dist/blog'/f'{i.slug}.html').read_bytes()
        validate_rendered_html(html,post)
        require(locs.get(record['canonical_url'])==(post.get('updatedAt') or post['date']),'SITEMAP_DATE_MISMATCH')
        require(hashlib.sha256((root/'dist'/record['hero_path'].removeprefix('public/')).read_bytes()).hexdigest()==record['hero_sha256'],'BUILD_HERO_CHANGED')
        results.append({'identity':i.to_dict(),'html_sha256':hashlib.sha256(html).hexdigest(),'canonical_url':record['canonical_url'],'lastmod':locs[record['canonical_url']],'render_verified':True})
    report['sandbox_render_results']=results;manifest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print('SANDBOX_RENDER_VERIFIED',len(results))


# Immutable review inputs from the integrated candidate/image review. Neither
# these files nor the following sandbox commits are production approvals.
PREPARED_REVISION = '5938195ada6e0e89af93596f8c2dbf975a434b14'
PREPARED_FOLDER = 'research/media-recovery-review-20261201/'


def append_reviewed_post(base_posts, post, existing_ids):
    """Same-date sources are legal only in this fixed backlog rehearsal."""
    identity = post.get('id')
    require(isinstance(identity, str) and identity not in existing_ids, 'SOURCE_ALREADY_IN_CATALOG')
    require(len({p['id'] for p in base_posts}) == len(base_posts), 'DUPLICATE_POST_ID')
    require(all(p['id'] != identity for p in base_posts), 'SOURCE_ALREADY_IN_CATALOG')
    index = next((i for i,p in enumerate(base_posts) if p['date'] < post['date']),len(base_posts))
    return base_posts[:index]+[post]+base_posts[index:]


def reviewed_candidate(root, row, evidence):
    require(row['pr'] in SCOPE and row['review_only'] is True and row['publication_authorized'] is False, 'SCOPE_CHANGED')
    identity=SourceIdentity(row['slot'],row['slug'],row['source_sha256'])
    head=row['prepared_head'];require_sha(head,40)
    require(evidence['pr']==row['pr'] and evidence['head_sha']==head and evidence['slug']==identity.slug and evidence['source_sha256']==identity.content_sha256 and evidence['publication_authorized'] is False and evidence['production_image_receipt'] is False and evidence['screening']['eligible_for_independent_review'] is True,'REVIEW_EVIDENCE_CHANGED')
    posts=load_json(trusted_data(root,head,CATALOG));matches=[p for p in posts if p.get('id')==identity.slug];require(len(matches)==1,'CANDIDATE_ID_AMBIGUOUS');post=matches[0]
    source=source_metadata(post);require(source['slug']==identity.slug and source['date']==identity.slot and source['content_sha256']==identity.content_sha256 and source['canonical_url']==row['canonical_url'],'CANDIDATE_SOURCE_CHANGED')
    require(not any(post.get(k) for k in ('video','youtubeVideoId','youtubeShortId','shortYoutubeId')),'CANDIDATE_MEDIA_PRESENT')
    require(article_sha256(post)==row['article_record_sha256']==evidence['article_record_sha256'],'REVIEW_ARTICLE_RECORD_CHANGED')
    hero='public'+post['image'];require(hero==row['hero_path']==evidence['hero_path'] and re.fullmatch(r'public/images/generated/blog/[A-Za-z0-9_.-]+',hero) and '..' not in hero,'UNSAFE_HERO')
    raw=trusted_data(root,head,hero);require(hashlib.sha256(raw).hexdigest()==row['hero_sha256']==evidence['proposed_hero_sha256']==evidence['current_pr_hero_sha256'],'REVIEW_HERO_CHANGED')
    return post,hero,raw


def sequential_rehearsal(root, manifest):
    """Generate 11 successive data-only local trees; never move a remote ref.

    The previous approved candidate is a parent of each prepared local commit,
    so eventual reviewed normalization can be fast-forward, not force-push.
    The current base and trusted generators come from the review integration.
    Generated artifacts are rebuilt against the accumulated exact catalog.
    """
    require(git(root,'rev-parse','HEAD').decode().strip()==PREPARED_REVISION,'TRUSTED_BASE_CHANGED')
    require(subprocess.run(['git','-C',str(root),'symbolic-ref','-q','HEAD'],capture_output=True,timeout=15).returncode==1,'DETACHED_SANDBOX_REQUIRED')
    require(not git(root,'status','--porcelain','--untracked-files=all'),'SANDBOX_NOT_CLEAN')
    require(not manifest.exists() and not manifest.resolve().is_relative_to(root.resolve()),'SANDBOX_MANIFEST_INVALID')
    prepared=load_json(trusted_data(root,PREPARED_REVISION,PREPARED_FOLDER+'prepared-backlog-candidates.json'))
    evidence=load_json(trusted_data(root,PREPARED_REVISION,PREPARED_FOLDER+'prepared-backlog-hero-review.json'))
    rows=prepared['rows'];proofs=evidence['rows'];require(len(rows)==len(proofs)==11 and {r['pr'] for r in rows}=={r['pr'] for r in proofs}==SCOPE,'SCOPE_CHANGED')
    require(len({r['slug'] for r in rows})==11 and len({r['hero_sha256'] for r in rows})==11,'DUPLICATE_SOURCE')
    by_pr={r['pr']:r for r in proofs};base=PREPARED_REVISION;results=[]
    # This is a disposable detached worktree, never the operator checkout.
    for row in rows:
        post,hero,raw=reviewed_candidate(root,row,by_pr[row['pr']]);old=row['prepared_head']
        existing=load_json(subprocess.check_output(['node','-e','process.stdout.write(JSON.stringify(require("./scripts/load-posts.cjs").loadPosts()))'],cwd=root,timeout=45))
        original=load_json(trusted_data(root,base,CATALOG));out=append_reviewed_post(original,post,{p['id'] for p in existing})
        path=root/hero;require(not git(root,'ls-tree',base,'--',hero) and not path.exists() and not path.is_symlink() and path.parent.resolve().is_relative_to(root.resolve()),'EXISTING_HERO_OVERWRITE')
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);(root/CATALOG).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
        subprocess.run(['npm','run','generate'],cwd=root,timeout=180,check=True,stdout=subprocess.DEVNULL)
        allowed=ARTICLE_PUBLICATION_PATHS|{hero};actual=set(git(root,'diff','--name-only',base).decode().splitlines())|set(git(root,'ls-files','--others','--exclude-standard').decode().splitlines())
        require({CATALOG,hero}<=actual<=allowed,'SEQUENTIAL_UNEXPECTED_PATH')
        require(load_json((root/CATALOG).read_bytes())==out and path.read_bytes()==raw,'SEQUENTIAL_SOURCE_CHANGED')
        with tempfile.TemporaryDirectory(prefix='kesher-sequential-index-') as d:
            env=dict(os.environ,GIT_INDEX_FILE=str(Path(d)/'index'),GIT_AUTHOR_NAME='Kesher Review Fixture',GIT_AUTHOR_EMAIL='review@invalid',GIT_COMMITTER_NAME='Kesher Review Fixture',GIT_COMMITTER_EMAIL='review@invalid',GIT_AUTHOR_DATE='2026-12-01T00:00:00Z',GIT_COMMITTER_DATE='2026-12-01T00:00:00Z')
            def g(*a):return subprocess.check_output(['git','-C',str(root),*a],env=env,timeout=60).decode().strip()
            g('read-tree',base);g('add','-f','--',*sorted(actual));tree=g('write-tree');candidate=g('commit-tree',tree,'-p',base,'-p',old,'-m',f'LOCAL REVIEW ONLY #{row["pr"]}')
        require(git(root,'rev-list','--parents','-n','1',candidate).decode().split()==[candidate,base,old],'SEQUENTIAL_PARENT_MISMATCH')
        require(set(git(root,'diff','--name-only',base,candidate).decode().splitlines())==actual,'SEQUENTIAL_UNEXPECTED_PATH')
        require(load_json(trusted_data(root,candidate,CATALOG))==out and trusted_data(root,candidate,hero)==raw,'SEQUENTIAL_SOURCE_CHANGED')
        sm=ET.parse(root/'public/sitemap.xml').getroot();ns={'s':'http://www.sitemaps.org/schemas/sitemap/0.9'};locs=[(x.findtext('s:loc',namespaces=ns),x.findtext('s:lastmod',namespaces=ns)) for x in sm.findall('s:url',ns)]
        require(locs.count((row['canonical_url'],post.get('updatedAt') or post['date']))==1,'SITEMAP_DATE_MISMATCH')
        results.append({'pr':row['pr'],'base_sha':base,'previous_candidate_sha':old,'local_candidate_sha':candidate,'tree_sha':tree,'source_sha256':row['source_sha256'],'article_record_sha256':row['article_record_sha256'],'hero_sha256':row['hero_sha256'],'catalog_size':len(out),'source_evidence_rebind_required':True,'publication_authorized':False})
        # Adopt only into the disposable checkout, not a branch or remote.
        require(subprocess.run(['git','-C',str(root),'symbolic-ref','-q','HEAD'],capture_output=True,timeout=15).returncode==1,'DETACHED_SANDBOX_REQUIRED')
        git(root,'reset','--hard',candidate);require(not git(root,'status','--porcelain','--untracked-files=all'),'SANDBOX_NOT_CLEAN');base=candidate
        print('SEQUENTIAL_REVIEW',row['pr'],tree,len(out),flush=True)
    manifest.write_text(json.dumps({'schema':'kesher-sequential-review-v1','base_sha':PREPARED_REVISION,'review_only':True,'publication_authorized':False,'contract_complete':False,'rows':results},indent=2)+'\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['stage','verify','sequential-review']);p.add_argument('--checkout',required=True,type=Path);p.add_argument('--manifest',required=True,type=Path);a=p.parse_args()
    {'stage':stage,'verify':verify,'sequential-review':sequential_rehearsal}[a.action](a.checkout.resolve(),a.manifest.resolve())

if __name__=='__main__': main()
