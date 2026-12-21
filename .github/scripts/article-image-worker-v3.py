#!/usr/bin/env python3
"""Hardened trusted image worker for Kesher Pipeline v3.

The worker is deliberately single-attempt. The content controller owns any
workflow retry. Inside one attempt providers fall through deterministically:
Gemini -> Unsplash -> Pexels -> repository-curated local fallback.

External images are accepted only after actual pixel-level Gemini verification.
The local fallback is read from trusted main, never from the article PR head.
PR evidence is written before the Git commit so a partial GitHub API failure is
recoverable and idempotent on the next controller-owned attempt.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.kesher_article_contract import (
    IMAGE_EVIDENCE_FIELDS, IMAGE_PROVIDER_RULES, article_sha256, exact_field,
    image_proof_errors, image_visual_identity, replace_image_evidence,
)

CORE_PATH = Path(__file__).with_name("article-image-worker.py")
spec = importlib.util.spec_from_file_location("kesher_article_image_worker_core", CORE_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Unable to load image worker core from {CORE_PATH}")
core = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = core
spec.loader.exec_module(core)

GEMINI_MODEL = "gemini-3.1-flash-image"
VERIFY_MODEL = "gemini-3.5-flash"
IMAGE_PREFIX = core.IMAGE_PREFIX
PUBLIC_PREFIX = core.PUBLIC_PREFIX
TRUSTED_PROVIDERS = set(IMAGE_PROVIDER_RULES)
TRUSTED_RESULTS = {"generated", "stock", "local_fallback"}


def google_key() -> str:
    return (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()


def google_json(url: str, body: dict[str, Any]) -> dict[str, Any]:
    key = google_key()
    if not key:
        raise RuntimeError("Gemini API key is unavailable")
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "x-goog-api-key": key,
            "Content-Type": "application/json",
            "User-Agent": "kesher-image-worker-v3",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read(core.MAX_DOWNLOAD_BYTES + 1)
    if not raw or len(raw) > core.MAX_DOWNLOAD_BYTES:
        raise RuntimeError("Gemini response empty or exceeded size limit")
    payload = json.loads(raw.decode("utf-8"))
    if not isinstance(payload, dict):
        raise RuntimeError("Gemini response was not an object")
    return payload


def _parts(payload: dict[str, Any]) -> list[dict[str, Any]]:
    parts: list[dict[str, Any]] = []
    for candidate in payload.get("candidates") or []:
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content") or {}
        if isinstance(content, dict):
            parts.extend(part for part in (content.get("parts") or []) if isinstance(part, dict))
    return parts


def extract_generated_image(payload: dict[str, Any]) -> bytes | None:
    for part in reversed(_parts(payload)):
        block = part.get("inlineData") or part.get("inline_data")
        if isinstance(block, dict) and isinstance(block.get("data"), str):
            return base64.b64decode(block["data"])
    return None


def extract_text(payload: dict[str, Any]) -> str:
    return "\n".join(
        str(part.get("text") or "").strip()
        for part in _parts(payload)
        if str(part.get("text") or "").strip()
    ).strip()


def mime_for(ext: str) -> str:
    return "image/png" if ext == "png" else "image/jpeg"


def verify_pixels(post: dict[str, Any], data: bytes, ext: str) -> tuple[bool, str]:
    """Verify actual pixels. Never infer visual match from search metadata."""
    if not google_key():
        return False, "pixel verifier unavailable"
    prompt = (
        "Inspect the ACTUAL pixels of this candidate article hero image. "
        "Return exactly one line beginning MATCH| or REJECT|. "
        "MATCH only if it is a photorealistic landscape image with real people in a concrete, natural interaction "
        "that is visibly relevant to the article topic, without visible text/logo/infographic, abstract symbolism, "
        "or an empty-room-only composition. After MATCH| write a concrete Hebrew description of what is visibly in "
        "the image, at least 30 characters. Do not claim anything not visible. "
        f"Article title: {post.get('title','')}. Category: {post.get('category','')}. "
        f"Context: {str(post.get('excerpt') or '')[:500]}"
    )
    try:
        payload = google_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{VERIFY_MODEL}:generateContent",
            {
                "contents": [{
                    "parts": [
                        {"inline_data": {"mime_type": mime_for(ext), "data": base64.b64encode(data).decode("ascii")}},
                        {"text": prompt},
                    ]
                }]
            },
        )
        text = extract_text(payload)
    except Exception as exc:
        print(f"IMAGE_PIXEL_VERIFY_FAILED error={type(exc).__name__}", file=sys.stderr)
        return False, "pixel verification failed"
    if not text.startswith("MATCH|"):
        return False, text[:300] or "pixel verifier rejected candidate"
    description = text.split("|", 1)[1].strip()
    if len(description) < 30:
        return False, "pixel verifier returned an underspecified match"
    return True, description


def try_gemini(post: dict[str, Any], attempts: list[str], existing_hashes: set[str] | None = None) -> core.ImageCandidate | None:
    attempts.append("gemini")
    if not google_key():
        return None
    try:
        payload = google_json(
            f"https://generativelanguage.googleapis.com/v1/models/{GEMINI_MODEL}:generateContent",
            {
                "contents": [{"parts": [{"text": core.image_prompt(post)}]}],
                "generationConfig": {
                    "responseModalities": ["IMAGE"],
                    "responseFormat": {"image": {"aspectRatio": "16:9"}},
                },
            },
        )
        data = extract_generated_image(payload)
        if not data:
            raise RuntimeError("Gemini returned no inline image")
        _w, _h, ext = core.validate_candidate(data)
        digest = hashlib.sha256(data).hexdigest()
        if core.candidate_is_duplicate(data, existing_hashes):
            print("IMAGE_PROVIDER_REJECTED provider=gemini reason=sha256_collision", file=sys.stderr)
            return None
        matched, description = verify_pixels(post, data, ext)
        if not matched:
            print("IMAGE_PROVIDER_REJECTED provider=gemini reason=pixel_mismatch", file=sys.stderr)
            return None
        return core.ImageCandidate(
            "Gemini", data, ext,
            f"https://ai.google.dev/gemini-api/docs/models/{GEMINI_MODEL}",
            description, attempts.copy(),
        )
    except Exception as exc:
        print(f"IMAGE_PROVIDER_FAILED provider=gemini error={type(exc).__name__}", file=sys.stderr)
        return None


def _stock_candidate(post: dict[str, Any], attempts: list[str], provider: str, existing_hashes: set[str] | None = None) -> core.ImageCandidate | None:
    # Stock search metadata is not visual evidence. Without a pixel verifier we
    # skip stock entirely and use the repository-curated fallback.
    if not google_key():
        return None
    for query_text in core.stock_queries(post):
        query = urllib.parse.quote(query_text)
        try:
            if provider == "unsplash":
                key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
                if not key:
                    return None
                result = core.request_json(
                    "GET",
                    f"https://api.unsplash.com/search/photos?query={query}&orientation=landscape&per_page=5",
                    headers={"Authorization": f"Client-ID {key}"},
                )
                rows = [
                    ((photo.get("urls") or {}).get("regular"), (photo.get("links") or {}).get("html"))
                    for photo in (result.get("results") or []) if isinstance(photo, dict)
                ]
                label = "Unsplash"
            else:
                key = os.environ.get("PEXELS_API_KEY", "").strip()
                if not key:
                    return None
                result = core.request_json(
                    "GET",
                    f"https://api.pexels.com/v1/search?query={query}&orientation=landscape&per_page=5",
                    headers={"Authorization": key},
                )
                rows = [
                    (((photo.get("src") or {}).get("large") or (photo.get("src") or {}).get("large2x")), photo.get("url"))
                    for photo in (result.get("photos") or []) if isinstance(photo, dict)
                ]
                label = "Pexels"
            for url, source in rows:
                if not url or not source:
                    continue
                data = core.download(str(url))
                _w, _h, ext = core.validate_candidate(data)
                digest = hashlib.sha256(data).hexdigest()
                if core.candidate_is_duplicate(data, existing_hashes):
                    print(f"IMAGE_STOCK_REJECTED provider={provider} reason=sha256_collision", file=sys.stderr)
                    continue
                matched, description = verify_pixels(post, data, ext)
                if matched:
                    return core.ImageCandidate(label, data, ext, str(source), description, attempts.copy())
        except Exception as exc:
            print(f"IMAGE_PROVIDER_FAILED provider={provider} error={type(exc).__name__}", file=sys.stderr)
    return None


def try_unsplash(post: dict[str, Any], attempts: list[str], existing_hashes: set[str] | None = None) -> core.ImageCandidate | None:
    attempts.append("unsplash")
    return _stock_candidate(post, attempts, "unsplash", existing_hashes)


def try_pexels(post: dict[str, Any], attempts: list[str], existing_hashes: set[str] | None = None) -> core.ImageCandidate | None:
    attempts.append("pexels")
    return _stock_candidate(post, attempts, "pexels", existing_hashes)


def local_fallback(repo: str, post: dict[str, Any], _head_ref: str, token: str, attempts: list[str], existing_hashes: set[str] | None = None) -> core.ImageCandidate | None:
    attempts.append("local-curated")
    source_path, description = core.LOCAL_FALLBACKS[core.article_key(post)]
    # Security/trust invariant: the curated source is always read from trusted
    # main, never from a PR-controlled head SHA.
    payload = core.github_content(repo, source_path, "main", token)
    data = core.decode_content(payload)
    _w, _h, ext = core.validate_candidate(data)
    digest = hashlib.sha256(data).hexdigest()
    if core.candidate_is_duplicate(data, existing_hashes):
        print("IMAGE_LOCAL_FALLBACK_REJECTED reason=sha256_collision", file=sys.stderr)
        return None
    return core.ImageCandidate("Local", data, ext, f"local://{source_path}", description, attempts.copy())


def choose_candidate(repo: str, post: dict[str, Any], head_ref: str, token: str, existing_hashes: set[str] | None = None) -> core.ImageCandidate | None:
    attempts: list[str] = []
    for provider in (try_gemini, try_unsplash, try_pexels):
        try:
            candidate = provider(post, attempts, existing_hashes=existing_hashes)
        except TypeError:
            candidate = provider(post, attempts)
        if candidate:
            return candidate
    try:
        return local_fallback(repo, post, head_ref, token, attempts, existing_hashes=existing_hashes)
    except TypeError:
        return local_fallback(repo, post, head_ref, token, attempts)


def word_count(html: str) -> int:
    return len(re.sub(r"<[^>]+>", " ", str(html or "")).strip().split())


def heading_count(html: str) -> int:
    return len(re.findall(r"<h3", str(html or "")))


def publishable(post: dict[str, Any]) -> bool:
    return word_count(str(post.get("content") or "")) >= 500 and heading_count(str(post.get("content") or "")) >= 5


def summaries(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mirror scripts/generate-post-summaries.cjs/content-policy.cjs exactly."""
    result: list[dict[str, Any]] = []
    for post in posts:
        if not isinstance(post, dict) or not publishable(post):
            continue
        row: dict[str, Any] = {
            "id": post.get("id"),
            "title": post.get("title"),
            "date": post.get("date"),
            "category": post.get("category"),
        }
        if post.get("subcategory"):
            row["subcategory"] = post.get("subcategory")
        row["excerpt"] = post.get("excerpt")
        if "image" in post:
            row["image"] = post.get("image")
        result.append(row)
    return result


def trusted_image_present(repo: str, pr: dict[str, Any], post: dict[str, Any], token: str,
                          *, require_head: bool = True) -> bool:
    # A byte-valid child ADHD bank photo is not valid evidence for an adult
    # couples ADHD article. Reject it in both current and historical recovery.
    source = str(post.get("imageSourceUrl") or "")
    if core.is_couples_adhd(post) and source.startswith((
        "local://public/images/fallback/adhd/",
        "local://public/images/fallback/parenting/",
        "local://public/images/fallback/gifted/",
    )):
        return False
    body = str(pr.get("body") or "")
    head_sha = str((pr.get("head") or {}).get("sha") or "")
    if image_proof_errors(post, body, head_sha, require_head=require_head):
        return False
    try:
        payload = core.github_content(repo, "public" + post["image"], head_sha, token)
        data = core.decode_content(payload)
    except Exception:
        return False
    return not image_proof_errors(post, body, head_sha, data, require_head=require_head)


def create_blob(repo: str, token: str, data: bytes, binary: bool) -> str:
    return core.create_blob(repo, token, data, binary)


def commit_files(
    repo: str,
    pr: dict[str, Any],
    token: str,
    files: dict[str, tuple[bytes, bool]],
    delete_paths: list[str],
) -> str:
    head = pr["head"]["sha"]
    head_ref = pr["head"]["ref"]
    commit = core.request_json("GET", f"https://api.github.com/repos/{repo}/git/commits/{head}", token)
    entries: list[dict[str, Any]] = []
    for path, (data, binary) in files.items():
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": create_blob(repo, token, data, binary)})
    for path in sorted(set(delete_paths)):
        if path not in files:
            entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
    tree = core.request_json(
        "POST", f"https://api.github.com/repos/{repo}/git/trees", token,
        {"base_tree": commit["tree"]["sha"], "tree": entries},
    )
    new_commit = core.request_json(
        "POST", f"https://api.github.com/repos/{repo}/git/commits", token,
        {"message": "Attach trusted article image", "tree": tree["sha"], "parents": [head]},
    )
    encoded_ref = urllib.parse.quote(head_ref, safe="")
    core.request_json(
        "PATCH", f"https://api.github.com/repos/{repo}/git/refs/heads/{encoded_ref}", token,
        {"sha": new_commit["sha"], "force": False},
    )
    return str(new_commit["sha"])


def local_source_already_used(post: dict[str, Any], published_posts: list[dict[str, Any]]) -> bool:
    source = str(post.get("imageSourceUrl") or "").strip()
    return source.startswith("local://public/images/") and any(
        isinstance(row, dict)
        and row.get("id") != post.get("id")
        and str(row.get("imageSourceUrl") or "").strip() == source
        for row in published_posts
    )


def restore_prior_trusted_image(repo, pr, post, head_posts, base_posts, token) -> bool:
    """Recover one exact proven artifact without authorizing replacement generation."""
    body = str(pr.get("body") or "")
    prior = str(exact_field(body, "Image Evidence Head") or "").strip()
    current_head = str(pr["head"]["sha"])
    if not re.fullmatch(r"[a-f0-9]{40}", prior) or prior == current_head:
        return False
    historical_posts = core.posts_at(repo, prior, token)
    matches = [row for row in historical_posts if isinstance(row, dict) and row.get("id") == post.get("id")]
    if len(matches) != 1:
        return False
    historical = matches[0]
    if local_source_already_used(historical, base_posts):
        return False
    if image_visual_identity(post) != image_visual_identity(historical):
        return False
    historical_pr = {**pr, "head": {**pr["head"], "sha": prior}}
    if not trusted_image_present(repo, historical_pr, historical, token):
        return False
    image_path = "public" + historical["image"]
    data = core.decode_content(core.github_content(repo, image_path, prior, token))
    if image_proof_errors(historical, body, prior, data):
        return False
    # Preserve existing publication uniqueness barriers, including decoded pixels.
    for published in base_posts:
        image = str(published.get("image") or "")
        if not image:
            continue
        if image == historical["image"]:
            return False
        published_data = core.decode_content(core.github_content(repo, "public" + image, pr["base"]["sha"], token))
        from scripts.kesher_article_contract import image_pixel_sha256
        if hashlib.sha256(published_data).digest() == hashlib.sha256(data).digest() or image_pixel_sha256(published_data) == image_pixel_sha256(data):
            return False

    image_fields = (
        "image", "imageAlt", "imageProvider", "imageSourceUrl",
        "imageIsFallback", "imageCredit", "imageCreditUrl",
    )
    current_has_image = bool(str(post.get("image") or "").strip() or str(post.get("imageAlt") or "").strip())
    if current_has_image:
        if not str(post.get("image") or "").strip() or not str(post.get("imageAlt") or "").strip():
            return False
        if any(post.get(field) != historical.get(field) for field in image_fields):
            return False
        evidence = {label: exact_field(body, label) or "" for label in IMAGE_EVIDENCE_FIELDS}
        evidence["Image Article SHA-256"] = article_sha256(post)
        evidence["Image Evidence Head"] = current_head
        refreshed_body = replace_image_evidence(body, evidence)
        refreshed_pr = {**pr, "body": refreshed_body}
        if not trusted_image_present(repo, refreshed_pr, post, token):
            return False
        core.patch_pr_body(repo, int(pr["number"]), refreshed_body, token)
        # The workflow treats this marker as a successful image-stage mutation and
        # dispatches fresh CI. No branch/file commit or provider generation occurred.
        print(f"ARTICLE_IMAGE_COMMITTED id={post['id']} provider={evidence['Image Provider']} sha={current_head} recovery=evidence-refresh")
        return True

    restored_post = dict(post)
    for field in image_fields:
        if field in historical:
            restored_post[field] = historical[field]
        else:
            restored_post.pop(field, None)
    restored = [restored_post if row is post else row for row in head_posts]
    files = {
        image_path: (data, True),
        "src/data/posts.json": ((json.dumps(restored, ensure_ascii=False, indent=2) + "\n").encode(), False),
        "src/data/postSummaries.json": ((json.dumps(summaries(restored), ensure_ascii=False, indent=2) + "\n").encode(), False),
    }
    new_sha = commit_files(repo, pr, token, files, [])
    evidence = {label: exact_field(body, label) or "" for label in IMAGE_EVIDENCE_FIELDS}
    evidence["Image Article SHA-256"] = article_sha256(restored_post)
    evidence["Image Evidence Head"] = new_sha
    core.patch_pr_body(repo, int(pr["number"]), replace_image_evidence(body, evidence), token)
    print(f"ARTICLE_IMAGE_COMMITTED id={post['id']} provider={evidence['Image Provider']} sha={new_sha} recovery=same-artifact")
    return True


def prepare_image_attachment(post: dict[str, Any], candidate: core.ImageCandidate) -> tuple[dict[str, Any], str, dict[str, str]]:
    """Assemble existing worker output without a PR or repository mutation.

    The candidate must come from the trusted provider-selection path. This
    helper grants no provider, branch, PR or publication authority. The
    calling worker binds Image Evidence Head only to the actual commit.
    """
    post = dict(post)
    width, height, ext = core.validate_candidate(candidate.data)
    image_path = f"{IMAGE_PREFIX}{post['id']}.{ext}"
    public_path = f"{PUBLIC_PREFIX}{post['id']}.{ext}"
    post["image"] = public_path
    post["imageAlt"] = candidate.visual_match
    post["imageProvider"] = candidate.provider
    post["imageSourceUrl"] = candidate.source_url
    post["imageIsFallback"] = candidate.provider == "Local"
    if candidate.provider == "Pexels":
        post["imageCredit"] = "צילום דרך Pexels"
        post["imageCreditUrl"] = candidate.source_url
    else:
        post.pop("imageCredit", None)
        post.pop("imageCreditUrl", None)
    digest = hashlib.sha256(candidate.data).hexdigest()
    evidence = {
        "Image Pipeline Version": "2",
        "Image Provider": candidate.provider,
        "Image Attempt Chain": "/".join(candidate.attempts),
        "Image Generation Result": IMAGE_PROVIDER_RULES[candidate.provider][0],
        "Image Source URL": candidate.source_url,
        "Image SHA-256": digest,
        "Image Dimensions": f"{width}x{height}",
        "Image Visual Match": candidate.visual_match,
        "Image Article ID": str(post["id"]),
        "Image Article SHA-256": article_sha256(post),
    }

    return post, image_path, evidence


def ensure_image(repo: str, pr: dict[str, Any], token: str) -> bool:
    if pr.get("state") != "open" or pr.get("draft"):
        return False
    if pr.get("base", {}).get("ref") != "main":
        return False
    if (pr.get("head", {}).get("repo") or {}).get("full_name") != repo:
        raise RuntimeError("Refusing image mutation for cross-repository PR")

    base_posts = core.posts_at(repo, pr["base"]["sha"], token)
    head_posts = core.posts_at(repo, pr["head"]["sha"], token)
    base_ids = {post.get("id") for post in base_posts if isinstance(post, dict)}
    new_posts = [post for post in head_posts if isinstance(post, dict) and post.get("id") not in base_ids]
    if len(new_posts) != 1:
        return False
    post = new_posts[0]
    reused_source = local_source_already_used(post, base_posts)
    if reused_source:
        print(f"IMAGE_LOCAL_SOURCE_ALREADY_PUBLISHED id={post.get('id')}")
    if not reused_source and trusted_image_present(repo, pr, post, token):
        print(f"ARTICLE_IMAGE_PRESENT id={post.get('id')} trusted=yes")
        return False

    # A derived-file commit or a lost final body PATCH can change only the head.
    # Revalidate current article/image bytes before rebinding; never regenerate
    # verified pixels merely to update the evidence commit identity.
    if not reused_source and trusted_image_present(repo, pr, post, token, require_head=False):
        evidence = {label: exact_field(str(pr.get("body") or ""), label) or ""
                    for label in IMAGE_EVIDENCE_FIELDS}
        evidence["Image Evidence Head"] = pr["head"]["sha"]
        core.patch_pr_body(repo, int(pr["number"]), replace_image_evidence(pr.get("body") or "", evidence), token)
        print(f"ARTICLE_IMAGE_PRESENT id={post.get('id')} trusted=yes evidence_refreshed=yes")
        return False

    if not reused_source and restore_prior_trusted_image(repo, pr, post, head_posts, base_posts, token):
        return True

    if os.environ.get("KESHER_IMAGE_RECOVERY_ONLY", "").lower() == "true":
        raise RuntimeError("IMAGE_RECOVERY_PROOF_INVALID: replacement generation forbidden")

    candidate = choose_candidate(repo, post, pr["head"]["sha"], token)
    if candidate is None:
        print(f"ARTICLE_IMAGE_SKIPPED id={post.get('id')} reason=no_unique_image_available")
        return False
    prepared_post, image_path, evidence = prepare_image_attachment(post, candidate)
    if local_source_already_used(prepared_post, base_posts):
        raise RuntimeError("IMAGE_LOCAL_SOURCE_ALREADY_PUBLISHED")
    post.clear()
    post.update(prepared_post)
    evidence["Image Evidence Head"] = pr["head"]["sha"]

    # Evidence first makes a commit/body split failure self-healing: a retry can
    # overwrite stale evidence and regenerate the exact trusted image.
    new_body = replace_image_evidence(str(pr.get("body") or ""), evidence)
    core.patch_pr_body(repo, int(pr["number"]), new_body, token)

    pr_files = core.request_json(
        "GET", f"https://api.github.com/repos/{repo}/pulls/{pr['number']}/files?per_page=100", token
    )
    delete_paths = [
        str(row.get("filename"))
        for row in (pr_files if isinstance(pr_files, list) else [])
        if isinstance(row, dict)
        and row.get("status") == "added"
        and str(row.get("filename") or "").startswith(IMAGE_PREFIX)
        and str(row.get("filename")) != image_path
    ]

    posts_bytes = (json.dumps(head_posts, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    summaries_bytes = (json.dumps(summaries(head_posts), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    new_sha = commit_files(
        repo,
        pr,
        token,
        {
            image_path: (candidate.data, True),
            "src/data/posts.json": (posts_bytes, False),
            "src/data/postSummaries.json": (summaries_bytes, False),
        },
        delete_paths,
    )
    evidence["Image Evidence Head"] = new_sha
    core.patch_pr_body(repo, int(pr["number"]), replace_image_evidence(new_body, evidence), token)
    print(f"ARTICLE_IMAGE_COMMITTED id={post['id']} provider={candidate.provider} sha={new_sha}")
    return True


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: article-image-worker-v3.py OWNER/REPO PR_NUMBER", file=sys.stderr)
        return 2
    repo, number = sys.argv[1], int(sys.argv[2])
    token = os.environ["GITHUB_TOKEN"]
    pr = core.request_json("GET", f"https://api.github.com/repos/{repo}/pulls/{number}", token)
    if os.environ.get("KESHER_IMAGE_RECOVERY_ONLY", "").lower() == "true":
        expected = os.environ.get("KESHER_IMAGE_EXPECTED_HEAD", "")
        if not re.fullmatch(r"[a-f0-9]{40}", expected) or pr.get("head", {}).get("sha") != expected:
            raise RuntimeError("IMAGE_RECOVERY_HEAD_CHANGED")
    ensure_image(repo, pr, token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
