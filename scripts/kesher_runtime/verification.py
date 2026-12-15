"""Source-derived publication metadata and independent remote observation.

YouTube limits: https://developers.google.com/youtube/v3/docs/videos#snippet
Public completion additionally requires processing/visibility and media provenance;
matching local metadata or finding a URL substring is never enough.
"""
from __future__ import annotations

import re

from .identity import MediaIdentity, SourceIdentity, digest

SITE_URL = 'https://kesher.saharoni.com'
YOUTUBE_CHANNEL_ID = 'UCx5fEFvdVf28HLAR2dFW64Q'
VERIFIER_VERSION = 1
HEBREW_LANGUAGE_CODES = {'he', 'iw'}
SHORT_TITLE_PREFIX = 'בקצרה: '
APPOINTMENT_URL = SITE_URL + '/appointment'


class VerificationError(ValueError):
    pass


def _sanitize_youtube_tags(raw_tags: list[str]) -> list[str]:
    """Split comma-containing tags so YouTube's comma parser cannot corrupt them."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in raw_tags:
        for part in str(raw or '').split(','):
            tag = part.strip().strip('"').strip()
            if tag and tag not in seen:
                seen.add(tag)
                cleaned.append(tag)
    return cleaned


def _youtube_tags_match(remote_tags: list[str], expected_tags: list[str]) -> bool:
    remote_clean = [str(t).strip() for t in (remote_tags or []) if str(t).strip()]
    expected_clean = [str(t).strip() for t in (expected_tags or []) if str(t).strip()]
    if sorted(remote_clean) == sorted(expected_clean):
        return True
    if not remote_clean or not expected_clean:
        return False
    # YouTube's server-side comma parser merges/splits comma-containing tags from
    # legacy uploads while preserving the exact word sequence in order.
    remote_tokens = re.sub(r'[,\s"]+', ' ', ' '.join(remote_clean)).strip()
    expected_tokens = re.sub(r'[,\s"]+', ' ', ' '.join(expected_clean)).strip()
    return bool(remote_tokens) and remote_tokens == expected_tokens


def publication_metadata(source: dict, kind: str) -> dict:
    if kind not in {'overview', 'short'}:
        raise VerificationError('Explicit overview/short kind required')
    title = str(source.get('title') or '').strip()
    slug = str(source.get('slug') or source.get('id') or '').strip()
    url = str(source.get('canonical_url') or '').strip()
    excerpt = str(source.get('excerpt') or '').strip()
    if not title or not slug or url != f'{SITE_URL}/blog/{slug}':
        raise VerificationError('Source title and exact canonical article URL required')
    custom_title = source.get('short_title' if kind == 'short' else 'video_title')
    prefix = SHORT_TITLE_PREFIX if kind == 'short' and (not custom_title or custom_title == source.get('title')) else ''
    raw_title = str(custom_title or title).strip()
    if prefix and raw_title.startswith(prefix):
        prefix = ''
    title = prefix + raw_title[:100 - len(prefix)]
    # Reserve complete URLs first, then fit UTF-8 prose into YouTube's byte
    # limit. Cutting the whole description can silently sever an article URL.
    # Specialty parenting coordination must begin with an eligibility and
    # safety inquiry; direct appointment booking bypasses its intake policy.
    if source.get('category') == 'תיאום הורי':
        cta_label = 'לבירור התאמה ראשוני'
        cta_url = SITE_URL + '/contact?service=parenting_coordination'
    else:
        cta_label = 'לתיאום פגישה'
        cta_url = APPOINTMENT_URL
    suffix = f'\n\nלקריאת המאמר המלא:\n{url}\n\nלאתר קשר:\n{SITE_URL}\n\n{cta_label}:\n{cta_url}'
    available = 5000 - len(suffix.encode('utf-8'))
    if available < 0:
        raise VerificationError('Canonical links exceed YouTube description limit')
    geo_field = 'short_geo_description' if kind == 'short' else 'video_geo_description'
    alt_geo_field = 'shortGeoDescription' if kind == 'short' else 'videoGeoDescription'
    raw_geo_body = str(source.get(geo_field) or source.get(alt_geo_field) or '').strip()
    if raw_geo_body:
        from scripts.youtube_description_validator import (
            YOUTUBE_BODY_MAX_UTF8_BYTES,
            validate_youtube_geo_aeo_description,
        )
        max_geo_bytes = min(available, YOUTUBE_BODY_MAX_UTF8_BYTES)
        if len(raw_geo_body.encode('utf-8')) > max_geo_bytes:
            raise VerificationError(f'YouTube GEO/AEO {kind} description body exceeds UTF-8 byte budget')
        description = (raw_geo_body + suffix).strip()
        geo_errors = validate_youtube_geo_aeo_description(
            description,
            kind=kind,
            require_geo_structure=True,
            require_timestamps=False,
        )
        if geo_errors:
            raise VerificationError('YouTube GEO/AEO metadata invalid: ' + '; '.join(geo_errors))
    else:
        excerpt = excerpt.encode('utf-8')[:available].decode('utf-8', errors='ignore').rstrip()
        description = (excerpt + suffix).strip()
    if any(char in title + description for char in '<>'):
        raise VerificationError('YouTube metadata contains unsupported angle brackets')
    tags = list(dict.fromkeys(str(source.get(key) or '').strip() for key in ('category', 'subcategory')))
    supplied = source.get('short_youtube_metadata' if kind == 'short' else 'youtube_metadata') or {}
    if not supplied and isinstance(source.get('youtube_metadata'), dict):
        supplied = source['youtube_metadata']
    if isinstance(supplied.get('tags'), list):
        tags = list(dict.fromkeys(str(tag).strip() for tag in supplied['tags'] if str(tag).strip()))
    elif isinstance(source.get('shortTags' if kind == 'short' else 'videoTags'), list):
        tags = list(dict.fromkeys(tags + [str(t).strip() for t in source.get('shortTags' if kind == 'short' else 'videoTags') if str(t).strip()]))
    return {'title': title, 'description': description, 'tags': _sanitize_youtube_tags([tag for tag in tags if tag])}


def match_youtube_metadata(item: dict, row: dict) -> dict:
    """Validate both the local expectation and the remotely fetched resource."""
    kind = {'video_overview': 'overview', 'article_short': 'short'}.get(item.get('type'))
    if kind is None:
        raise VerificationError('Media kind missing or ambiguous')
    source = dict(item.get('source') or {})
    if 'youtube_metadata' not in source and 'youtube_metadata' in item:
        source['youtube_metadata'] = item['youtube_metadata']
    try:
        identity = MediaIdentity(SourceIdentity(source['date'], source['slug'], source['content_sha256']), kind)
    except (KeyError, TypeError, ValueError) as exc:
        raise VerificationError('Full immutable source identity required for public verification') from exc
    expected = publication_metadata(source, kind)
    from scripts.kesher_free_stock_broll import provider_credit_lines
    for line in provider_credit_lines(item.get('enhancement_assets_used') or []):
        expected['description'] += '\n\n' + line
    if len(expected['description'].encode('utf-8')) > 5000:
        raise VerificationError('Attributed metadata exceeds YouTube description limit')
    local = item.get('youtube_metadata') or {}
    if any(local.get(field) != expected[field] for field in ('title', 'description')):
        raise VerificationError('PUBLIC_METADATA_INVALID: local metadata differs from authoritative source contract')
    if not item.get('youtube_id') or row.get('id') != item['youtube_id']:
        raise VerificationError('PUBLIC_METADATA_INVALID: returned YouTube resource ID differs from requested upload')
    snippet = row.get('snippet') or {}
    if snippet.get('channelId') != YOUTUBE_CHANNEL_ID:
        raise VerificationError('PUBLIC_METADATA_INVALID: wrong YouTube channel')
    for field in ('title', 'description'):
        if snippet.get(field) != expected[field]:
            raise VerificationError(f'PUBLIC_METADATA_INVALID: remote {field} differs from authoritative metadata')
    if (snippet.get('defaultLanguage') not in HEBREW_LANGUAGE_CODES
            or snippet.get('defaultAudioLanguage') not in HEBREW_LANGUAGE_CODES):
        raise VerificationError('PUBLIC_METADATA_INVALID: remote metadata/audio language is not Hebrew')
    if not _youtube_tags_match(snippet.get('tags') or [], expected['tags']):
        raise VerificationError('PUBLIC_METADATA_INVALID: remote tags differ from source-derived tags')
    return {
        'verifier_version': VERIFIER_VERSION, 'identity': identity.to_dict(),
        'slug': identity.source.slug, 'content_sha256': identity.source.content_sha256, 'kind': kind,
        'remote_title': snippet['title'], 'remote_description': snippet['description'],
        'remote_tags': snippet.get('tags') or [], 'metadata_sha256': digest(expected),
        'article_url': source['canonical_url'], 'site_url': SITE_URL,
    }
