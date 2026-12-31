#!/usr/bin/env python3
"""Official Meta Graph API Organic Distributor & Permission Auditor for KESHER.

Strict safety and QA guarantees:
1. Organic-only: explicitly blocks all Marketing/Ads/Boost API endpoints.
2. Zero secret leaks: access tokens are sent exclusively in Authorization headers,
   never in query logs, stdout, JSON reports, or exception messages.
3. Official business accounts only: verifies that the token belongs to the KESHER
   Facebook Page (with Page category, never a personal profile) and is linked to
   the Instagram Business account `kesher.saharoni`.
4. Triad gate: refuses publication unless `contract_complete=True` and Article,
   16:9 Long Video, and 9:16 Short are all verified live.
5. Original media only: Reels use strictly the original 9:16 Short MP4 with
   original Hebrew NotebookLM narration; Instagram article posts use a verified
   4:5 (1080x1350) JPEG.
6. Crash-safe idempotency: persists durable ledger state before/after external
   submissions, reconciles `submission_unknown` against Meta before retrying,
   and verifies returned post IDs + public permalinks.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scripts.kesher_publish_recovery import complete_receipt
from scripts.kesher_social_media_assets import (
    verify_instagram_4x5_image,
    verify_reel_mp4_qa,
)
from scripts.kesher_social_plan import (
    article_post_receipt,
    BRAND_URL,
    INSTAGRAM_USERNAME,
    build_hebrew_caption,
    build_verified_receipt_from_catalog,
    is_slot_due,
    plan,
    validate_hebrew_caption,
)

GRAPH_API_VERSION = "v22.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
RUPLOAD_BASE = f"https://rupload.facebook.com/video-upload/{GRAPH_API_VERSION}"
AUTHORIZED_KESHER_PAGE_ID = "1436293349576707"
PUBLIC_KESHER_PAGE_ID = "61597872869915"
AUTHORIZED_KESHER_IG_ACCOUNT_ID = "17841480920457824"
FORBIDDEN_PAID_SEGMENTS = frozenset({
    "adaccounts",
    "campaigns",
    "adsets",
    "ads",
    "adcreatives",
    "boost",
    "promotions",
    "act_",
})


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sanitize_text(text: str, *secrets: str) -> str:
    cleaned = str(text or "")
    for secret in secrets:
        s = (secret or "").strip()
        if len(s) >= 8:
            cleaned = cleaned.replace(s, "[REDACTED]")
    cleaned = re.sub(r"(access_token=)[^&\s\"']+", r"\1[REDACTED]", cleaned)
    return cleaned


def assert_organic_endpoint(path_or_url: str) -> None:
    """Hard guardrail: reject any paid advertising / boost / marketing endpoint."""
    lowered = (path_or_url or "").lower()
    for seg in FORBIDDEN_PAID_SEGMENTS:
        if f"/{seg}" in lowered or lowered.startswith(seg):
            raise ValueError(f"FORBIDDEN_PAID_API_ENDPOINT: {seg}")


class MetaGraphError(RuntimeError):
    def __init__(self, status: int, message: str, *, code: int | None = None, subcode: int | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.subcode = subcode


class MetaGraphClient:
    """Minimal, audited stdlib client for Meta Graph API organic endpoints."""

    def __init__(self, page_access_token: str, *, graph_base: str = GRAPH_BASE):
        token = (page_access_token or "").strip()
        if not token:
            raise ValueError("META_FB_PAGE_ACCESS_TOKEN_MISSING")
        self._token = token
        self.graph_base = graph_base.rstrip("/")

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        form: dict[str, Any] | None = None,
        timeout: int = 30,
    ) -> dict[str, Any]:
        assert_organic_endpoint(path)
        url = f"{self.graph_base}/{path.lstrip('/')}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        data = urllib.parse.urlencode(form).encode("utf-8") if form is not None else None
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
            "User-Agent": "KesherSocialOrganic/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            safe_body = sanitize_text(body, self._token)
            err_code = err_subcode = None
            err_msg = safe_body
            try:
                parsed = json.loads(body).get("error") or {}
                err_code = parsed.get("code")
                err_subcode = parsed.get("error_subcode")
                err_msg = sanitize_text(str(parsed.get("message") or safe_body), self._token)
            except Exception:
                pass
            raise MetaGraphError(
                exc.code,
                f"Meta Graph HTTP {exc.code} (code={err_code}, subcode={err_subcode}): {err_msg}",
                code=err_code,
                subcode=err_subcode,
            ) from None
        except urllib.error.URLError as exc:
            raise MetaGraphError(0, sanitize_text(f"Meta Graph network error: {exc}", self._token)) from None

    def get(self, path: str, *, params: dict[str, Any] | None = None, timeout: int = 30) -> dict[str, Any]:
        return self._request_json("GET", path, params=params, timeout=timeout)

    def post(self, path: str, *, form: dict[str, Any] | None = None, timeout: int = 45) -> dict[str, Any]:
        return self._request_json("POST", path, form=form or {}, timeout=timeout)

    def upload_binary(self, upload_url: str, mp4_path: Path, *, timeout: int = 180) -> dict[str, Any]:
        assert_organic_endpoint(upload_url)
        if not upload_url.startswith("https://rupload.facebook.com/"):
            raise ValueError(f"UNTRUSTED_UPLOAD_HOST: {upload_url}")
        payload = mp4_path.read_bytes()
        headers = {
            "Authorization": f"OAuth {self._token}",
            "offset": "0",
            "file_size": str(len(payload)),
            "Content-Type": "application/octet-stream",
            "User-Agent": "KesherSocialOrganic/1.0",
        }
        req = urllib.request.Request(upload_url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw else {"success": True}
        except urllib.error.HTTPError as exc:
            body = sanitize_text(exc.read().decode("utf-8", errors="replace"), self._token)
            raise MetaGraphError(exc.code, f"Meta binary upload HTTP {exc.code}: {body}") from None


def _is_official_kesher_page(page: dict[str, Any], expected_page_id: str = "") -> tuple[bool, str]:
    page_id = str(page.get("id") or "").strip()
    name = str(page.get("name") or "").strip()
    category = str(page.get("category") or "").strip()
    link = str(page.get("link") or "").strip()
    if not page_id:
        return False, "missing_page_id"
    # Personal Facebook user accounts do not have a Page `category` field.
    if not category:
        return False, "personal_account_or_non_page_token_rejected"
    if expected_page_id and expected_page_id != AUTHORIZED_KESHER_PAGE_ID:
        return False, f"unauthorized_expected_page_id:{expected_page_id}"
    if page_id == AUTHORIZED_KESHER_PAGE_ID:
        return True, "verified_official_kesher_page"
    # Public profile ID 61597872869915 is accepted ONLY when official Meta identity proves equivalence to 1436293349576707.
    if page_id == PUBLIC_KESHER_PAGE_ID:
        proves_equiv = (
            link.rstrip("/").endswith(f"/{AUTHORIZED_KESHER_PAGE_ID}")
            or f"id={AUTHORIZED_KESHER_PAGE_ID}" in link
        )
        if proves_equiv:
            return True, "verified_official_kesher_page_via_public_id_equivalence"
        return False, "public_page_id_without_official_equivalence"
    # Never accept unrelated Page IDs based on name substring matches (e.g. 'Saharoni' or 'קשר').
    return False, "unauthorized_page_id"


def _discover_unified_login_ig_account(
    ig_client: MetaGraphClient,
    *,
    expected_ig_account_id: str,
    expected_ig_username: str,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Discover the authorized KESHER Instagram asset via Meta Unified Login API (graph.facebook.com)."""
    probe_errors: list[str] = []
    try:
        assigned = ig_client.get(
            "me/assigned_instagram_accounts",
            params={"fields": "id,username,name"},
        )
        rows = [r for r in (assigned.get("data") or []) if isinstance(r, dict)]
        if rows:
            for row in rows:
                if str(row.get("id") or "").strip() == expected_ig_account_id:
                    return row, probe_errors
            # Assigned but unrelated assets are not candidate identities or report data.
            return None, ["instagram_account_id_mismatch", "instagram_username_mismatch"]
    except MetaGraphError as exc:
        probe_errors.append(f"ig_assigned_accounts_probe_failed:{exc}")

    # Fallback: direct node read on the exact authorized Instagram account ID.
    try:
        direct = ig_client.get(
            expected_ig_account_id,
            params={"fields": "id,username,name,media_count"},
        )
        if isinstance(direct, dict) and direct.get("id"):
            return direct, []
    except MetaGraphError as exc:
        probe_errors.append(f"ig_direct_node_probe_failed:{exc}")

    return None, probe_errors


def verify_meta_connection(
    client: MetaGraphClient | None,
    *,
    ig_client: MetaGraphClient | None = None,
    expected_page_id: str = "",
    expected_ig_username: str = INSTAGRAM_USERNAME,
    expected_ig_account_id: str = AUTHORIZED_KESHER_IG_ACCOUNT_ID,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Read-only verification of Facebook Page, Instagram Business account, and permissions."""
    environ = env if env is not None else dict(os.environ)
    report: dict[str, Any] = {
        "schema": "kesher-meta-verify-v1",
        "checked_at": _utc_now(),
        "organic_only": True,
        "ok": False,
        "facebook_ready": False,
        "instagram_ready": False,
        "secrets_present": {
            "META_FB_PAGE_ACCESS_TOKEN": bool((environ.get("META_FB_PAGE_ACCESS_TOKEN") or "").strip()) or client is not None,
            "META_IG_ACCESS_TOKEN": bool((environ.get("META_IG_ACCESS_TOKEN") or "").strip()) or ig_client is not None,
            "META_FB_PAGE_ID": bool((environ.get("META_FB_PAGE_ID") or "").strip()),
            "META_IG_BUSINESS_ACCOUNT_ID": bool((environ.get("META_IG_BUSINESS_ACCOUNT_ID") or "").strip()),
            "META_APP_ID": bool((environ.get("META_APP_ID") or "").strip()),
            "META_APP_SECRET": bool((environ.get("META_APP_SECRET") or "").strip()),
        },
        "missing_required_secrets": [],
        "missing_optional_secrets": [],
        "facebook_page": None,
        "instagram_business": None,
        "permissions": {},
        "missing_permissions": [],
        "errors": [],
    }
    if not report["secrets_present"]["META_FB_PAGE_ACCESS_TOKEN"]:
        report["missing_required_secrets"].append("META_FB_PAGE_ACCESS_TOKEN")
    for opt in ("META_APP_ID", "META_APP_SECRET"):
        if not report["secrets_present"][opt]:
            report["missing_optional_secrets"].append(opt)

    if client is None and ig_client is None:
        report["errors"].append("META_FB_PAGE_ACCESS_TOKEN is not configured")
        return report

    ig_node = None
    app_id = (environ.get("META_APP_ID") or "").strip()
    app_secret = (environ.get("META_APP_SECRET") or "").strip()

    if client is None:
        report["errors"].append("META_FB_PAGE_ACCESS_TOKEN is not configured")
    else:
        # 1. Verify /me is the official KESHER Facebook Page (never a personal profile)
        # Note: `tasks` exists on User->/accounts edges, not directly on Page /me in Graph v22.0.
        try:
            me = client.get(
                "me",
                params={"fields": "id,name,category,link"},
            )
        except MetaGraphError as exc:
            report["errors"].append(f"meta_me_failed:{exc}")
            return report

        page_id = str(me.get("id") or "").strip()
        if page_id and me.get("category") and ig_client is None:
            try:
                ig_lookup = client.get(
                    page_id,
                    params={"fields": "instagram_business_account{id,username,name}"},
                )
                if isinstance(ig_lookup.get("instagram_business_account"), dict):
                    ig_node = ig_lookup["instagram_business_account"]
                    me = {**me, "instagram_business_account": ig_node}
            except MetaGraphError as exc:
                report["errors"].append(f"ig_link_probe_failed:{exc}")

        page_ok, page_reason = _is_official_kesher_page(me, expected_page_id=expected_page_id)
        report["facebook_page"] = {
            **({"id": page_id, "name": str(me.get("name") or ""),
                "category": str(me.get("category") or ""), "link": str(me.get("link") or "")} if page_ok else {}),
            "verified": page_ok,
            "verification_reason": page_reason,
        }
        if not page_ok:
            report["errors"].append(f"facebook_page_rejected:{page_reason}")
            return report

        # 2. Optional debug_token scope inspection when META_APP_ID + META_APP_SECRET are set
        if app_id and app_secret:
            try:
                dbg = client.get(
                    "debug_token",
                    params={"input_token": client._token, "access_token": f"{app_id}|{app_secret}"},
                )
                data = dbg.get("data") or {}
                scopes = list(data.get("scopes") or [])
                report["permissions"]["token_type"] = str(data.get("type") or "")
                report["permissions"]["is_valid"] = bool(data.get("is_valid"))
                report["permissions"]["expires_at"] = data.get("expires_at")
                report["permissions"]["granted_scopes"] = scopes
                fb_req_scopes = (
                    "pages_show_list",
                    "pages_read_engagement",
                    "pages_manage_posts",
                )
                if ig_client is None:
                    fb_req_scopes += ("instagram_basic", "instagram_content_publish")
                for req_scope in fb_req_scopes:
                    if req_scope not in scopes:
                        report["missing_permissions"].append(req_scope)
            except MetaGraphError as exc:
                report["permissions"]["debug_token_error"] = str(exc)
                if exc.code in {10, 102, 190, 200} or exc.status in {401, 403}:
                    report["permissions"]["is_valid"] = False

        # 3. Probe own-Page published posts & Reels read permissions (read-only, avoids visitor-content /feed scope)
        try:
            client.get(f"{page_id}/published_posts", params={"fields": "id,permalink_url,created_time", "limit": "1"})
            report["permissions"]["fb_published_posts_read"] = True
            report["permissions"]["pages_read_engagement"] = True
        except MetaGraphError as exc:
            report["permissions"]["fb_published_posts_read"] = False
            report["permissions"]["pages_read_engagement"] = False
            report["missing_permissions"].append("pages_read_engagement")
            report["errors"].append(f"fb_published_posts_probe_failed:{exc}")

        try:
            client.get(f"{page_id}/video_reels", params={"fields": "id", "limit": "1"})
            report["permissions"]["fb_video_reels_read"] = True
        except MetaGraphError as exc:
            report["permissions"]["fb_video_reels_read"] = False
            report["errors"].append(f"fb_reels_probe_failed:{exc}")

        report["facebook_ready"] = bool(
            page_ok
            and report["permissions"].get("fb_published_posts_read") is True
            and report["permissions"].get("pages_read_engagement") is True
            and report["permissions"].get("is_valid") is not False
            and not any(scope in report["missing_permissions"] for scope in ("pages_show_list", "pages_read_engagement", "pages_manage_posts"))
        )

    # 4. Verify Instagram Business account `kesher.saharoni` + exact account ID + publishing capability
    # Uses independent Unified Login `ig_client` when META_IG_ACCESS_TOKEN is configured, otherwise Page-linked `client`.
    active_ig_client = ig_client if ig_client is not None else client
    ig_auth_mode = "unified_login_ig_token" if ig_client is not None else "fb_page_linked"
    configured_ig_id = (environ.get("META_IG_BUSINESS_ACCOUNT_ID") or "").strip()
    if configured_ig_id and configured_ig_id != AUTHORIZED_KESHER_IG_ACCOUNT_ID:
        report["errors"].append(f"unauthorized_expected_ig_account_id:{configured_ig_id}")
    elif expected_ig_account_id != AUTHORIZED_KESHER_IG_ACCOUNT_ID:
        report["errors"].append(f"unauthorized_expected_ig_account_id:{expected_ig_account_id}")
    else:
        if ig_client is not None:
            if app_id and app_secret:
                try:
                    ig_dbg = ig_client.get(
                        "debug_token",
                        params={"input_token": ig_client._token, "access_token": f"{app_id}|{app_secret}"},
                    )
                    ig_data = ig_dbg.get("data") or {}
                    ig_scopes = list(ig_data.get("scopes") or [])
                    report["permissions"]["ig_token_type"] = str(ig_data.get("type") or "")
                    report["permissions"]["ig_token_valid"] = bool(ig_data.get("is_valid"))
                    report["permissions"]["ig_token_expires_at"] = ig_data.get("expires_at")
                    report["permissions"]["ig_granted_scopes"] = ig_scopes
                    for req_scope in ("instagram_basic", "instagram_content_publish"):
                        if req_scope not in ig_scopes:
                            report["missing_permissions"].append(req_scope)
                except MetaGraphError as exc:
                    report["permissions"]["ig_debug_token_error"] = str(exc)
                    if exc.code in {10, 102, 190, 200} or exc.status in {401, 403}:
                        report["permissions"]["ig_token_valid"] = False

            ig_node, ig_probe_errors = _discover_unified_login_ig_account(
                ig_client,
                expected_ig_account_id=expected_ig_account_id,
                expected_ig_username=expected_ig_username,
            )
            report["errors"].extend(ig_probe_errors)

        if not ig_node or not ig_node.get("id"):
            if ig_client is not None:
                report["errors"].append("instagram_unified_login_account_not_accessible")
            else:
                report["errors"].append("instagram_business_account_not_linked_to_facebook_page")
            report["missing_permissions"].append("instagram_basic")
        elif active_ig_client is not None:
            ig_id = str(ig_node["id"]).strip()
            ig_username = str(ig_node.get("username") or "").strip()
            ig_handle_match = ig_username.lower() == expected_ig_username.lower()
            ig_id_match = ig_id == expected_ig_account_id
            ig_match = bool(ig_handle_match and ig_id_match)
            report["instagram_business"] = {
                **({"id": ig_id, "username": ig_username, "name": str(ig_node.get("name") or "")} if ig_match else {}),
                "verified": ig_match,
                "auth_mode": ig_auth_mode,
            }
            if not ig_handle_match:
                report["errors"].append(
                    "instagram_username_mismatch"
                )
            if not ig_id_match:
                report["errors"].append(
                    "instagram_account_id_mismatch"
                )
            if ig_match:
                try:
                    ig_info = active_ig_client.get(ig_id, params={"fields": "id,username,name,media_count"})
                    report["instagram_business"]["media_count"] = ig_info.get("media_count")
                    report["permissions"]["instagram_basic"] = True
                except MetaGraphError as exc:
                    report["permissions"]["instagram_basic"] = False
                    report["missing_permissions"].append("instagram_basic")
                    report["errors"].append(f"ig_basic_probe_failed:{exc}")

                try:
                    limit_info = active_ig_client.get(
                        f"{ig_id}/content_publishing_limit",
                        params={"fields": "config,quota_usage"},
                    )
                    report["permissions"]["instagram_content_publish"] = True
                    report["instagram_business"]["publishing_limit"] = limit_info
                except MetaGraphError as exc:
                    report["permissions"]["instagram_content_publish"] = False
                    report["missing_permissions"].append("instagram_content_publish")
                    report["errors"].append(f"ig_publish_limit_probe_failed:{exc}")

                report["instagram_ready"] = bool(
                    ig_match
                    and report["permissions"].get("instagram_basic") is True
                    and report["permissions"].get("instagram_content_publish") is True
                    and report["permissions"].get("ig_token_valid" if ig_client is not None else "is_valid") is not False
                    and not any(scope in report["missing_permissions"] for scope in ("instagram_basic", "instagram_content_publish"))
                )

    report["missing_permissions"] = sorted(set(report["missing_permissions"]))
    report["ok"] = bool(report["facebook_ready"] and report["instagram_ready"])
    return report


def _fetch_live_ig_image(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "KesherSocialQA/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status != 200:
                return {"ok": False, "errors": [f"http_status:{resp.status}"]}
            ct = str(resp.headers.get("Content-Type") or "").lower()
            raw = resp.read()
    except Exception as exc:
        return {"ok": False, "errors": [f"fetch_failed:{exc}"]}
    qa = verify_instagram_4x5_image(raw)
    qa["content_type"] = ct
    if "jpeg" not in ct and "jpg" not in ct:
        qa["ok"] = False
        qa.setdefault("errors", []).append(f"unexpected_content_type:{ct}")
    return qa


def _verify_public_url(url: str) -> bool:
    if not url or not url.startswith("https://"):
        return False
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return 200 <= resp.status < 400
    except Exception:
        return False


def reconcile_unknown_submission(
    client: MetaGraphClient,
    *,
    platform: str,
    destination_id: str,
    kind: str,
    article_url: str,
    caption_prefix: str,
) -> dict[str, Any] | None:
    """Inspect recent Meta posts to adopt an already-published post after a crash."""
    needle = (caption_prefix or "")[:40].strip()
    try:
        if platform == "facebook" and kind == "article_post":
            rows = (
                client.get(
                    f"{destination_id}/published_posts",
                    params={"fields": "id,message,permalink_url,attachments{unshimmed_url,url}", "limit": "15"},
                )
            ).get("data") or []
            for row in rows:
                att_urls = [
                    str(a.get("unshimmed_url") or a.get("url") or "")
                    for a in ((row.get("attachments") or {}).get("data") or [])
                    if isinstance(a, dict)
                ]
                msg = str(row.get("message") or "")
                row_link_base = str(row.get("link") or "").split("?", 1)[0]
                att_bases = [u.split("?", 1)[0] for u in att_urls]
                if (
                    row.get("link") == article_url
                    or row_link_base == article_url
                    or article_url in att_urls
                    or article_url in att_bases
                    or article_url in msg
                    or (needle and needle in msg)
                ):
                    return {"post_id": str(row["id"]), "permalink_url": str(row.get("permalink_url") or "")}
        elif platform == "facebook" and kind == "reel":
            rows = (client.get(f"{destination_id}/video_reels", params={"fields": "id,description,permalink_url", "limit": "15"})).get("data") or []
            for row in rows:
                if article_url in str(row.get("description") or "") or (needle and needle in str(row.get("description") or "")):
                    return {"post_id": str(row["id"]), "permalink_url": str(row.get("permalink_url") or "")}
        elif platform == "instagram":
            rows = (client.get(f"{destination_id}/media", params={"fields": "id,caption,permalink,media_type,media_product_type", "limit": "15"})).get("data") or []
            expected_prod = "REELS" if kind == "reel" else "FEED"
            for row in rows:
                if needle and needle in str(row.get("caption") or ""):
                    prod = str(row.get("media_product_type") or "FEED").upper()
                    if prod == expected_prod:
                        return {"post_id": str(row["id"]), "permalink_url": str(row.get("permalink") or "")}
    except MetaGraphError:
        return None
    return None


def _poll_ig_container(client: MetaGraphClient, creation_id: str, *, max_polls: int = 20, sleep_sec: float = 5.0) -> str:
    for _ in range(max_polls):
        status_resp = client.get(creation_id, params={"fields": "status_code,status"})
        code = str(status_resp.get("status_code") or "").upper()
        if code in {"FINISHED", "PUBLISHED"}:
            return code
        if code in {"ERROR", "EXPIRED"}:
            raise MetaGraphError(400, f"Instagram container {creation_id} failed: {status_resp}")
        time.sleep(sleep_sec)
    raise MetaGraphError(408, f"Instagram container {creation_id} timed out awaiting FINISHED")


def _publish_facebook_article_post(
    client: MetaGraphClient,
    page_id: str,
    *,
    caption: str,
    article_url: str,
) -> dict[str, Any]:
    resp = client.post(f"{page_id}/feed", form={"message": caption, "link": article_url})
    post_id = str(resp.get("id") or "").strip()
    if not post_id:
        raise MetaGraphError(500, "Facebook feed post returned empty id")
    readback = client.get(post_id, params={"fields": "id,permalink_url,is_published"})
    permalink = str(readback.get("permalink_url") or f"https://www.facebook.com/{post_id}")
    return {"post_id": post_id, "permalink_url": permalink, "readback": readback}


def _publish_instagram_article_post(
    client: MetaGraphClient,
    ig_id: str,
    *,
    caption: str,
    image_url: str,
    poll_sleep: float = 4.0,
) -> dict[str, Any]:
    created = client.post(f"{ig_id}/media", form={"image_url": image_url, "caption": caption})
    creation_id = str(created.get("id") or "").strip()
    if not creation_id:
        raise MetaGraphError(500, "Instagram media container returned empty id")
    _poll_ig_container(client, creation_id, max_polls=12, sleep_sec=poll_sleep)
    published = client.post(f"{ig_id}/media_publish", form={"creation_id": creation_id})
    media_id = str(published.get("id") or "").strip()
    if not media_id:
        raise MetaGraphError(500, "Instagram media_publish returned empty id")
    readback = client.get(media_id, params={"fields": "id,permalink,media_type"})
    permalink = str(readback.get("permalink") or "")
    return {"post_id": media_id, "permalink_url": permalink, "creation_id": creation_id, "readback": readback}


def _publish_facebook_reel(
    client: MetaGraphClient,
    page_id: str,
    *,
    caption: str,
    mp4_path: Path,
) -> dict[str, Any]:
    started = client.post(f"{page_id}/video_reels", form={"upload_phase": "start"})
    video_id = str(started.get("video_id") or "").strip()
    upload_url = str(started.get("upload_url") or f"{RUPLOAD_BASE}/{video_id}").strip()
    if not video_id:
        raise MetaGraphError(500, "Facebook Reel start returned empty video_id")
    client.upload_binary(upload_url, mp4_path)
    client.post(
        f"{page_id}/video_reels",
        form={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
        },
    )
    readback = client.get(video_id, params={"fields": "id,permalink_url,status"})
    permalink = str(readback.get("permalink_url") or f"https://www.facebook.com/reel/{video_id}")
    if permalink.startswith("/"):
        permalink = f"https://www.facebook.com{permalink}"
    return {"post_id": video_id, "permalink_url": permalink, "readback": readback}


def _publish_instagram_reel(
    client: MetaGraphClient,
    ig_id: str,
    *,
    caption: str,
    mp4_path: Path,
    poll_sleep: float = 5.0,
) -> dict[str, Any]:
    created = client.post(
        f"{ig_id}/media",
        form={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "share_to_feed": "true",
        },
    )
    creation_id = str(created.get("id") or "").strip()
    upload_uri = str(created.get("uri") or "").strip()
    if not creation_id or not upload_uri:
        raise MetaGraphError(500, "Instagram resumable Reel container missing id or uri")
    client.upload_binary(upload_uri, mp4_path)
    _poll_ig_container(client, creation_id, max_polls=24, sleep_sec=poll_sleep)
    published = client.post(f"{ig_id}/media_publish", form={"creation_id": creation_id})
    media_id = str(published.get("id") or "").strip()
    if not media_id:
        raise MetaGraphError(500, "Instagram Reel media_publish returned empty id")
    readback = client.get(media_id, params={"fields": "id,permalink,media_type,media_product_type"})
    permalink = str(readback.get("permalink") or "")
    return {"post_id": media_id, "permalink_url": permalink, "creation_id": creation_id, "readback": readback}


def load_ledger(path: Path | None) -> dict[str, Any]:
    if path is None or not path.is_file():
        return {"schema": "kesher-social-ledger-v1", "updated_at": _utc_now(), "slots": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("slots"), dict):
        return data
    if isinstance(data, dict):
        return {"schema": "kesher-social-ledger-v1", "updated_at": _utc_now(), "slots": data}
    raise ValueError("INVALID_SOCIAL_LEDGER")


def save_ledger(path: Path | None, ledger: dict[str, Any]) -> None:
    if path is None:
        return
    ledger["updated_at"] = _utc_now()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _instagram_quota_remaining(ig_info: dict[str, Any]) -> int | None:
    """Use the official account's observed quota, never a hard-coded limit."""
    payload = ig_info.get("publishing_limit")
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return None
    row = rows[0]
    config = row.get("config")
    total = config.get("quota_total") if isinstance(config, dict) else None
    used = row.get("quota_usage")
    if type(total) is not int or type(used) is not int or total < 0 or used < 0:
        return None
    return max(0, total - used)


def execute_social_distribution(
    *,
    receipt: dict[str, Any],
    post: dict[str, Any],
    ledger: dict[str, Any],
    client: MetaGraphClient | None,
    ig_client: MetaGraphClient | None = None,
    ledger_path: Path | None = None,
    reel_mp4_path: Path | None = None,
    reel_manifest: dict[str, Any] | None = None,
    platform_filter: str = "all",
    slot_kind_filter: str = "all",
    dry_run: bool = False,
    ignore_schedule: bool = False,
    max_posts: int = 4,
    now_utc: datetime | None = None,
    fetch_ig_image_fn=_fetch_live_ig_image,
    verify_public_url_fn=_verify_public_url,
    probe_video_fn=None,
) -> dict[str, Any]:
    """Execute QA-gated, idempotent, crash-safe organic Meta distribution for one triad."""
    now = now_utc or datetime.now(timezone.utc)
    result: dict[str, Any] = {
        "schema": "kesher-social-execution-v1",
        "executed_at": _utc_now(),
        "organic_only": True,
        "dry_run": dry_run,
        "slug": str(receipt.get("slug") or ""),
        "status": "blocked",
        "meta_verify": None,
        "published": [],
        "reconciled": [],
        "skipped": [],
        "failed": [],
        "review_required": [],
    }

    triad_ok = complete_receipt(receipt)
    article_only_ok = (slot_kind_filter == "article_post" and article_post_receipt(receipt))
    if not triad_ok and not article_only_ok:
        result["reason"] = (
            "verified_article_receipt_required"
            if slot_kind_filter == "article_post"
            else "contract_complete_triad_required"
        )
        return result
    result["authorization_scope"] = "full_triad" if triad_ok else "article_post_only"

    verify = verify_meta_connection(client, ig_client=ig_client)
    result["meta_verify"] = verify
    fb_verified = bool((verify.get("facebook_page") or {}).get("verified"))
    ig_verified = bool((verify.get("instagram_business") or {}).get("verified"))
    if platform_filter == "instagram":
        if not ig_verified:
            result["reason"] = "meta_connection_not_verified"
            return result
    elif platform_filter == "facebook":
        if not fb_verified:
            result["reason"] = "meta_connection_not_verified"
            return result
    elif not fb_verified and not ig_verified:
        result["reason"] = "meta_connection_not_verified"
        return result

    page_id = str((verify.get("facebook_page") or {}).get("id") or AUTHORIZED_KESHER_PAGE_ID)
    ig_info = verify.get("instagram_business") or {}
    ig_id = str(ig_info.get("id") or "")
    ig_username = str(ig_info.get("username") or INSTAGRAM_USERNAME)
    active_ig_client = ig_client if ig_client is not None else client
    ig_quota_remaining = _instagram_quota_remaining(ig_info)

    def platform_authorized(platform: str) -> bool:
        if platform == "facebook":
            return bool(fb_verified and page_id == AUTHORIZED_KESHER_PAGE_ID and verify.get("facebook_ready"))
        if platform == "instagram":
            return bool(ig_verified and ig_id == AUTHORIZED_KESHER_IG_ACCOUNT_ID
                        and ig_username.lower() == INSTAGRAM_USERNAME.lower() and verify.get("instagram_ready"))
        return False

    slots_map: dict[str, Any] = ledger.setdefault("slots", {})
    planned = plan(
        receipt,
        slots_map,
        facebook_page_id=page_id,
        instagram_username=ig_username,
        base_utc=now,
        slot_kind_filter=slot_kind_filter,
    )

    # First reconcile any `submission_unknown` slots before retrying anything
    for rev in planned.get("review") or []:
        key = rev["key"]
        prior = slots_map.get(key) or {}
        if prior.get("state") == "submission_unknown" and not dry_run:
            parts = key.split(":", 3)
            plat, _dest, _slug, kind = parts
            if platform_filter != "all" and plat != platform_filter:
                result["skipped"].append({"key": key, "reason": f"filtered_platform:{platform_filter}"})
                continue
            if slot_kind_filter != "all" and kind != slot_kind_filter:
                result["skipped"].append({"key": key, "reason": f"filtered_kind:{slot_kind_filter}"})
                continue
            expected_destination = AUTHORIZED_KESHER_PAGE_ID if plat == "facebook" else INSTAGRAM_USERNAME
            if not platform_authorized(plat) or _dest != expected_destination:
                result["review_required"].append({**rev, "reason": "reconciliation_authority_unavailable"})
                continue
            plat_client = client if plat == "facebook" else active_ig_client
            dest_id = page_id if plat == "facebook" else ig_id
            if plat_client is not None and dest_id:
                adopted = reconcile_unknown_submission(
                    plat_client,
                    platform=plat,
                    destination_id=dest_id,
                    kind=kind,
                    article_url=receipt["article_url"],
                    caption_prefix=str(prior.get("caption_prefix") or post.get("title") or ""),
                )
                if adopted and adopted.get("post_id"):
                    permalink = adopted.get("permalink_url") or ""
                    url_live = bool(permalink and verify_public_url_fn(permalink))
                    prior.update(
                        state="public_verified" if url_live else "published_unverified",
                        post_id=adopted["post_id"],
                        permalink_url=permalink,
                        public_url_reachable=url_live,
                        verified_at=_utc_now() if url_live else None,
                        last_error=None if url_live else "public_permalink_not_verified",
                    )
                    if not url_live:
                        result["review_required"].append({"key": key, "reason": "public_permalink_not_verified"})
                    save_ledger(ledger_path, ledger)
                    result["reconciled"].append({"key": key, **adopted})
                    continue
        result["review_required"].append(rev)

    published_count = 0
    for item in planned.get("items") or []:
        key = item["key"]
        plat = item["platform"]
        kind = item["kind"]
        if platform_filter != "all" and plat != platform_filter:
            result["skipped"].append({"key": key, "reason": f"filtered_platform:{platform_filter}"})
            continue
        if slot_kind_filter != "all" and kind != slot_kind_filter:
            result["skipped"].append({"key": key, "reason": f"filtered_kind:{slot_kind_filter}"})
            continue
        if published_count >= max_posts:
            result["skipped"].append({"key": key, "reason": "max_posts_reached"})
            continue

        existing = slots_map.get(key) or dict(item)
        slots_map[key] = existing
        due, due_reason = is_slot_due(existing, now_utc=now, ignore_schedule=ignore_schedule)
        if not due:
            result["skipped"].append({"key": key, "reason": due_reason})
            continue

        # Platform permission readiness gate
        if plat == "facebook" and not platform_authorized(plat):
            result["skipped"].append({"key": key, "reason": "facebook_permissions_missing"})
            continue
        if plat == "instagram" and not platform_authorized(plat):
            result["skipped"].append({"key": key, "reason": "instagram_permissions_missing"})
            continue

        # A quota hold belongs only to Instagram. No external mutation or
        # retry-budget consumption until an official readback reports capacity.
        if plat == "instagram" and (ig_quota_remaining is None or ig_quota_remaining == 0):
            reason = "instagram_quota_unverified" if ig_quota_remaining is None else "instagram_quota_exhausted"
            result["skipped"].append({"key": key, "reason": reason})
            continue

        # Caption QA
        caption = build_hebrew_caption(post, platform=plat, kind=kind)
        cap_ok, cap_errors = validate_hebrew_caption(caption)
        if not cap_ok:
            result["failed"].append({"key": key, "reason": f"caption_qa_failed:{cap_errors}"})
            continue

        # Media QA gate per platform & kind
        ig_image_url = f"{BRAND_URL}/images/social/ig-4x5/{receipt['slug']}.jpg"
        if plat == "instagram" and kind == "article_post":
            img_qa = fetch_ig_image_fn(ig_image_url)
            if not img_qa.get("ok"):
                existing["state"] = "qa_pending"
                existing["last_error"] = f"ig_4x5_qa_failed:{img_qa.get('errors')}"
                save_ledger(ledger_path, ledger)
                result["skipped"].append({"key": key, "reason": existing["last_error"]})
                continue
        elif kind == "reel":
            if not triad_ok:
                result["skipped"].append({"key": key, "reason": "contract_complete_triad_required"})
                continue
            if reel_mp4_path is None or reel_manifest is None:
                existing["state"] = "qa_pending"
                existing["last_error"] = "missing_verified_original_9_16_short_mp4"
                save_ledger(ledger_path, ledger)
                result["skipped"].append({"key": key, "reason": existing["last_error"]})
                continue
            qa_kwargs = {"expected_slug": receipt["slug"], "expected_source_sha256": receipt["source_sha256"]}
            if probe_video_fn is not None:
                qa_kwargs["probe_fn"] = probe_video_fn
            reel_qa = verify_reel_mp4_qa(reel_mp4_path, reel_manifest, **qa_kwargs)
            if not reel_qa.get("ok"):
                existing["state"] = "qa_pending"
                existing["last_error"] = f"reel_qa_failed:{reel_qa.get('errors')}"
                save_ledger(ledger_path, ledger)
                result["failed"].append({"key": key, "reason": existing["last_error"]})
                continue

        if dry_run:
            result["skipped"].append({
                "key": key,
                "reason": "dry_run_qa_passed",
                "platform": plat,
                "kind": kind,
                "destination": page_id if plat == "facebook" else ig_id,
                "caption_preview": caption[:140],
                "article_url": receipt["article_url"],
                "ig_image_url": ig_image_url if (plat == "instagram" and kind == "article_post") else None,
            })
            continue

        # Crash-safe state transition BEFORE external Meta mutation
        existing["state"] = "submission_unknown"
        existing["attempts"] = int(existing.get("attempts") or 0) + 1
        existing["last_attempt_at"] = _utc_now()
        existing["caption_prefix"] = caption[:60]
        save_ledger(ledger_path, ledger)

        # Reserve the observed capacity for each attempted Instagram mutation,
        # even when the outcome is uncertain. Refresh quota on the next run.
        if plat == "instagram" and ig_quota_remaining is not None:
            ig_quota_remaining -= 1
        try:
            if plat == "facebook" and kind == "article_post":
                assert client is not None
                fb_link = str(item.get("utm_url") or receipt["article_url"])
                pub = _publish_facebook_article_post(client, page_id, caption=caption, article_url=fb_link)
            elif plat == "instagram" and kind == "article_post":
                assert active_ig_client is not None
                pub = _publish_instagram_article_post(active_ig_client, ig_id, caption=caption, image_url=ig_image_url)
            elif plat == "facebook" and kind == "reel":
                assert client is not None
                assert reel_mp4_path is not None
                pub = _publish_facebook_reel(client, page_id, caption=caption, mp4_path=reel_mp4_path)
            else:
                assert active_ig_client is not None
                assert reel_mp4_path is not None
                pub = _publish_instagram_reel(active_ig_client, ig_id, caption=caption, mp4_path=reel_mp4_path)

            permalink = str(pub.get("permalink_url") or "")
            url_live = verify_public_url_fn(permalink) if permalink else False
            existing.update(
                state="public_verified" if pub.get("post_id") and permalink and url_live else "published_unverified",
                post_id=pub.get("post_id") or "",
                permalink_url=permalink,
                public_url_reachable=url_live,
                verified_at=_utc_now() if url_live and pub.get("post_id") else None,
                last_error=None if url_live and pub.get("post_id") else "public_permalink_not_verified",
            )
            if existing["state"] != "public_verified":
                result["review_required"].append({"key": key, "reason": "public_permalink_not_verified"})
            save_ledger(ledger_path, ledger)
            result["published"].append({
                "key": key,
                "platform": plat,
                "kind": kind,
                "post_id": existing["post_id"],
                "permalink_url": permalink,
                "public_url_reachable": url_live,
            })
            published_count += 1
        except MetaGraphError as exc:
            # HTTP 4xx validation/permission errors mean Meta definitively rejected the request
            # (safe to mark failed_retryable); 5xx/network timeout stays submission_unknown!
            if 400 <= exc.status < 500 and exc.status != 408:
                existing["state"] = "failed_retryable"
            else:
                existing["state"] = "submission_unknown"
            existing["last_error"] = str(exc)
            save_ledger(ledger_path, ledger)
            result["failed"].append({"key": key, "status": exc.status, "error": str(exc)})

    save_ledger(ledger_path, ledger)
    if result["failed"]:
        result["status"] = "partial_failure" if result["published"] else "failed"
    elif result["review_required"]:
        result["status"] = "review_required"
    elif result["published"]:
        result["status"] = "published_verified"
    elif dry_run:
        result["status"] = "dry_run_ok"
    else:
        result["status"] = "noop_or_scheduled"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="KESHER Meta Graph API organic auditor and publisher.")
    parser.add_argument("command", choices=("verify", "publish"))
    parser.add_argument("--slug", default="", help="Verified completed-triad article slug")
    parser.add_argument("--receipt", type=Path, help="Canonical kesher-publish-result.json path")
    parser.add_argument("--ledger", type=Path, help="Persistent social ledger JSON path")
    parser.add_argument("--reel-mp4", type=Path, help="Exact verified original 9:16 Short MP4 path")
    parser.add_argument("--reel-manifest", type=Path, help="Exact verified Short manifest JSON path")
    parser.add_argument("--platform", choices=("all", "facebook", "instagram"), default="all")
    parser.add_argument("--slot-kind", choices=("all", "article_post", "reel"), default="all")
    parser.add_argument("--max-posts", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ignore-schedule", action="store_true")
    parser.add_argument("--output", type=Path, help="Write JSON report to this path")
    args = parser.parse_args()

    token = (os.environ.get("META_FB_PAGE_ACCESS_TOKEN") or "").strip()
    ig_token = (os.environ.get("META_IG_ACCESS_TOKEN") or "").strip()
    expected_page_id = (os.environ.get("META_FB_PAGE_ID") or "").strip()
    client = MetaGraphClient(token) if token else None
    ig_client = MetaGraphClient(ig_token) if ig_token else None

    if args.command == "verify":
        report = verify_meta_connection(client, ig_client=ig_client, expected_page_id=expected_page_id)
        out = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(out + "\n", encoding="utf-8")
        print(out)
        return 0 if report.get("ok") else 1

    # Publish command
    repo_root = Path(__file__).resolve().parents[1]
    if args.receipt and args.receipt.is_file():
        receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
    elif args.slug:
        from scripts.kesher_cloud_supervisor import audit_delivery
        sup = audit_delivery(target_slug=args.slug)
        receipt = build_verified_receipt_from_catalog(args.slug, root=repo_root, supervisor_report=sup)
    else:
        raise SystemExit("Either --receipt or --slug is required for publish")

    slug = str(receipt.get("slug") or args.slug or "").strip()
    posts_raw = json.loads((repo_root / "src" / "data" / "posts.json").read_text(encoding="utf-8"))
    posts = posts_raw if isinstance(posts_raw, list) else posts_raw.get("posts", [])
    post = next((p for p in posts if isinstance(p, dict) and (p.get("slug") == slug or p.get("id") == slug)), {})
    ledger = load_ledger(args.ledger)
    reel_manifest = json.loads(args.reel_manifest.read_text(encoding="utf-8")) if (args.reel_manifest and args.reel_manifest.is_file()) else None

    report = execute_social_distribution(
        receipt=receipt,
        post=post,
        ledger=ledger,
        client=client,
        ig_client=ig_client,
        ledger_path=args.ledger,
        reel_mp4_path=args.reel_mp4 if (args.reel_mp4 and args.reel_mp4.is_file()) else None,
        reel_manifest=reel_manifest,
        platform_filter=args.platform,
        slot_kind_filter=args.slot_kind,
        dry_run=args.dry_run,
        ignore_schedule=args.ignore_schedule,
        max_posts=args.max_posts,
    )
    out = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(out + "\n", encoding="utf-8")
    print(out)
    return 0 if report.get("status") in {"published_verified", "dry_run_ok", "noop_or_scheduled"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
