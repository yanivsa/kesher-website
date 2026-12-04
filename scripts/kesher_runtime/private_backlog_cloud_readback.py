"""Read-only cloud recovery of Dec 1 private previews, never a release receipt.

Original exact source and prompt digests from immutable brief commit
df28e088106537f2edd6add2079e6bfac3a6badb. Generic prompts are shared across
articles: require matching singleton source ID AND original prompt.
Unknown, missing or ambiguous tasks remain held; no provider writes or local
journal needed. Do not log notebook/task IDs, prompts, body or signed URLs.
"""
import asyncio
import hashlib
import json
import os
import re
import math
import subprocess
import tempfile
from pathlib import Path

from .state import StateInvalid

REPO = "yanivsa/kesher-website"
TITLE = "KESHER PRIVATE STAGING 20261201 — backlog previews only"
PRODUCTION = {"e101e7d7-5305-45b3-a611-21a5475ceb63", "cb535ed5-e750-4a24-841d-4d225d1be9f3"}
TARGETS = [
    {
        "pr": 1532,
        "slug": "marital-satisfaction-choosing-your-partner",
        "slot": "2026-11-29",
        "sha": "20b362cc045b2908cc292251fbacb7f3f50d5734477eac1ca5e005465254f539",
        "normalized": "841b1cd6ffe8f327d35345cab299a6aba91eddcb901b9e2fbda30568d4bafe3b",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1524,
        "slug": "parenting-clothing-boundaries-by-age",
        "slot": "2026-11-29",
        "sha": "6b76ea995981a0f761952b8401a5a3b31f72b636e5bebb7e2cb0d0e9433ff98b",
        "normalized": "71efdca743fdaf0c5a71816f4ab82499768d71cbcc7ad163f8d15fa18a0ec671",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1518,
        "slug": "gta-6-parental-boundaries",
        "slot": "2026-11-28",
        "sha": "b3ace818c70baf041f6416ada949b8eb429cda0fdb6178c1446d1158b1f06577",
        "normalized": "a34fc35bbfc975e9d098d7a5f15fe9c62cfd593d9e4f91d2325942ee36343707",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1515,
        "slug": "children-curiosity-learning-through-discovery",
        "slot": "2026-11-28",
        "sha": "b752ef07a547d805a2d56ffee772e54f17eaaf74b396563de4ad1b96ea161472",
        "normalized": "8b30d9711ab7aad607401d4370ff31ade7d12058b901a714c40d1d508baed4e3",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1509,
        "slug": "returning-to-routine-after-infidelity",
        "slot": "2026-11-26",
        "sha": "819e2e9860a09c124e5d8b636909d1eef17214a68dbf3bda604be5ee80c57b2f",
        "normalized": "3505486faaf7103137c5290631ec30e9bad891191641cd4a1920ea4c45e847c3",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1506,
        "slug": "adhd-homework-after-divorce",
        "slot": "2026-11-26",
        "sha": "e905444116d072b3d52f877a7970bc5f6c925c10992f4d36a7b41b7097b05230",
        "normalized": "76a1b278e323db15967e913285fcecb037dd7e261a06f9f30fe00635c676acf6",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1503,
        "slug": "parenting-perfectionism-social-media-pressure",
        "slot": "2026-11-26",
        "sha": "e5aa077fdc8f03cb5069b46c246881363155304f7d8c23a965c499ab3c6c0c5e",
        "normalized": "ba836f0fd999429a03673de5780a44d5ff3426bda0cbfc1f3e3b31749ae6fcdc",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1501,
        "slug": "parents-phone-distraction-child-connection",
        "slot": "2026-11-26",
        "sha": "4a04bf10b84868cac315937e4c863a35b0faca069af18947c0e8a535fc85e7f6",
        "normalized": "61f14cdab9a7c649ff89d4b3cc453af446d5bdaa84a454e2dc613a18f2522700",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1537,
        "slug": "black-friday-kids-shopping-boundaries",
        "slot": "2026-11-29",
        "sha": "259de36a46a2edfad3594e822275cea221b9e8581ed9a061d9b7024d067825d3",
        "normalized": "aa88a5dcc0b5c635f1134e7ecb86bbfd9122e95df075fd8edff04820b62bacd8",
        "prompts": {
            "overview": "e9ad4fcec7557bcc02b987f11349d2cf39e290c0ea4d13687a60edca933e6666",
            "short": "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034"
        }
    },
    {
        "pr": 1474,
        "slug": "child-photo-consent-sharenting-family-privacy",
        "slot": "2026-11-23",
        "sha": "343a11f3ae8b35092e3c8399f9d4c7dd119ac9213958f49af76cc401790f4165",
        "normalized": "aba28953a4be8114b59102b5da5699d92d039e50aceedf2710af7c3a43f43d76",
        "prompts": {
            "overview": "693c2de0bd131f0320cf7a1a6543bd1919987b0191410f64b6084e40d2308e1c",
            "short": "c7e53bcba6a7e998a4549a0c3b5b5599a80616413c67ce0bef006f547217fc09"
        }
    },
    {
        "pr": 1545,
        "slug": "family-gathering-conflict-children",
        "slot": "2026-11-30",
        "sha": "d32dc4ff9228c6ce1c9e3c8d1293bc6cb0778fb2011edc90c8b7cbb0507f5c56",
        "normalized": "a51766e31b5025e36cf747bf42882237425e2f2baa042c7924904776e2ced2db",
        "prompts": {
            "overview": "7e2d40b7c1e7bfeaf523867cd8e7887f75b3733eb5f03d7bae9d624789a1d832",
            "short": "1369ad2cfaef297168a754945e1d07b7b59d7ae96233d103d0c9d6c9c4a8f961"
        }
    }
]
KINDS = ("overview", "short")


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def require(ok, code):
    if not ok:
        raise StateInvalid(code)


def by_id(rows):
    ids = [r.id for r in rows]
    require(all(isinstance(i,str) and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",i)
                for i in ids) and len(set(ids)) == len(ids), "BACKLOG_READBACK_INVALID_OR_DUPLICATE_ID")
    return dict(zip(ids,rows))


# Exact hashes of previously rejected originals; no automatic approval.
HELD_BYTES = {
    "adhd-homework-after-divorce:short": "0f75b2b4271f386a7ebe0d998bb8bf250af264482eb5df594fa77e4fb5b46cb1",
    "marital-satisfaction-choosing-your-partner:overview": "25c2c9634c6e6f59d6abe6ad7b1fd1280530d4d8b8045c36b6648bed11626cd1",
    "parenting-clothing-boundaries-by-age:short": "4505aaffeca4f82182897f177db895bbf01ea7ef4d8362ff71ad73e3d76988a3",
    "returning-to-routine-after-infidelity:overview": "464a33f987a55d0f1d2048e4295e5700f91a578e335f73882ee7c31869a31c22",
    "family-gathering-conflict-children:overview": "656485162a3deaee945d1e67d665db5c2dbb4bdf8cc172dd0db2b3992473010c",
    "black-friday-kids-shopping-boundaries:short": "6d9d7fab78de15f1d95d4bf98ae5b50017586b300c86a46282e5e9b2b728549e",
    "family-gathering-conflict-children:short": "817916d18e3b1d5a2d7508767cf84eb3b876429c74143a2a2a4abbb4ff14f9cb",
    "black-friday-kids-shopping-boundaries:overview": "a0a3e5dc7dbb05d8b60a4b717331a62002a2b928dff164070f0e107a9154bee1",
    "marital-satisfaction-choosing-your-partner:short": "b2432e2998f5e751d9e7cba77b5cb6b93c92961ea3b2d3624ec56993d63971d1",
    "parenting-clothing-boundaries-by-age:overview": "e2727030b9b6f42a9db67cd0d7e0bc5691c6e92f819f79da0cafb3ae98e06960",
    "adhd-homework-after-divorce:overview": "e9d7068897bbe2d01b140b498b0d5379f0f4f70db4f133e25e8440706ae49853"
}


def technical_media_report(path, kind, expected_sha):
    require(path.is_file() and not path.is_symlink() and 1024 < path.stat().st_size <= 256*1024*1024,
            "BACKLOG_MEDIA_FILE_INVALID")
    with path.open("rb") as stream:
        file_sha=hashlib.file_digest(stream,"sha256").hexdigest()
    raw=subprocess.run(["ffprobe","-v","error","-show_entries",
                        "stream=codec_type,codec_name,width,height:format=duration",
                        "-of","json",str(path)],capture_output=True,text=True,check=True,timeout=30)
    info=json.loads(raw.stdout)
    video=[s for s in info["streams"] if s["codec_type"]=="video"]
    audio=[s for s in info["streams"] if s["codec_type"]=="audio"]
    reasons=[]
    duration=float(info["format"]["duration"])
    lo,hi,review_hi=(90,180,300) if kind=="overview" else (45,60,90)
    duration_valid=math.isfinite(duration) and duration>0
    duration_target_met=duration_valid and lo<=duration<=hi
    duration_within_review_range=duration_valid and lo<=duration<=review_hi
    advisories=[]
    if not duration_valid:
        reasons.append("INVALID_DURATION")
    elif not duration_within_review_range:
        reasons.append("DURATION_OUTSIDE_REVIEW_RANGE")
    if duration_valid and not duration_target_met:
        advisories.append("DURATION_OUTSIDE_TARGET")
    w,h=(video[0].get("width",0),video[0].get("height",0)) if len(video)==1 else (0,0)
    if type(w) is not int or type(h) is not int or w<=0 or h<=0:
        reasons.append("INVALID_VIDEO_STREAM")
    elif (w*9!=h*16 if kind=="overview" else w*16!=h*9):
        reasons.append("ASPECT_RATIO_MISMATCH")
    if len(video)!=1 or len(audio)!=1:
        reasons.append("STREAM_COUNT_MISMATCH")
    if video and video[0].get("codec_name")!="h264":
        reasons.append("VIDEO_CODEC_MISMATCH")
    reasons.append("PREVIOUS_EXACT_FILE_QUALITY_HOLD" if file_sha==expected_sha else "ORIGINAL_BYTES_NOT_CONFIRMED")
    decode=subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(path),
                           "-map","0:v:0","-map","0:a:0","-f","null","-"],
                          capture_output=True,check=False,timeout=90)
    if decode.returncode:
        reasons.append("FULL_DECODE_FAILED")
    return {"media_sha256":file_sha,"width":w,"height":h,
            "duration_seconds":round(duration,3) if duration_valid else None,
            "duration_target_seconds":[lo,hi],"duration_target_met":duration_target_met,
            "duration_within_target":duration_target_met,
            "duration_review_range_seconds":[lo,review_hi],
            "duration_within_review_range":duration_within_review_range,
            "advisories":advisories,
            "full_stream_decode_pass":decode.returncode==0,
            "previously_held_bytes_match":file_sha==expected_sha,
            "disposition":"QUALITY_HOLD","reasons":reasons,
            "full_audio_editorial_verified":False,"full_motion_editorial_verified":False,
            "female_narration_verified":False,"publication_authorized":False}


async def review_download(client, notebook_id, artifact_id, row):
    with tempfile.TemporaryDirectory(prefix="kesher-cloud-existing-media-") as root:
        path=Path(root)/"original.mp4"
        try:
            await asyncio.wait_for(client.artifacts.download_video(notebook_id,str(path),
                                                                     artifact_id=artifact_id),timeout=90)
            return await asyncio.to_thread(technical_media_report,path,row["kind"],
                                          HELD_BYTES.get(row["slug"]+":"+row["kind"]))
        except Exception:
            return {"disposition":"DOWNLOAD_OR_TECHNICAL_QA_BLOCKED","publication_authorized":False,
                    "female_narration_verified":False}


async def inspect(client, targets, current_source, *, video_type="video", review=None):
    books = by_id(await client.notebooks.list())
    found = [b for b in books.values() if b.title == TITLE]
    require(len(found)==1, "BACKLOG_READBACK_NOTEBOOK_NOT_UNIQUE")
    book=found[0]
    # SDK is_owner alone can default True when the actual role is absent.
    require(book.id not in PRODUCTION and getattr(book,"role",None)==1,
            "BACKLOG_READBACK_NOTEBOOK_OWNER_UNVERIFIED")
    sources=by_id(await client.sources.list(book.id,strict=True))
    listing=await client.artifacts.list_with_status(book.id,artifact_type=video_type)
    require(listing.is_complete is True and not listing.failures,"BACKLOG_READBACK_INCOMPLETE_LIST")
    videos=by_id(listing.items)
    matched=set()
    results=[]
    for target in targets:
        slug=target["slug"]
        old=target["sha"]
        current_ok=False
        current_reason="CURRENT_SOURCE_LOOKUP_FAILED"
        current_body_sha=None
        try:
            current=current_source(slug)
            if isinstance(current.get("body"),str):
                current_body_sha=sha(current["body"])
            if current.get("slug")!=slug:
                current_reason="CURRENT_SLUG_MISMATCH"
            elif current.get("date")!=target["slot"]:
                current_reason="CURRENT_SLOT_MISMATCH"
            elif current.get("content_sha256")!=old or current_body_sha!=old:
                current_reason="CURRENT_CONTENT_SHA_MISMATCH"
            else:
                current_ok=True
                current_reason="CURRENT_SOURCE_EXACT"
        except (ValueError,RuntimeError,TypeError,KeyError,AttributeError):
            pass
        title="private:"+slug+":"+old
        selected=[s for s in sources.values() if s.title==title]
        source=selected[0] if len(selected)==1 else None
        source_ok=False
        source_reason="EXPECTED_TITLE_ABSENT" if not selected else "DUPLICATE_EXPECTED_TITLE"
        source_task_count=None
        if source is not None:
            full=await client.sources.get_fulltext(book.id,source.id)
            source_task_count=sum(v.kind==video_type and tuple(v.source_ids)==(source.id,)
                                  for v in videos.values())
            if full.source_id!=source.id or full.title!=title:
                source_reason="SOURCE_ID_OR_TITLE_MISMATCH"
            elif not isinstance(full.content,str):
                source_reason="SOURCE_TEXT_UNAVAILABLE"
            elif sha(" ".join(full.content.split()))!=target["normalized"]:
                source_reason="SOURCE_TEXT_SHA_MISMATCH"
            else:
                source_ok=True
                source_reason="PROVIDER_SOURCE_EXACT"
        for kind in KINDS:
            matches=[]
            if source_ok:
                matches=[v for v in videos.values() if v.kind==video_type
                         and tuple(v.source_ids)==(source.id,)
                         and isinstance(v.generation_prompt,str)
                         and sha(v.generation_prompt)==target["prompts"][kind]]
            matched.update(v.id for v in matches)
            row={"slug":slug,"slot":target["slot"],"kind":kind,"source_sha256":old,
                 "current_source_matches":current_ok,"provider_source_matches":source_ok,
                 "current_source_reason":current_reason,"current_body_sha256":current_body_sha,
                 "provider_source_reason":source_reason,"expected_title_count":len(selected),
                 "singleton_source_task_count":source_task_count,
                 "match_count":len(matches),"prior_uncertain":(target["pr"],kind)==(1509,"short"),
                 "generation_authorized":False,"upload_authorized":False,"quality_verified":False}
            if not current_ok:
                row["status"]="SOURCE_CHANGED_HOLD"
            elif not source_ok:
                row["status"]="SOURCE_UNVERIFIED_HOLD"
            elif len(matches)!=1:
                row["status"]="NO_MATCH_HOLD" if not matches else "DUPLICATE_MATCH_HOLD"
            else:
                task=matches[0]
                row["task_fingerprint"]=sha(task.id)
                row["status"]="EXACT_COMPLETED_QA_PENDING" if task.status_str=="completed" else "EXACT_PROVIDER_TASK_HOLD"
                if task.status_str=="completed" and review is not None:
                    row["technical_review"]=await review(client,book.id,task.id,row)
                    row["status"]=row["technical_review"]["disposition"]
            results.append(row)
    return {"schema_version":1,"review_only":True,"video_count":len(videos),
            "unmatched_video_count":len(set(videos)-matched),
            "rows":results,"provider_mutations":False,"contract_complete":False}


def main(environ=None):
    env=os.environ if environ is None else environ
    if not (env.get("GITHUB_REPOSITORY")==REPO and env.get("GITHUB_REF")=="refs/heads/main"
            and env.get("GITHUB_EVENT_NAME")=="workflow_dispatch"
            and env.get("GITHUB_JOB")=="github_owner_live_inventory"
            and env.get("GITHUB_WORKFLOW_REF")==REPO+"/.github/workflows/kesher-controller-liveness.yml@refs/heads/main"
            and env.get("BACKLOG_READBACK_ROUTE")=="github_only_auth_probe"
            and re.fullmatch(r"[0-9a-f]{40}",env.get("GITHUB_SHA",""))
            and env.get("GITHUB_SHA")==env.get("REVIEWED_REVISION")):
        print("BACKLOG_READBACK_UNTRUSTED_INVOCATION")
        return 2
    async def read():
        from notebooklm import NotebookLMClient
        from notebooklm.types import ArtifactType
        from scripts.kesher_daily_pipeline import article_by_slug
        async with NotebookLMClient.from_storage(timeout=45,rate_limit_max_retries=2,server_error_max_retries=2) as client:
            return await inspect(client,TARGETS,article_by_slug,video_type=ArtifactType.VIDEO,review=review_download)
    try:
        print("KESHER_PRIVATE_BACKLOG_READBACK "+json.dumps(asyncio.run(read()),ensure_ascii=False,sort_keys=True))
        return 0
    except Exception:
        print("BACKLOG_READBACK_BLOCKED")
        return 2


if __name__=="__main__":
    raise SystemExit(main())
