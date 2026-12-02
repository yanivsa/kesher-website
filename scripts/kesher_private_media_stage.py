#!/usr/bin/env python3
"""Owner-requested isolated PRIVATE preview preparation, never a release worker.

No production notebook/state, scheduler, upload, publish, adoption, or approval.
Persist intent BEFORE each non-idempotent provider call; never retry lost ACK.
Only exact eleven reviewed PR heads/bodies. New private notebook only.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

REPO = 'yanivsa/kesher-website'
BRIEFS = 'df28e088106537f2edd6add2079e6bfac3a6badb:research/media-recovery-review-20261130/nine-candidate-media-briefs.json'
TITLE = 'KESHER PRIVATE STAGING 20261201 — backlog previews only'
PRODUCTION = {'e101e7d7-5305-45b3-a611-21a5475ceb63', 'cb535ed5-e750-4a24-841d-4d225d1be9f3'}
PRS = {1474, 1501, 1503, 1506, 1509, 1515, 1518, 1524, 1532, 1537, 1545}
KINDS = {'overview': 'explainer', 'short': 'short'}
# Conservative local admission limit, not a claim about the provider's quota.
MAX_INFLIGHT = 10
ROOT = Path.home()/'.local/share/kesher-private-media-stage-20261201'


def require(ok, code):
    if not ok:
        raise RuntimeError(code)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def guid(value):
    require(isinstance(value, str) and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value), 'PRIVATE_PROVIDER_ID_INVALID')
    return value


def run(args, timeout=150):
    # Never echo CLI stdout/stderr or arguments on failures: auth can be sensitive.
    result = subprocess.run(['notebooklm', *args, '--json'], capture_output=True, text=True, timeout=timeout)
    require(result.returncode == 0, 'PRIVATE_PROVIDER_CALL_FAILED_OR_UNCERTAIN')
    return json.loads(result.stdout)


def rows(p, key):
    a = p.get(key) if isinstance(p, dict) else p
    require(isinstance(a, list) and all(isinstance(x, dict) for x in a), 'PRIVATE_INVENTORY_INVALID')
    ids = [guid(x.get('id')) for x in a]
    require(len(set(ids)) == len(ids), 'PRIVATE_INVENTORY_DUPLICATE_ID')
    return a


def save(root, state):
    fd, tmp = tempfile.mkstemp(prefix='.journal-', dir=root)
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(state, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, root/'journal.json')
        fd = os.open(root, os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def brief_set():
    value = json.loads(subprocess.check_output(['git','show',BRIEFS], text=True))
    a = value['candidates']
    require(len(a) == 11 and {x['pr'] for x in a} == PRS, 'PRIVATE_SCOPE_CHANGED')
    for c in a:
        require(sha(c['source_body'].encode()) == c['content_sha256'], 'PRIVATE_SOURCE_DIGEST_CHANGED')
        require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', c['slug']) is not None, 'PRIVATE_SLUG_INVALID')
    return {c['pr']:c for c in a}


def current_candidate(c):
    p = json.loads(subprocess.check_output(['gh','pr','view',str(c['pr']),'-R',REPO,'--json','headRefOid,state,baseRefName'], text=True))
    require(p == {'headRefOid':c['head'],'state':'OPEN','baseRefName':'main'}, 'PRIVATE_PR_HEAD_CHANGED')


def once(root, state, key, request, call, parse):
    ops = state['operations']
    old = ops.get(key)
    if old is not None:
        require(old['request'] == request, 'PRIVATE_INTENT_CHANGED')
        require(old['status'] == 'acknowledged', 'PRIVATE_UNCERTAIN_NO_RETRY')
        return guid(old['id'])
    ops[key] = {'status':'intent','request':request}
    save(root, state)
    # Any error/crash leaves durable intent. No second POST, no automatic adoption.
    result = guid(parse(call()))
    ops[key].update(status='acknowledged',id=result)
    save(root,state)
    return result


def notebook(root,state,*,allow_create=False):
    require(allow_create or 'notebook' in state['operations'], 'PRIVATE_RECOVERY_NO_NOTEBOOK')
    books=rows(run(['list']), 'notebooks')
    matches=[x for x in books if x.get('title')==TITLE]
    if 'notebook' not in state['operations']:
        require(not matches, 'PRIVATE_NOTEBOOK_ALREADY_EXISTS_NO_ADOPTION')
    n = once(root,state,'notebook',{'title':TITLE},lambda:run(['create',TITLE]),lambda p:p['notebook']['id'])
    require(n not in PRODUCTION, 'PRIVATE_PRODUCTION_RESOURCE_FORBIDDEN')
    books=rows(run(['list']),'notebooks')
    matches=[x for x in books if x.get('title')==TITLE]
    require(len(matches)==1 and matches[0]['id']==n and matches[0].get('is_owner') is True,'PRIVATE_NOTEBOOK_OWNERSHIP_UNVERIFIED')
    return n


def source_title(c):
    return f"private:{c['slug']}:{c['content_sha256']}"


def inventory(state,n):
    ops=state['operations']
    sources=rows(run(['source','list','--notebook',n]),'sources')
    videos=rows(run(['artifact','list','--type','video','--notebook',n]),'artifacts')
    expected_sources={v['id']:v['request']['title'] for k,v in ops.items() if k.startswith('source:') and v['status']=='acknowledged'}
    expected_videos={v['id'] for k,v in ops.items() if k.startswith('video:') and v['status']=='acknowledged'}
    require({x['id']:x.get('title') for x in sources}==expected_sources,'PRIVATE_SOURCE_INVENTORY_UNBOUND')
    require({x['id'] for x in videos}==expected_videos,'PRIVATE_VIDEO_INVENTORY_UNBOUND')
    return sources,videos


def prepare(root,state,c,n):
    current_candidate(c)
    require(n not in PRODUCTION,'PRIVATE_PRODUCTION_RESOURCE_FORBIDDEN')
    _, videos=inventory(state,n)
    h=c['content_sha256']; title=source_title(c); body=c['source_body']
    if state['operations'].get('source:'+h,{}).get('status')=='intent':
        print('PRIVATE_SOURCE_UNCERTAIN_NO_RETRY',c['pr'],flush=True);return
    if sum(v.get('status') not in ('completed','failed','cancelled','rejected') for v in videos)>=MAX_INFLIGHT:
        print('PRIVATE_CAPACITY_HOLD',c['pr'],flush=True);return
    s=once(root,state,'source:'+h,{'notebook':n,'title':title,'source_sha256':h,'pr':c['pr'],'head':c['head']},lambda:run(['source','add',body,'--type','text','--title',title,'--notebook',n]),lambda p:p['source']['id'])
    sources,_=inventory(state,n)
    found=next(x for x in sources if x['id']==s)
    if found.get('status') not in ('ready','completed'):
        print('PRIVATE_SOURCE_PENDING',c['pr'],found.get('status'),flush=True);return
    indexed=run(['source','fulltext',s,'--notebook',n])
    require(isinstance(indexed.get('content'),str) and ' '.join(indexed['content'].split())==' '.join(body.split()),'PRIVATE_INDEXED_SOURCE_MISMATCH')
    for kind,fmt in KINDS.items():
        current_candidate(c)
        _,videos=inventory(state,n)
        key='video:'+h+':'+kind
        old=state['operations'].get(key)
        if old is not None:
            print('PRIVATE_EXISTING_INTENT_NO_REPEAT',c['pr'],kind,old['status'],flush=True);continue
        if sum(v.get('status') not in ('completed','failed','cancelled','rejected') for v in videos)>=MAX_INFLIGHT:
            print('PRIVATE_CAPACITY_HOLD',c['pr'],kind,flush=True);continue
        prompt=c[kind]['prompt']+' חובה: קריינות נשית ישראלית טבעית לאורך כל הסרטון, ללא קול גברי או מעבר בין קריינים. ללא טענות שאינן במקור. '
        prompt+=('וידאו עצמאי אופקי 16:9, 90–180 שניות, דוגמה ופעולה מעשית.' if kind=='overview' else 'שורט אנכי עצמאי 9:16, 45–60 שניות, כלי אחד מעשי. לא לגזור מהוידאו הארוך.')
        args=['generate','video',prompt,'--notebook',n,'--source',s,'--format',fmt,'--language','he','--no-wait','--retry','0']
        if kind=='overview': args+=['--style','auto']
        task=once(root,state,key,{'notebook':n,'source':s,'source_sha256':h,'kind':kind,'prompt_sha256':sha(prompt.encode()),'format':fmt},lambda:run(args),lambda p:p['task_id'])
        print('PRIVATE_GENERATION_ACKNOWLEDGED',c['pr'],kind,task,flush=True)


def recover(root,state,n,briefs):
    # Exact known task downloads remain independent of an unrelated uncertain POST.
    # A read-only download may not create/adopt an unknown artifact.
    require(n not in PRODUCTION,'PRIVATE_PRODUCTION_RESOURCE_FORBIDDEN')
    videos=rows(run(['artifact','list','--type','video','--notebook',n]),'artifacts')
    lookup={v['id']:v for v in videos}
    for c in briefs.values():
        for kind in KINDS:
            key='video:'+c['content_sha256']+':'+kind
            op=state['operations'].get(key)
            if not op or op['status']!='acknowledged': continue
            task=guid(op['id'])
            require(op['request']['notebook']==n and op['request']['source_sha256']==c['content_sha256'] and op['request']['kind']==kind,'PRIVATE_RECOVERY_IDENTITY_MISMATCH')
            if task not in lookup:
                print('PRIVATE_KNOWN_TASK_NOT_VISIBLE',c['pr'],kind,flush=True);continue
            status=lookup[task].get('status')
            if status!='completed':
                print('PRIVATE_PROVIDER_STATUS',c['pr'],kind,status,flush=True);continue
            path=root/(c['slug']+'--'+c['content_sha256']+'--'+kind+'.mp4')
            require(not path.is_symlink(),'PRIVATE_DOWNLOAD_PATH_UNSAFE')
            prior=op.get('download_sha256')
            if not path.exists():
                require(prior is None,'PRIVATE_ARCHIVED_MEDIA_MISSING')
                with tempfile.TemporaryDirectory(prefix='.download-',dir=root) as temp:
                    partial=Path(temp)/'video.mp4'
                    run(['download','video',str(partial),'--notebook',n,'--artifact',task,'--no-clobber'],timeout=180)
                    require(partial.is_file() and not partial.is_symlink() and partial.stat().st_size>1024,'PRIVATE_DOWNLOAD_MISSING')
                    # Commit bytes only after a complete download, never overwrite.
                    with partial.open('rb') as f: os.fsync(f.fileno())
                    os.link(partial,path)
            require(path.is_file() and not path.is_symlink(),'PRIVATE_DOWNLOAD_MISSING')
            digest=sha(path.read_bytes())
            require(prior is None or prior==digest,'PRIVATE_MEDIA_BYTES_CHANGED')
            probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],text=True))
            v=next(x for x in probe['streams'] if x['codec_type']=='video'); a=next(x for x in probe['streams'] if x['codec_type']=='audio')
            w,h=v['width'],v['height'];ratio=w/h
            duration=float(probe['format']['duration']); geometry=abs(ratio-(16/9 if kind=='overview' else 9/16))<0.04
            subprocess.run(['ffmpeg','-v','error','-i',str(path),'-f','null','-'],check=True,capture_output=True,timeout=180)
            op.update(download_sha256=digest,bytes=path.stat().st_size,width=w,height=h,duration=duration,technical_geometry_verified=geometry,quality='PENDING_ACTUAL_EDITORIAL_VOICE_VISUAL_RIGHTS_REVIEW',publication_authorized=False)
            save(root,state)
            print('PRIVATE_MEDIA_DOWNLOADED',c['pr'],kind,w,h,round(duration,2),digest,flush=True)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['prepare','recover']);ap.add_argument('--pr',type=int,nargs='+');args=ap.parse_args()
    os.umask(0o077);ROOT.mkdir(parents=True,exist_ok=True)
    require(ROOT.is_dir() and not ROOT.is_symlink() and ROOT.stat().st_uid==os.getuid() and ROOT.stat().st_mode&0o077==0,'PRIVATE_STATE_NOT_PROTECTED')
    with open(ROOT/'lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=ROOT/'journal.json';require(not path.is_symlink(),'PRIVATE_JOURNAL_UNSAFE')
        if path.exists(): state=json.loads(path.read_text())
        else:
            require(args.action=='prepare','PRIVATE_RECOVERY_NO_JOURNAL')
            state={'version':1,'scope':'private_review_only','publication_authorized':False,'operations':{}};save(ROOT,state)
        require(state['version']==1 and state['scope']=='private_review_only' and state['publication_authorized'] is False,'PRIVATE_STATE_INVALID')
        if args.action=='prepare':
            require(state['operations'].get('notebook',{}).get('status')!='intent','PRIVATE_NOTEBOOK_UNCERTAIN_NO_RETRY')
        briefs=brief_set()
        if args.action=='prepare':
            require(args.pr and set(args.pr)<=PRS,'PRIVATE_SCOPE_INVALID')
            for pr in args.pr: current_candidate(briefs[pr])
        auth=run(['auth','check','--test']);require(auth.get('status')=='ok' and auth.get('checks',{}).get('token_fetch') is True,'PRIVATE_AUTH_UNVERIFIED')
        n=notebook(ROOT,state,allow_create=args.action=='prepare')
        if args.action=='prepare':
            for pr in args.pr: prepare(ROOT,state,briefs[pr],n)
        recover(ROOT,state,n,briefs)


if __name__=='__main__':
    main()
