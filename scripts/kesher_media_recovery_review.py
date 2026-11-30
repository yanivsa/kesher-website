"""Offline review preparation ONLY. No network, deployment, provider or Git writes.

Inputs must be obtained from the approved live readback and durable controller
artifacts. The returned catalog is a proposed candidate, not authorization.
Existing unapproved media remains a hold; do not regenerate it automatically.
"""
import argparse
import copy
import json
import re
from pathlib import Path

from scripts.kesher_daily_pipeline import source_metadata
from scripts.kesher_runtime.media_worker import require_owner_media_quality
from scripts.kesher_runtime.state import StateInvalid

CHANNEL = 'UCx5fEFvdVf28HLAR2dFW64Q'
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}')
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')


def fetch_exact_youtube_readback(youtube, video_ids):
    """Read-only adapter for an already authorized authenticated client.

    Never opens credentials, uploads, changes metadata, or grants authority.
    The caller must use the approved invocation and retain trusted run evidence.
    A missing/foreign/duplicate record is a hard hold, not permission to create.
    """
    ids = list(video_ids)
    if (not ids or len(ids) > 500 or len(ids) != len(set(ids))
            or any(not isinstance(v, str) or not VIDEO_ID.fullmatch(v) for v in ids)):
        raise ValueError('INVALID_EXACT_YOUTUBE_ID_SET')
    account = youtube.channels().list(part='id', mine=True).execute()
    rows = account.get('items') if isinstance(account, dict) else None
    if (not isinstance(rows, list) or len(rows) != 1
            or not isinstance(rows[0], dict) or rows[0].get('id') != CHANNEL):
        raise ValueError('WRONG_AUTHENTICATED_YOUTUBE_CHANNEL')
    records = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i+50]
        result = youtube.videos().list(
            part='snippet,status,processingDetails', id=','.join(chunk)).execute()
        rows = result.get('items') if isinstance(result, dict) else None
        if (not isinstance(rows, list) or result.get('nextPageToken')):
            raise ValueError('INCOMPLETE_EXACT_YOUTUBE_PAGE')
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError('INVALID_EXACT_YOUTUBE_RECORD')
            vid = row.get('id')
            if (vid not in chunk or vid in records
                    or (row.get('snippet') or {}).get('channelId') != CHANNEL):
                raise ValueError('YOUTUBE_RECORD_IDENTITY_MISMATCH')
            # Keep only fields the review planner consumes.
            snippet = row.get('snippet') or {}
            status = row.get('status') or {}
            processing = row.get('processingDetails') or {}
            records[vid] = {
                'id': vid,
                'snippet': {'channelId': snippet.get('channelId'),
                            'description': snippet.get('description')},
                'status': {'privacyStatus': status.get('privacyStatus'),
                           'uploadStatus': status.get('uploadStatus')},
                'processingDetails': {'processingStatus': processing.get('processingStatus')},
            }
    if set(records) != set(ids):
        raise ValueError('INCOMPLETE_EXACT_YOUTUBE_READBACK')
    return records


def _exact_item(items, slug, sha, kind):
    found = [i for i in items if isinstance(i, dict)
             and (i.get('source') or {}).get('slug') == slug
             and (i.get('source') or {}).get('content_sha256') == sha
             and i.get('status') != 'superseded']
    if len(found) != 1:
        return None, 'NO_EXACT_ITEM' if not found else 'AMBIGUOUS_EXACT_ITEMS'
    return found[0], None


def _review(item, kind, slug, sha, slot, live, approval_root):
    if item is None:
        return ['NO_EXACT_ITEM']
    reasons = []
    vid = item.get('youtube_id')
    if not isinstance(vid, str) or not VIDEO_ID.fullmatch(vid):
        reasons.append('NO_PUBLIC_ID')
        vid = ''
    if item.get('status') != 'uploaded' or item.get('uploaded') is not True:
        reasons.append('NOT_UPLOADED')
    if item.get('technical_verified') is not True or item.get('signature_verified') is not True:
        reasons.append('TECHNICAL_OR_SIGNATURE_HOLD')
    if not item.get('task_id') or 'notebooklm' not in str(item.get('visual_pipeline', '')).lower():
        reasons.append('NOTEBOOKLM_PROVENANCE_HOLD')
    media = item.get('media') or {}
    raw = item.get('provider_raw_media') or {}
    def ratio_ok(m, a, b, w, h):
        x, y = m.get('width'), m.get('height')
        return type(x) is int and type(y) is int and x >= w and y >= h and a <= x/y <= b
    if kind == 'overview':
        if not ratio_ok(media, 1.75, 1.81, 800, 450):
            reasons.append('LANDSCAPE_HOLD')
    else:
        if (not ratio_ok(media, .55, .575, 360, 640)
                or not ratio_ok(raw, .55, .575, 360, 640)
                or item.get('provider_native_short') is not True
                or item.get('provider_video_format') != 'short'
                or item.get('shared_provider_identity')
                or item.get('adopted_from_long_item_id')):
            reasons.append('NATIVE_SHORT_HOLD')
    # An old upload receipt is useful evidence, not a current public readback.
    receipt = item.get('youtube_verification') or {}
    identity = receipt.get('identity') or {}
    url = 'https://kesher.saharoni.com/blog/' + slug
    def link(desc):
        return isinstance(desc, str) and url in desc.split()
    if (receipt.get('video_id') != vid or receipt.get('channel_id') != CHANNEL
            or receipt.get('privacy_status') != 'public'
            or receipt.get('processing_status') != 'succeeded'
            or receipt.get('article_url') != url
            or identity.get('slug') != slug or identity.get('content_sha256') != sha
            or identity.get('kind') != kind or identity.get('slot') != slot
            or not link(receipt.get('remote_description'))):
        reasons.append('RECORDED_YOUTUBE_IDENTITY_HOLD')
    # Fresh authenticated API readback, not oEmbed author name or historical state.
    current = live.get(vid) or {}
    if (current.get('id') != vid or (current.get('snippet') or {}).get('channelId') != CHANNEL
            or (current.get('status') or {}).get('privacyStatus') != 'public'
            or (current.get('status') or {}).get('uploadStatus') != 'processed'
            or (current.get('processingDetails') or {}).get('processingStatus') != 'succeeded'
            or not link((current.get('snippet') or {}).get('description'))):
        reasons.append('FRESH_AUTHENTICATED_YOUTUBE_READBACK_REQUIRED')
    try:
        require_owner_media_quality(item, kind, approval_root=approval_root)
    except (StateInvalid, TypeError, ValueError, OSError) as exc:
        reasons.append(str(exc).split(':', 1)[0])
    return sorted(set(reasons))


def prepare(posts, bindings, long_items, short_items, live, approval_root, targets):
    if len(targets) != len(set(targets)) or any(not SLUG.fullmatch(x) for x in targets):
        raise ValueError('INVALID_TARGET_SET')
    result_posts, result_bindings = copy.deepcopy(posts), copy.deepcopy(bindings)
    rows = []
    for slug in targets:
        matched = [p for p in result_posts if (p.get('slug') or p.get('id')) == slug]
        if len(matched) != 1:
            rows.append({'slug': slug, 'status': 'HOLD', 'reasons': ['CATALOG_IDENTITY_AMBIGUOUS']})
            continue
        post = matched[0]
        try:
            sha = source_metadata(post)['content_sha256']
        except (ValueError, RuntimeError, KeyError, TypeError):
            rows.append({'slug': slug, 'status': 'HOLD', 'reasons': ['ARTICLE_SOURCE_INVALID']})
            continue
        li, le = _exact_item(long_items, slug, sha, 'overview')
        si, se = _exact_item(short_items, slug, sha, 'short')
        lr = [le] if le else _review(li, 'overview', slug, sha, post['date'], live, approval_root)
        sr = [se] if se else _review(si, 'short', slug, sha, post['date'], live, approval_root)
        a, b = (li or {}).get('youtube_id'), (si or {}).get('youtube_id')
        reasons = []
        if li and si and (a == b and a or li.get('task_id') == si.get('task_id')):
            reasons.append('SHARED_MEDIA_IDENTITY')
        current = result_bindings.get(slug) or {}
        # Never replace an existing conflicting binding through a batch planner.
        if any(v and v != a for v in (post.get('youtubeVideoId'), current.get('youtubeId'))):
            reasons.append('EXISTING_LONG_CONFLICT')
        if any(v and v != b for v in (post.get('youtubeShortId'), current.get('youtubeShortId'), current.get('shortYoutubeId'))):
            reasons.append('EXISTING_SHORT_CONFLICT')
        # Reusing a video assigned to any other slug is forbidden.
        if (a or b) and any(k != slug and any(v in {a,b} and v for v in
                (entry.get('youtubeId'), entry.get('youtubeShortId'), entry.get('shortYoutubeId')))
                for k, entry in result_bindings.items()):
            reasons.append('CROSS_ARTICLE_ID_CONFLICT')
        if (a or b) and any(p is not post and any(v in {a,b} and v for v in
                (p.get('youtubeVideoId'), p.get('youtubeShortId'))) for p in result_posts):
            reasons.append('CROSS_ARTICLE_ID_CONFLICT')
        row = {'slug': slug, 'content_sha256': sha, 'long_id': a, 'short_id': b,
               'long_item_id': (li or {}).get('id'), 'short_item_id': (si or {}).get('id'),
               'long_holds': lr, 'short_holds': sr, 'reasons': sorted(set(reasons)),
               'status': 'HOLD' if lr or sr or reasons else 'REVIEW_CANDIDATE_ONLY'}
        rows.append(row)
        if row['status'] == 'REVIEW_CANDIDATE_ONLY':
            post['youtubeVideoId'], post['youtubeShortId'] = a, b
            result_bindings[slug] = {**current, 'youtubeId': a, 'youtubeShortId': b, 'shortYoutubeId': b}
            if source_metadata(post)['content_sha256'] != sha:
                raise ValueError('SOURCE_CHANGED_DURING_BINDING')
    return {'publication_authorized': False, 'contract_complete': False,
            'rows': rows, 'candidate_posts': result_posts, 'candidate_bindings': result_bindings}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('posts','bindings','long-state','short-state','live-readback','targets','approval-root','output'):
        ap.add_argument('--'+key, required=True, type=Path)
    a = ap.parse_args()
    def read(p): return json.loads(p.read_text())
    result = prepare(read(a.posts), read(a.bindings), read(a.long_state)['items'],
                     read(a.short_state)['items'], read(a.live_readback),
                     a.approval_root, read(a.targets))
    # Exclusive create, never write production catalog or overwrite an old review.
    with a.output.open('x', encoding='utf-8') as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
    print(json.dumps({'total':len(result['rows']), 'candidate_count':
        sum(r['status']=='REVIEW_CANDIDATE_ONLY' for r in result['rows']),
        'publication_authorized':False, 'contract_complete':False}))


if __name__ == '__main__':
    main()
