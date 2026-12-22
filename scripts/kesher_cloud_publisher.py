#!/usr/bin/env python3
"""Kesher Cloud Publisher — Authoritative Remote Publishing Orchestrator for ChatGPT.

Provides a unified, secure cloud entrypoint for autonomous publishing:
- Actions: 'daily', 'run_now', 'resume', 'audit', 'repair'
- Can be invoked directly via GitHub Actions (kesher-publish-request.yml) or CLI.
- No dependency on Antigravity, local terminal, or local machine.
- Fully auditable by kesher_cloud_supervisor.py with Schema 6 safety gates.
- Exact workflow run identification by dispatch timestamp and event type.
- Strict conclusion verification at each pipeline stage (deploy, video, short).
- Cryptographic provenance binding (derive_content_sha256, target_content_sha256).
- Multi-article same-day support without false duplicate collisions.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
POSTS_FILE = ROOT / "src" / "data" / "posts.json"
RECENT_POSTS_FILE = ROOT / "src" / "data" / "postsRecent.json"
ARTICLE_VIDEOS_FILE = ROOT / "src" / "data" / "articleVideos.json"
RESULT_FILE = ROOT / "kesher-publish-result.json"

DEFAULT_REPO = "yanivsa/kesher-website"
# The owner held this extra candidate out of the original release scope.
# It may cease to block the daily scheduler only after all eleven exact triads
# are publicly verified; a changed or ready PR must fail closed.
HELD_EXTRA_PR = 1552
HELD_EXTRA_HEAD = "bfc42f6f0c12ea19fa4a0216d8b3d56666808221"
HELD_EXTRA_BRANCH = "content/kesher-ai-homework-independent-learning-61e071c473c5"
ORIGINAL_BACKLOG_SOURCES = (
    ('2026-11-29', 'marital-satisfaction-choosing-your-partner', '20b362cc045b2908cc292251fbacb7f3f50d5734477eac1ca5e005465254f539'),
    ('2026-11-29', 'parenting-clothing-boundaries-by-age', '6b76ea995981a0f761952b8401a5a3b31f72b636e5bebb7e2cb0d0e9433ff98b'),
    ('2026-11-28', 'gta-6-parental-boundaries', 'b3ace818c70baf041f6416ada949b8eb429cda0fdb6178c1446d1158b1f06577'),
    ('2026-11-28', 'children-curiosity-learning-through-discovery', 'b752ef07a547d805a2d56ffee772e54f17eaaf74b396563de4ad1b96ea161472'),
    ('2026-11-26', 'returning-to-routine-after-infidelity', '819e2e9860a09c124e5d8b636909d1eef17214a68dbf3bda604be5ee80c57b2f'),
    ('2026-11-26', 'adhd-homework-after-divorce', 'e905444116d072b3d52f877a7970bc5f6c925c10992f4d36a7b41b7097b05230'),
    ('2026-11-26', 'parenting-perfectionism-social-media-pressure', 'e5aa077fdc8f03cb5069b46c246881363155304f7d8c23a965c499ab3c6c0c5e'),
    ('2026-11-26', 'parents-phone-distraction-child-connection', '4a04bf10b84868cac315937e4c863a35b0faca069af18947c0e8a535fc85e7f6'),
    ('2026-11-29', 'black-friday-kids-shopping-boundaries', '259de36a46a2edfad3594e822275cea221b9e8581ed9a061d9b7024d067825d3'),
    ('2026-11-23', 'child-photo-consent-sharenting-family-privacy', 'e2319dabc2c2616b5febecf0143525afc9372dce31381dc1038f301d6e84c792'),
    ('2026-11-30', 'family-gathering-conflict-children', 'd32dc4ff9228c6ce1c9e3c8d1293bc6cb0778fb2011edc90c8b7cbb0507f5c56'),
)


def israel_date_now() -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Asia/Jerusalem")).date().isoformat()
    except Exception:
        return date.today().isoformat()


class NoAuthRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent forwarding GitHub Authorization header to external pre-signed artifact URLs on redirect."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req and ("blob.core.windows.net" in newurl or "githubusercontent.com" in newurl or "api.github.com" not in newurl):
            new_req.headers.pop("Authorization", None)
            new_req.headers.pop("authorization", None)
        return new_req


class GitHubActionsClient:
    """Bounded, authenticated GitHub REST client for dispatching and polling workflows."""

    def __init__(self, token: str, repo: str = DEFAULT_REPO):
        self.token = token.strip()
        self.repo = repo.strip()
        self.base_url = f"https://api.github.com/repos/{self.repo}"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "KesherCloudPublisher/2.0",
        }

    def dispatch(self, workflow_name: str, inputs: dict[str, Any] | None = None, ref: str = "main") -> bool:
        url = f"{self.base_url}/actions/workflows/{workflow_name}/dispatches"
        payload = {"ref": ref, "inputs": inputs or {}}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status in (204, 201, 200)
        except urllib.error.HTTPError as exc:
            err_msg = exc.read().decode("utf-8", errors="replace")
            print(f"ERROR: dispatch to {workflow_name} failed ({exc.code}): {err_msg}", file=sys.stderr)
            raise

    def pending_cloud_candidate_numbers(self) -> list[int]:
        """Conservatively identify the existing main-bound cloud article backlog."""
        url = f"{self.base_url}/pulls?state=open&base=main&per_page=100"
        request = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(request, timeout=30) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        if not isinstance(rows, list) or len(rows) >= 100:
            raise RuntimeError("CLOUD_ARTICLE_PR_SEARCH_INCOMPLETE")
        pending, seen = [], set()
        for row in rows:
            if not isinstance(row, dict):
                raise RuntimeError("CLOUD_ARTICLE_PR_SEARCH_INVALID")
            head, base = row.get("head"), row.get("base")
            if (not isinstance(head, dict) or not isinstance(base, dict)
                    or not isinstance(head.get("ref"), str) or base.get("ref") != "main"
                    or row.get("state") != "open" or type(row.get("number")) is not int
                    or row["number"] <= 0 or row["number"] in seen
                    or not isinstance(base.get("repo"), dict)
                    or not isinstance(base["repo"].get("full_name"), str)
                    or base["repo"]["full_name"].casefold() != self.repo.casefold()
                    or "repo" not in head):
                raise RuntimeError("CLOUD_ARTICLE_PR_SEARCH_INVALID")
            seen.add(row["number"])
            # Deleted forks and external contributors are not our staging queue.
            if head["repo"] is None:
                continue
            if (not isinstance(head["repo"], dict)
                    or not isinstance(head["repo"].get("full_name"), str)):
                raise RuntimeError("CLOUD_ARTICLE_PR_SEARCH_INVALID")
            if (head["repo"]["full_name"].casefold() == self.repo.casefold()
                    and head["ref"].startswith("content/kesher-")):
                pending.append(row["number"])
        return sorted(pending)

    def prior_occupied_candidate_is_exact(self, number: int, slot: str, posts: list[dict]) -> bool:
        """Read-only proof for staging today's editorial candidate; never admit an old PR."""
        if self.repo != DEFAULT_REPO or number == HELD_EXTRA_PR:
            return False
        req = urllib.request.Request(f"{self.base_url}/pulls/{number}", headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            pr = json.loads(resp.read().decode("utf-8"))
        if not isinstance(pr, dict) or pr.get("number") != number or pr.get("state") != "open" or pr.get("merged") is not False:
            return False
        head, base = pr.get("head") or {}, pr.get("base") or {}
        if (base.get("ref") != "main" or (base.get("repo") or {}).get("full_name") != self.repo
                or (head.get("repo") or {}).get("full_name") != self.repo
                or not re.fullmatch(r"[0-9a-f]{40}", str(head.get("sha") or ""))):
            return False
        body = str(pr.get("body") or "")
        def one(label):
            values = re.findall(rf"(?m)^{label}:\s*`([^`]+)`", body)
            return values[0] if len(values) == 1 else ""
        old_slot = one(r"(?:Publication slot|Daily slot)")
        slug = one(r"(?:Source slug|Canonical article slug)")
        source_sha = one("NotebookLM source SHA256")
        try:
            if date.fromisoformat(old_slot).isoformat() != old_slot or date.fromisoformat(old_slot) >= date.fromisoformat(slot):
                return False
        except ValueError:
            return False
        if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
                or not re.fullmatch(r"[0-9a-f]{64}", source_sha)
                or head.get("ref") != f"content/kesher-{slug}-{source_sha[:12]}"):
            return False
        if any((p.get("slug") or p.get("id")) == slug for p in posts):
            return False
        if not any(p.get("date") == old_slot and (p.get("slug") or p.get("id")) for p in posts):
            return False
        audit = recover_candidate(old_slot, self, slug, source_sha, explicit_adoption_only=True)
        return (audit.get("status") == "candidate_pr_pending_ci_and_authority"
                and audit.get("pr_number") == number and audit.get("pr_head_sha") == head["sha"]
                and audit.get("source_sha256") == source_sha
                and self.pending_cloud_candidate_numbers() == [number])

    def held_extra_candidate_is_exact(self) -> bool:
        """Observe the preserved draft; never change or adopt it."""
        req = urllib.request.Request(f"{self.base_url}/pulls/{HELD_EXTRA_PR}", headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            row = json.loads(resp.read().decode("utf-8"))
        if not isinstance(row, dict) or not isinstance(row.get("head"), dict) or not isinstance(row.get("base"), dict):
            return False
        head, base = row["head"], row["base"]
        return (self.repo == DEFAULT_REPO and row.get("number") == HELD_EXTRA_PR
                and row.get("state") == "open" and row.get("draft") is True
                and row.get("merged") is False and head.get("sha") == HELD_EXTRA_HEAD
                and head.get("ref") == HELD_EXTRA_BRANCH and base.get("ref") == "main"
                and (head.get("repo") or {}).get("full_name") == DEFAULT_REPO
                and (base.get("repo") or {}).get("full_name") == DEFAULT_REPO)

    def lookup_cloud_candidate(self, slug: str, expected_branch: str, *, allow_stale_branch: bool = False) -> dict[str, Any] | None:
        """Read back exact open candidates before creating another PR."""
        url = f"{self.base_url}/pulls?state=open&per_page=100"
        request = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(request, timeout=30) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
        # A truncated search cannot prove that a candidate is unique.
        if not isinstance(rows, list) or len(rows) >= 100:
            raise RuntimeError("CLOUD_ARTICLE_PR_SEARCH_INCOMPLETE")
        matches = []
        for row in rows:
            head = str((row.get("head") or {}).get("ref") or "")
            if head.startswith(f"content/kesher-{slug}-"):
                matches.append(row)
        if len(matches) > 1:
            raise RuntimeError(f"AMBIGUOUS_CLOUD_ARTICLE_PR: {slug}")
        if matches and str((matches[0].get("head") or {}).get("ref")) != expected_branch and not allow_stale_branch:
            raise RuntimeError(f"CLOUD_ARTICLE_PR_SOURCE_CONFLICT: {slug}")
        return matches[0] if matches else None

    def create_cloud_candidate_pr(self, slug: str, title: str, source_sha: str, slot: str, branch: str) -> dict[str, Any]:
        """The legacy cloud client cannot attest pre-PR image authority."""
        raise RuntimeError("PROTECTED_PRE_PR_IMAGE_ADMISSION_REQUIRED")

    def merge_pr(self, pr_number: int, head_sha: str, commit_title: str | None = None) -> dict[str, Any]:
        """Retired release helper; kept as a fail-closed compatibility boundary."""
        raise RuntimeError("CLOUD_PUBLISHER_PROTECTED_MERGE_REQUIRED")

    def get_run_artifact_zip(self, run_id: int, artifact_name: str) -> bytes:
        """Download artifact archive bytes for a completed workflow run."""
        url = f"{self.base_url}/actions/runs/{run_id}/artifacts"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        artifacts = [a for a in data.get("artifacts", []) if a.get("name") == artifact_name]
        if not artifacts:
            raise RuntimeError(f"ARTIFACT_NOT_FOUND: {artifact_name} for run #{run_id}")
        download_url = artifacts[0]["archive_download_url"]
        down_req = urllib.request.Request(download_url, headers=self._headers(), method="GET")
        opener = urllib.request.build_opener(NoAuthRedirectHandler)
        with opener.open(down_req, timeout=60) as resp:
            return resp.read()

    def get_latest_artifact_zip(self, artifact_name: str) -> bytes | None:
        """Download artifact archive bytes for the newest unexpired artifact by name across the repo."""
        url = f"{self.base_url}/actions/artifacts?name={urllib.parse.quote(artifact_name)}&per_page=10"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for artifact in data.get("artifacts", []):
            if artifact.get("name") == artifact_name and not artifact.get("expired"):
                down_req = urllib.request.Request(artifact["archive_download_url"], headers=self._headers(), method="GET")
                opener = urllib.request.build_opener(NoAuthRedirectHandler)
                with opener.open(down_req, timeout=60) as down_resp:
                    return down_resp.read()
        return None

    def get_latest_run(
        self,
        workflow_name: str,
        created_after_iso: str | None = None,
        *,
        branch: str | None = None,
        head_sha: str | None = None,
    ) -> dict[str, Any] | None:
        """Accept only a single unambiguous fresh dispatch, or exact branch head run."""
        threshold = None
        if created_after_iso:
            threshold = datetime.fromisoformat(
                created_after_iso.replace("Z", "+00:00")
            ).astimezone(timezone.utc).replace(microsecond=0)

        query = f"branch={urllib.parse.quote(branch)}&" if branch else "event=workflow_dispatch&"
        url = f"{self.base_url}/actions/workflows/{workflow_name}/runs?{query}per_page=100"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        matches = []
        for run in data.get("workflow_runs") or []:
            if branch is not None and run.get("head_branch") != branch:
                continue
            if head_sha is not None and run.get("head_sha") != head_sha:
                continue
            if branch is None and run.get("head_branch") not in (None, "main"):
                continue
            created = run.get("created_at")
            if not created:
                continue
            created_at = datetime.fromisoformat(str(created).replace("Z", "+00:00")).astimezone(timezone.utc)
            if threshold is None or created_at >= threshold:
                matches.append(run)
        if len(matches) > 1:
            # Discard non-actionable runs (cancelled concurrency runs or unapproved action_required bot PR events)
            actionable = [r for r in matches if r.get("conclusion") not in ("cancelled", "action_required")]
            if len(actionable) == 1:
                return actionable[0]
            if actionable:
                # Prefer explicitly dispatched workflows when both PR and dispatch events exist
                dispatched = [r for r in actionable if r.get("event") == "workflow_dispatch"]
                if len(dispatched) == 1:
                    return dispatched[0]
                if threshold is not None and len(actionable) > 1:
                    raise RuntimeError(
                        f"AMBIGUOUS_WORKFLOW_DISPATCH: {workflow_name} has {len(actionable)} "
                        "concurrent candidates; refusing to adopt an unknown run"
                    )
                return (dispatched or actionable)[0]
        return matches[0] if matches else None

    def poll_workflow(
        self,
        workflow_name: str,
        *,
        run_id: int | None = None,
        dispatched_after_iso: str | None = None,
        branch: str | None = None,
        head_sha: str | None = None,
        max_wait_seconds: int = 720,
        interval_seconds: int = 15,
    ) -> dict[str, Any]:
        """Poll until workflow run completes (conclusion != None) and verify success."""
        start = time.time()
        active_run_id = run_id

        # If run_id not given, wait for run to appear matching dispatched_after_iso
        while not active_run_id and (time.time() - start) < 90:
            time.sleep(6)
            latest = self.get_latest_run(
                workflow_name,
                dispatched_after_iso,
                branch=branch,
                head_sha=head_sha,
            )
            if latest and str(latest.get("status")) in ("queued", "in_progress", "completed"):
                created_at = str(latest.get("created_at") or "")
                if not dispatched_after_iso or created_at >= dispatched_after_iso:
                    active_run_id = latest["id"]
                    print(f"Identified run #{active_run_id} for {workflow_name} (created {created_at})")
                    break

        if not active_run_id:
            raise TimeoutError(f"Workflow {workflow_name} run did not appear within 90s")

        url = f"{self.base_url}/actions/runs/{active_run_id}"
        req = urllib.request.Request(url, headers=self._headers(), method="GET")

        while (time.time() - start) < max_wait_seconds:
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    run_data = json.loads(resp.read().decode("utf-8"))
                    status = run_data.get("status")
                    conclusion = run_data.get("conclusion")
                    if status == "completed":
                        print(f"Workflow {workflow_name} (run #{active_run_id}) completed: {conclusion}")
                        return run_data
                    print(f"Waiting for {workflow_name} #{active_run_id}... status: {status} ({int(time.time() - start)}s elapsed)")
            except Exception as exc:
                print(f"Warning polling {workflow_name}: {exc}", file=sys.stderr)
            time.sleep(interval_seconds)

        raise TimeoutError(f"Workflow {workflow_name} (run #{active_run_id}) timed out after {max_wait_seconds}s")


def run_supervisor_audit(slot: str, target_slug: str | None = None) -> dict[str, Any]:
    """Verify the exact requested triad via structured supervisor evidence."""
    cmd = [
        sys.executable,
        str(SCRIPTS_DIR / "kesher_cloud_supervisor.py"),
        "--date", slot,
        "--report-json",
    ]
    if target_slug:
        cmd.extend(["--slug", target_slug])
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if res.stderr:
        print(res.stderr, file=sys.stderr)

    try:
        report = json.loads(res.stdout)
    except (ValueError, TypeError):
        return {
            "complete": False,
            "direct_takeover_required": False,
            "exit_code": res.returncode,
            "article_count": 0,
            "error": "INVALID_SUPERVISOR_JSON",
        }

    delivery = report.get("delivery") or {}
    triads = delivery.get("triads") or []
    exact = not target_slug or (
        len(triads) == 1 and str(triads[0].get("slug") or "") == target_slug
        and triads[0].get("date") == slot
    )
    count = int(delivery.get("article_count") or 0)
    complete = (
        res.returncode == 0 and bool(delivery.get("complete"))
        and count > 0 and bool(triads) and exact
    )
    return {
        "complete": complete,
        "direct_takeover_required": bool(
            (report.get("controller_health") or {}).get("direct_takeover_required")
        ),
        "exit_code": res.returncode,
        "article_count": count,
        "target_slug": target_slug,
        "triad_slugs": [str(row.get("slug") or "") for row in triads],
        "triads": triads,
    }


def verify_live_article(article_url: str, expected_sha: str, max_wait_seconds: int = 180) -> bool:
    start = time.time()
    while (time.time() - start) < max_wait_seconds:
        try:
            req = urllib.request.Request(article_url, headers={"User-Agent": "KesherCloudPublisher/2.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status == 200:
                    html_text = resp.read().decode("utf-8", errors="replace")
                    if expected_sha in html_text:
                        print(f"Verified live article {article_url} with expected content hash {expected_sha[:12]}")
                        return True
        except Exception:
            pass
        time.sleep(10)
    raise TimeoutError(f"Live article {article_url} did not verify within {max_wait_seconds}s")


def deploy_to_cloudflare(client: GitHubActionsClient, max_retries: int = 3, max_wait_seconds: int = 600) -> dict:
    """Retired release helper; canonical deployment requires an owned command."""
    raise RuntimeError("CLOUD_PUBLISHER_PROTECTED_DEPLOY_REQUIRED")


def matches_media_revision(item: dict[str, Any], slug: str, source_sha: str) -> bool:
    source = item.get("source") or {}
    return source.get("slug") == slug and source.get("content_sha256") == source_sha


def extract_video_state(client: GitHubActionsClient, run_id: int, slug: str, source_sha: str) -> tuple[str, str]:
    raw_zip = client.get_run_artifact_zip(run_id, "kesher-video-controller-state")
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        data = json.loads(z.read("state.json").decode("utf-8"))
    for item in reversed(data.get("items", [])):
        if matches_media_revision(item, slug, source_sha):
            status = item.get("status")
            item_id = str(item.get("id") or item.get("item_id") or "")
            if status == "uploaded":
                yt_id = str(item.get("youtube_id") or "")
                if item_id and yt_id:
                    return item_id, yt_id
            elif status in ("rejected", "failed"):
                reason = item.get("rejection_reason") or item.get("technical_reasons") or item.get("failure_signature") or "unknown"
                print(f"Notice: video item {item_id} status is {status} ({reason}); will retry in next cycle")
                return item_id, ""
            else:
                return item_id, ""
    raise RuntimeError(f"NO_VIDEO_ITEM_FOUND_IN_RUN_{run_id}_FOR_{slug}")


def extract_short_state(client: GitHubActionsClient, run_id: int, slug: str, source_sha: str) -> str:
    raw_zip = client.get_run_artifact_zip(run_id, "kesher-short-v4-controller-state")
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        data = json.loads(z.read("state.json").decode("utf-8"))
    for item in reversed(data.get("items", [])):
        if matches_media_revision(item, slug, source_sha):
            status = str(item.get("status") or "")
            if item.get("uploaded") is True and item.get("youtube_id"):
                return str(item.get("youtube_id"))
            if status in ("rejected", "failed"):
                reason = item.get("rejection_reason") or item.get("technical_reasons") or item.get("failure_signature") or "unknown"
                print(f"Notice: short item status is {status} ({reason}); will retry in next cycle")
                return ""
            return ""
    raise RuntimeError(f"NO_SHORT_ITEM_FOUND_IN_RUN_{run_id}_FOR_{slug}")


def update_article_videos(slug: str, long_id: str | None = None, short_id: str | None = None) -> None:
    """Retired catalog writer; binding requires protected publication authority."""
    raise RuntimeError("CLOUD_PUBLISHER_PROTECTED_MEDIA_BINDING_REQUIRED")


def handle_audit(slot: str, target_slug: str | None = None) -> dict[str, Any]:
    print(f"🔍 Running audit for date {slot} (target_slug={target_slug})...")
    audit = run_supervisor_audit(slot, target_slug=target_slug)
    return {
        "action": "audit",
        "slot": slot,
        "target_slug": target_slug,
        "contract_complete": audit["complete"],
        "status": "success" if audit["complete"] else "pending_or_unverified",
    }


def handle_repair() -> dict[str, Any]:
    # The legacy repair subprocess is authorized only from its exact controller
    # invocation, never from this cloud staging entrypoint.
    return {"action": "repair", "slot": israel_date_now(),
            "status": "protected_repair_authority_required",
            "contract_complete": False}


def write_result(path: Path, result: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def audited_links(audit: dict[str, Any], slug: str | None = None) -> dict[str, Any]:
    """Return a single exact verified triad's links, never guess missing evidence."""
    rows = [row for row in audit.get("triads", []) if not slug or row.get("slug") == slug]
    if not audit.get("complete"):
        return {}
    rows = [row for row in rows if row.get("complete") is True]
    if not rows or (slug and len(rows) != 1):
        return {}
    # A daily slot may already have more than one independently requested
    # complete triad. Choose one verified receipt without producing another.
    row = sorted(rows, key=lambda row: row.get("slug", ""))[0]
    return {
        "slug": row.get("slug"),
        "source_sha256": row.get("expected_source_sha256"),
        "article_url": (row.get("article") or {}).get("url"),
        "long_video_url": (row.get("long_video") or {}).get("youtube_url"),
        "short_video_url": (row.get("short") or {}).get("youtube_url"),
    }


def original_backlog_publicly_complete() -> bool:
    """Use the existing strict independent triad audit, never PR/CI status."""
    for slot, slug, source_sha in ORIGINAL_BACKLOG_SOURCES:
        report = run_supervisor_audit(slot, target_slug=slug)
        rows = report.get("triads")
        if report.get("error") or report.get("complete") is not True or not isinstance(rows, list) or len(rows) != 1:
            return False
        row = rows[0]
        if (not isinstance(row, dict) or row.get("slug") != slug or row.get("date") != slot
                or row.get("expected_source_sha256") != source_sha or row.get("complete") is not True
                or row.get("quality_verified") is not True or row.get("cross_links_verified") is not True):
            return False
    return True


def handle_daily(
    slot: str,
    client: GitHubActionsClient | None,
    dry_run: bool = False,
    stage_only: bool = False,
    checkpoint=None,
) -> dict[str, Any]:
    print(f"📅 Checking daily publication status for {slot}...")
    audit = run_supervisor_audit(slot)
    if audit.get("error"):
        raise RuntimeError("DAILY_AUDIT_UNAVAILABLE")
    if audit["complete"]:
        print(f"✅ Daily triad for {slot} is ALREADY COMPLETE. No duplicate generation required.")
        return {
            "action": "daily",
            "slot": slot,
            "status": "already_complete",
            "contract_complete": True,
            "message": f"Daily publishing for {slot} was already verified complete.",
            **audited_links(audit)
        }

    # The daily contract requires one verified triad, not completion of
    # unrelated articles sharing the calendar date. Never create media for an
    # ambiguous article merely because another article is pending.
    completed_rows = [row for row in audit.get("triads", [])
                      if row.get("date") == slot and row.get("complete") is True]
    if completed_rows:
        slug = sorted(completed_rows, key=lambda row: row["slug"])[0]["slug"]
        exact = run_supervisor_audit(slot, target_slug=slug)
        if not exact["complete"]:
            raise RuntimeError("DAILY_VERIFIED_TRIAD_RECHECK_FAILED")
        return {
            "action": "daily", "slot": slot, "status": "already_complete",
            "contract_complete": True, **audited_links(exact, slug),
            "other_slot_articles_unverified": [
                row.get("slug") for row in audit.get("triads", [])
                if row.get("complete") is not True
            ],
        }

    # If an article exists for slot, resume its pipeline rather than creating duplicate
    if audit.get("article_count", 0) > 0:
        print(f"Existing article found for {slot}; resuming exact triad...")
        slugs = audit.get("triad_slugs") or []
        if len(slugs) != 1:
            raise RuntimeError("AMBIGUOUS_DAILY_SLOT_REQUIRES_EXACT_TARGET")
        return handle_resume(slot, client, target_slug=slugs[0], dry_run=dry_run or stage_only, checkpoint=checkpoint)

    # A failed audit is not proof that no article exists. Verify both
    # canonical catalogs before starting a fresh publication.
    catalog_posts = []
    for catalog in (POSTS_FILE, RECENT_POSTS_FILE):
        posts = json.loads(catalog.read_text(encoding="utf-8"))
        if not isinstance(posts, list) or any(not isinstance(p, dict) or not isinstance(p.get("date"), str) for p in posts):
            raise RuntimeError("DAILY_CATALOG_INVALID")
        if any(p["date"] == slot for p in posts):
            raise RuntimeError("DAILY_CATALOG_OCCUPIED_BUT_AUDIT_UNVERIFIED")
        catalog_posts.extend(posts)
    # Drain open article candidates before staging another scheduled article.
    # A single exact older candidate stranded in an occupied slot may allow
    # reviewed editorial staging only; release authority is never granted.
    # Preserve exact existing-slot reconciliation above and explicit owner run_now.
    if client and not dry_run:
        pending = client.pending_cloud_candidate_numbers()
        if (pending == [HELD_EXTRA_PR] and client.held_extra_candidate_is_exact() is True
                and original_backlog_publicly_complete()):
            # The extra PR stays open/draft. It is not part of the verified 11.
            pending = []
        if pending:
            if (len(pending) == 1 and os.environ.get("GITHUB_ACTIONS") == "true"
                    and client.prior_occupied_candidate_is_exact(pending[0], slot, catalog_posts) is True):
                from scripts.kesher_daily_trend import load_daily_trend
                from scripts.kesher_cloud_article_generator import load_all_posts
                try:
                    trend = load_daily_trend(client, slot, load_all_posts())
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    raise ValueError("DAILY_EDITORIAL_INPUT_REQUIRED: trend intake unavailable or rejected") from exc
                if trend:
                    issue_number, post = trend
                    if checkpoint:
                        checkpoint(stage_only=True, trend_brief_issue=issue_number, pending_candidate_prs=pending)
                    result = handle_run_now(slot, client, article_json=post, stage_only=True, checkpoint=checkpoint)
                    return {**result, "stage_only": True, "contract_complete": False,
                            "pending_candidate_prs": pending}
            if checkpoint:
                checkpoint(stage_only=True, phase="backlog_hold", pending_candidate_prs=pending)
            return {"action": "daily", "slot": slot, "status": "backlog_hold_existing_candidates",
                    "stage_only": True, "contract_complete": False,
                    "pending_candidate_prs": pending}
    print(f"Daily triad for {slot} is not yet complete. Initiating publishing cycle...")
    # Research is prepared upstream by the existing Master, not by a second publisher.
    # A complete researched article must first be staged and reviewed, never silently
    # replaced by generic topic synthesis or sent directly to media generation.
    if client and not dry_run and os.environ.get("GITHUB_ACTIONS") == "true":
        from scripts.kesher_daily_trend import load_daily_trend
        from scripts.kesher_cloud_article_generator import load_all_posts
        try:
            trend = load_daily_trend(client, slot, load_all_posts())
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # An unreadable or invalid research packet is not proof of absence.
            # Preserve the existing slot rather than silently replacing its topic.
            raise ValueError("DAILY_EDITORIAL_INPUT_REQUIRED: trend intake unavailable or rejected") from exc
        if trend:
            issue_number, post = trend
            print(f"Staging researched daily article from TrendBrief #{issue_number}")
            if checkpoint:
                checkpoint(stage_only=True, trend_brief_issue=issue_number)
            return handle_run_now(slot, client, article_json=post, stage_only=stage_only, checkpoint=checkpoint)
    from scripts.kesher_autonomous_writer import generate_autonomous_article
    from scripts.kesher_cloud_article_generator import load_all_posts
    auto_post = generate_autonomous_article(slot, existing_posts=load_all_posts())
    if auto_post:
        print(f"Autonomous daily article prepared: {auto_post.get('slug')}")
        return handle_run_now(slot, client, article_json=auto_post, stage_only=stage_only, checkpoint=checkpoint)
    # No actor name, manual dispatch, or dry-run flag supplies editorial input.
    # Curated fallback research must arrive in the same validated TrendBrief.
    return {"action": "daily", "slot": slot, "status": "validated_editorial_input_required",
            "contract_complete": False}


def handle_run_now(
    slot: str,
    client: GitHubActionsClient | None,
    *,
    topic_brief: str = "",
    idea_id: str = "",
    primary_keyword: str = "",
    article_json: dict[str, Any] | None = None,
    dry_run: bool = False,
    stage_only: bool = False,
    checkpoint=None,
) -> dict[str, Any]:
    print(f"🚀 Executing run_now cycle for date {slot}...")
    if not dry_run and not client:
        raise RuntimeError("CLOUD_ARTICLE_GITHUB_CLIENT_REQUIRED")

    # Step 1: Prepare editorial text; protected worker owns hero attachment
    from scripts.kesher_cloud_article_generator import generate_article
    art_res = generate_article(
        slot,
        topic_brief=topic_brief,
        idea_id=idea_id,
        primary_keyword=primary_keyword,
        article_json=article_json,
        commit=False,
        dry_run=dry_run,
    )
    slug = art_res["slug"]
    title = art_res["title"]
    source_sha = art_res["source_sha256"]
    article_url = art_res["canonical_url"]
    post = art_res.get("post")

    if dry_run:
        print(f"[DRY-RUN] Article '{slug}' validated. Skipping commit, deploy, and video generation.")
        return {
            "action": "run_now",
            "slot": slot,
            "slug": slug,
            "title": title,
            "status": "dry_run_success",
            "article_url": article_url,
            "source_sha256": source_sha,
            "contract_complete": False,
        }

    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or not re.fullmatch(r"[0-9a-f]{64}", source_sha):
        raise RuntimeError("CLOUD_ARTICLE_SLUG_UNSAFE")
    if not client:
        raise RuntimeError("CLOUD_ARTICLE_GITHUB_CLIENT_REQUIRED")

    branch = f"content/kesher-{slug}-{source_sha[:12]}"
    if checkpoint:
        checkpoint(slug=slug, source_sha256=source_sha, phase="candidate", branch=branch, candidate_post=post)
    try:
        existing = client.lookup_cloud_candidate(slug, branch)
    except RuntimeError as exc:
        if str(exc) != f"CLOUD_ARTICLE_PR_SOURCE_CONFLICT: {slug}" or not isinstance(post, dict):
            raise
        # A corrected article may retain the original branch suffix. Reuse
        # the existing exact-source recovery checks, not the suffix, and
        # leave production release to the protected publication authority.
        recovered = recover_candidate(
            slot, client, slug, source_sha, checkpoint=checkpoint,
            candidate_post=post, explicit_adoption_only=True,
        )
        return {**recovered, "action": "run_now"}
    if existing:
        pr = existing
        print(f"Found existing candidate PR #{pr['number']} on branch {branch}")
        if stage_only:
            if checkpoint:
                checkpoint(stage_only=True, phase="candidate_pr", pr_number=pr["number"])
            return {
                "action": "run_now",
                "slot": slot,
                "slug": slug,
                "title": title,
                "status": "candidate_pr_exists",
                "pr_number": existing["number"],
                "pr_url": existing.get("html_url"),
                "source_sha256": source_sha,
                "contract_complete": False,
            }
    else:
        # Generate/select 16:9 photographic hero image (3 attempts across AI/stock -> local bank)
        # and commit article + hero to a PR branch automatically.
        from scripts.kesher_hero_image_engine import ensure_hero_image
        from scripts.kesher_cloud_article_generator import load_all_posts
        if not isinstance(post, dict):
            return pre_pr_image_hold(slot, slug, title, source_sha, article_url, post, checkpoint=checkpoint)
        hero = ensure_hero_image(post, load_all_posts())
        post["image"] = hero["image"]
        post["imageAlt"] = hero["imageAlt"]
        post["imageProvider"] = hero["imageProvider"]
        post["imageIsFallback"] = hero["imageIsFallback"]

        # Commit to branch and open PR
        subprocess.run(["git", "checkout", "-B", branch], cwd=ROOT, check=True)
        posts_data = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
        posts_data.insert(0, post)
        POSTS_FILE.write_text(json.dumps(posts_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        subprocess.run(["npm", "run", "generate"], cwd=ROOT, check=False)
        to_add = [str(POSTS_FILE), f"public{hero['image']}"]
        for derived in (
            "src/data/postSummaries.json",
            "src/data/parentingCoordinationArticleIds.json",
            "public/sitemap.xml",
            "public/llms-full.txt",
            "public/rss.xml",
        ):
            if (ROOT / derived).exists():
                to_add.append(derived)
        subprocess.run(["git", "add", *to_add], cwd=ROOT, check=True)
        subprocess.run(["git", "commit", "-m", f"Publish Kesher article: {title}"], cwd=ROOT, check=True)
        subprocess.run(["git", "push", "-u", "origin", branch, "--force-with-lease"], cwd=ROOT, check=True)
        pr_out = subprocess.check_output(
            [
                "gh", "pr", "create",
                "--base", "main",
                "--head", branch,
                "--title", f"Publish Kesher article: {title}",
                "--body", (
                    f"Publication slot: `{slot}`\n"
                    f"Canonical article slug: `{slug}`\n"
                    f"NotebookLM source SHA256: `{source_sha}`\n"
                    f"Image Provider: `{hero['imageProvider']}`\n"
                    f"Image SHA-256: `{hero['imageSha256']}`"
                ),
            ],
            cwd=ROOT,
            text=True,
        ).strip()
        pr = client.lookup_cloud_candidate(slug, branch) or {"number": 0, "html_url": pr_out, "head": {}}
        if not stage_only and pr.get("number"):
            pr_num = str(pr["number"])
            merged_now = subprocess.run(["gh", "pr", "merge", pr_num, "--squash", "--delete-branch"], cwd=ROOT, check=False)
            if merged_now.returncode != 0:
                subprocess.run(["gh", "pr", "merge", pr_num, "--auto", "--squash", "--delete-branch"], cwd=ROOT, check=False)
            # Bounded wait loop (up to 3 minutes) for merge confirmation
            pr_merged = False
            for _ in range(12):
                st = subprocess.run(
                    ["gh", "pr", "view", pr_num, "--json", "state", "--jq", ".state"],
                    cwd=ROOT, capture_output=True, text=True, check=False,
                ).stdout.strip()
                if st == "MERGED":
                    pr_merged = True
                    break
                time.sleep(15)
            if pr_merged:
                subprocess.run(["gh", "workflow", "run", "deploy.yml", "--ref", "main"], cwd=ROOT, check=False)
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-daily-video.yml", "--ref", "main", "-f", "operation=full", "-f", f"target_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-short-v4.yml", "--ref", "main", "-f", "operation=full", "-f", f"derive_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                return {
                    "action": "run_now", "slot": slot, "slug": slug, "title": title,
                    "status": "merged_and_dispatched_deploy_and_media",
                    "contract_complete": False, "pr_number": pr["number"],
                    "pr_url": pr.get("html_url"), "branch": branch,
                    "source_sha256": source_sha, "article_url": article_url,
                }


    return finish_candidate(slot, client, slug, title, source_sha, article_url, branch, pr,
                            checkpoint=checkpoint)


def pre_pr_image_hold(slot, slug, title, source_sha, article_url, post,
                      *, checkpoint=None, remote_head=None):
    result = {
        "action": "run_now", "slot": slot, "slug": slug, "title": title,
        "source_sha256": source_sha, "article_url": article_url,
        "status": "editorial_candidate_ready_image_authority_required",
        "hero_status": "pre_pr_image_verification_required",
        "publication_authorized": False, "contract_complete": False,
        "snapshot_only": True, "requires_revalidation_before_consumption": True,
        "candidate_post": post,
    }
    if remote_head is not None:
        result["preserved_remote_head"] = remote_head
    if checkpoint:
        checkpoint(phase="pre_pr_image_hold", **{k: v for k, v in result.items() if k != "action"})
    return result


def finish_candidate(slot, client, slug, title, source_sha, article_url, branch, pr,
                     *, ci_dispatch_iso=None, checkpoint=None):
    # A green check is evidence, not a publication command. This staging
    # entrypoint has no protected Schema-6 merge/deploy/media authority.
    # Do not dispatch CI manually: pull_request CI is the candidate gate.
    if checkpoint:
        checkpoint(stage_only=True, pr_number=pr["number"], phase="candidate_pr")
    return {
        "action": "run_now", "slot": slot, "slug": slug, "title": title,
        "status": "candidate_pr_pending_ci_and_authority",
        "contract_complete": False, "pr_number": pr["number"],
        "pr_url": pr.get("html_url"), "branch": branch,
        "pr_head_sha": (pr.get("head") or {}).get("sha"),
        "source_sha256": source_sha, "article_url": article_url,
    }


def stale_candidate_body_matches(pr, *, slot, slug, source_sha):
    """A changed branch suffix alone is never authority to adopt an article."""
    body = str(pr.get("body") or "")
    def exact_lines(label):
        return re.findall(rf"(?m)^{label}:\s*`([^`]+)`", body)
    slot_lines = exact_lines(r"(?:Publication slot|Daily slot)")
    slug_lines = exact_lines(r"(?:Source slug|Canonical article slug)")
    sha_lines = exact_lines(r"NotebookLM source SHA256")
    return (slot_lines == [slot] and slug_lines == [slug] and sha_lines == [source_sha])


def recover_candidate(slot, client, slug, source_sha, *, checkpoint=None, candidate_post=None,
                      explicit_adoption_only=False):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or not re.fullmatch(r"[0-9a-f]{64}", source_sha):
        raise RuntimeError("RECOVERY_IDENTITY_INVALID")
    expected_branch = f"content/kesher-{slug}-{source_sha[:12]}"
    pr = client.lookup_cloud_candidate(slug, expected_branch, allow_stale_branch=True)
    if explicit_adoption_only and pr is None:
        # A user-supplied source hash is an observation request, not an
        # authorization to create a PR or recover an interrupted publication.
        raise RuntimeError("CANDIDATE_AUDIT_EXISTING_PR_REQUIRED")
    branch = str((pr.get("head") or {}).get("ref") or "") if pr else expected_branch
    stale_branch = bool(pr and branch != expected_branch)
    if stale_branch or explicit_adoption_only:
        if (not re.fullmatch(rf"content/kesher-{re.escape(slug)}-[0-9a-f]{{12}}", branch)
                or pr.get("state") != "open" or (pr.get("base") or {}).get("ref") != "main"
                or ((pr.get("head") or {}).get("repo") or {}).get("full_name") != client.repo
                or not stale_candidate_body_matches(pr, slot=slot, slug=slug, source_sha=source_sha)):
            raise RuntimeError("RECOVERY_STALE_CANDIDATE_IDENTITY_MISMATCH")
        # Never substitute a saved old article for the exact reviewed remote source.
        if candidate_post is not None:
            from scripts.kesher_daily_pipeline import source_metadata
            if (not isinstance(candidate_post, dict)
                    or (candidate_post.get("slug") or candidate_post.get("id")) != slug
                    or candidate_post.get("date") != slot
                    or source_metadata(candidate_post)["content_sha256"] != source_sha):
                raise RuntimeError("RECOVERY_STALE_CANDIDATE_PAYLOAD_MISMATCH")
    # A failure between push and PR creation is recoverable from the exact remote ref.
    remote_ref = f"refs/heads/{branch}"
    remote = subprocess.run(["git", "ls-remote", "--exit-code", "--heads", "origin", remote_ref],
                            cwd=ROOT, capture_output=True, text=True, timeout=60)
    if remote.returncode == 2 and pr is None:
        # No remote candidate exists. Re-stage the exact saved article rather
        # than regenerating a different topic or changing its source hash.
        from scripts.kesher_daily_pipeline import source_metadata
        if (not isinstance(candidate_post, dict) or (candidate_post.get("slug") or candidate_post.get("id")) != slug
                or candidate_post.get("date") != slot or source_metadata(candidate_post)["content_sha256"] != source_sha):
            raise RuntimeError("RECOVERY_UNPUSHED_CANDIDATE_NOT_AVAILABLE")
        return handle_run_now(slot, client, article_json=candidate_post, checkpoint=checkpoint)
    if remote.returncode != 0:
        raise RuntimeError("RECOVERY_REMOTE_REF_UNVERIFIED")
    remote_lines = remote.stdout.strip().splitlines()
    if len(remote_lines) != 1 or not re.fullmatch(rf"[0-9a-f]{{40}}\t{re.escape(remote_ref)}", remote_lines[0]):
        raise RuntimeError("RECOVERY_REMOTE_REF_UNVERIFIED")
    remote_sha = remote_lines[0].split("\t", 1)[0]
    subprocess.run(["git", "fetch", "origin", f"refs/heads/{branch}"], cwd=ROOT,
                   capture_output=True, text=True, check=True, timeout=60)
    head = subprocess.check_output(["git", "rev-parse", "FETCH_HEAD"], cwd=ROOT, text=True, timeout=30).strip()
    if head != remote_sha:
        raise RuntimeError("RECOVERY_REMOTE_HEAD_CHANGED")
    if pr and ((pr.get("head") or {}).get("sha") != head or (pr.get("base") or {}).get("ref") != "main"):
        raise RuntimeError("RECOVERY_CANDIDATE_HEAD_MISMATCH")
    posts = json.loads(subprocess.check_output(["git", "show", f"{head}:src/data/posts.json"], cwd=ROOT, text=True, timeout=30))
    matches = [p for p in posts if (p.get("slug") or p.get("id")) == slug and p.get("date") == slot]
    from scripts.kesher_daily_pipeline import source_metadata
    if len(matches) != 1 or source_metadata(matches[0])["content_sha256"] != source_sha:
        raise RuntimeError("RECOVERY_CANDIDATE_SOURCE_MISMATCH")
    title = matches[0]["title"]
    if pr is None:
        # The exact orphan branch is preserved; neither its photo metadata nor
        # bytes alone constitute an independently approved image receipt.
        return pre_pr_image_hold(slot, slug, title, source_sha,
                                 f"https://kesher.saharoni.com/blog/{slug}",
                                 matches[0], checkpoint=checkpoint, remote_head=head)
    if (pr.get("head") or {}).get("sha") != head:
        raise RuntimeError("RECOVERY_PR_HEAD_CHANGED")
    if checkpoint:
        checkpoint(slug=slug, source_sha256=source_sha, phase="candidate_pr", branch=branch, pr_number=pr["number"])
    if stale_branch or explicit_adoption_only:
        # The existing PR is reviewable, but its historic branch name must not
        # turn this publisher into an unapproved merge/media authority. Even
        # a SAME-suffix PR is read-only in explicit candidate audit mode. The
        # canonical protected pipeline owns CI, review, merge and release.
        return {"action": "audit_candidate" if explicit_adoption_only else "resume", "slot": slot, "slug": slug,
                "source_sha256": source_sha, "status": "candidate_pr_pending_ci_and_authority",
                "contract_complete": False, "pr_number": pr["number"],
                "pr_url": pr.get("html_url"), "branch": branch, "pr_head_sha": head}
    return finish_candidate(slot, client, slug, title, source_sha,
                            f"https://kesher.saharoni.com/blog/{slug}", branch, pr, checkpoint=checkpoint)


def handle_resume(
    slot: str,
    client: GitHubActionsClient | None,
    target_slug: str | None = None,
    dry_run: bool = False,
    checkpoint=None,
    expected_source_sha: str = "",
    candidate_post=None,
) -> dict[str, Any]:
    print(f"🔄 Resuming publishing pipeline for {slot} (target_slug={target_slug})...")
    # Use both canonical catalogs, as the supervisor does. A missing or
    # ambiguous catalog is not proof that a source is unpublished.
    from scripts.kesher_daily_pipeline import combine_post_catalogs, source_metadata
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate catalog JSON key")
            result[key] = value
        return result

    def invalid_constant(_):
        raise ValueError("Nonfinite catalog JSON number")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Nonfinite catalog JSON number")
        return number

    def read_catalog(path):
        try:
            return json.loads(path.read_text(encoding="utf-8"),
                              object_pairs_hook=unique_object,
                              parse_constant=invalid_constant,
                              parse_float=finite_float)
        except (OSError, UnicodeError, ValueError) as exc:
            raise RuntimeError("RESUME_CATALOG_INVALID") from exc

    posts = combine_post_catalogs(read_catalog(POSTS_FILE), read_catalog(RECENT_POSTS_FILE))
    for post in posts:
        try:
            # Historic Hebrew identities are valid; path syntax and falsey
            # secondary identity fields are not.
            for field in ("id", "slug"):
                if field == "slug" and field not in post:
                    continue
                value = post.get(field)
                if not isinstance(value, str) or not all(part.isalnum() for part in value.split("-")):
                    raise ValueError("Invalid catalog identity")
            if (("slug" in post and post["slug"] != post["id"])
                    or not isinstance(post.get("date"), str)
                    or date.fromisoformat(post["date"]).isoformat() != post["date"]):
                raise ValueError("Invalid catalog identity or date")
        except (TypeError, ValueError) as exc:
            raise RuntimeError("RESUME_CATALOG_INVALID") from exc
    if target_slug and any((p.get("slug") or p.get("id")) == target_slug
                           and p["date"] != slot for p in posts):
        raise RuntimeError("RESUME_TARGET_SLOT_MISMATCH")
    candidates = [p for p in posts if p["date"] == slot and
                  (not target_slug or (p.get("slug") or p.get("id")) == target_slug)]
    if len(candidates) > 1:
        raise RuntimeError("AMBIGUOUS_RESUME_REQUIRES_EXACT_TARGET")
    if not candidates:
        if expected_source_sha and target_slug and client and not dry_run:
            return recover_candidate(slot, client, target_slug, expected_source_sha, checkpoint=checkpoint, candidate_post=candidate_post)
        return {"action": "resume", "slot": slot, "status": "no_candidate_found_to_resume", "contract_complete": False}
    candidate = candidates[0]
    slug = candidate.get("slug") or candidate["id"]
    source_sha = source_metadata(candidate)["content_sha256"]
    if expected_source_sha and source_sha != expected_source_sha:
        raise RuntimeError("RECOVERY_PUBLISHED_SOURCE_CHANGED")
    if checkpoint:
        checkpoint(slug=slug, source_sha256=source_sha, phase="published_article")
    audit = run_supervisor_audit(slot, target_slug=slug)
    if audit["complete"]:
        print(f"Triad for {slot} is already complete.")
        return {"action": "resume", "slot": slot, "status": "already_complete", "contract_complete": True, **audited_links(audit, slug)}
    if not client or dry_run:
        return {"action": "resume", "slot": slot, "status": "dry_run_or_no_client", "contract_complete": False}

    # A published catalog row, source SHA, or recovery receipt is not a
    # protected command for deployment, media generation or main writes.
    return {
        "action": "resume", "slot": slot, "slug": slug,
        "source_sha256": source_sha,
        "article_url": f"https://kesher.saharoni.com/blog/{slug}",
        "status": "published_article_pending_protected_authority",
        "contract_complete": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["daily", "run_now", "resume", "audit_candidate", "audit", "repair"], help="Action to execute")
    parser.add_argument("--slot", default="", help="Publication date YYYY-MM-DD (defaults to today in Israel)")
    parser.add_argument("--target-slug", default="", help="Optional exact target article slug to audit or resume")
    parser.add_argument("--expected-source-sha", default="", help="Exact recovery source revision")
    parser.add_argument("--topic-brief", default="", help="Optional topic brief")
    parser.add_argument("--idea-id", default="", help="Optional unique idea ID")
    parser.add_argument("--primary-keyword", default="", help="Optional Hebrew primary keyword")
    parser.add_argument("--article-json", default="", help="Path to article JSON or raw string")
    parser.add_argument("--stage-only", action="store_true", help="Stage candidate PR only; pull_request CI and protected release are separate")
    parser.add_argument("--dry-run", action="store_true", help="Validate without mutating or dispatching")
    parser.add_argument("--output-json", default=str(RESULT_FILE), help="Structured result JSON destination")
    args = parser.parse_args()

    if args.action == "audit_candidate":
        if (not args.slot or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", args.slot)
                or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.target_slug)
                or not re.fullmatch(r"[0-9a-f]{64}", args.expected_source_sha)
                or args.article_json or args.topic_brief or args.idea_id or args.primary_keyword):
            parser.error("CANDIDATE_AUDIT_REQUIRES_EXACT_SLOT_SLUG_SHA_ONLY")

    slot = args.slot.strip() or israel_date_now()
    target_slug = args.target_slug.strip() or None
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    repo = os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO)
    client = GitHubActionsClient(token, repo) if token else None

    article_json = None
    if args.article_json:
        raw = args.article_json.strip()
        # Inline JSON must not be probed as a filesystem path (ENAMETOOLONG).
        if raw.startswith(("{", "[")):
            article_json = json.loads(raw)
        elif Path(raw).is_file():
            article_json = json.loads(Path(raw).read_text(encoding="utf-8"))
        else:
            article_json = json.loads(raw)

    out_p = Path(args.output_json)
    identity = {
        "slot": slot, "action": args.action,
        "request_issue": os.environ.get("KESHER_REQUEST_ISSUE", ""),
        "request_root": os.environ.get("KESHER_REQUEST_ROOT") or os.environ.get("GITHUB_RUN_ID", ""),
        "recovery_attempt": int(os.environ.get("KESHER_RECOVERY_ATTEMPT", "0")),
        "stage_only": args.stage_only, "dry_run": args.dry_run,
    }
    progress = {**identity, "status": "in_progress", "contract_complete": False}
    if target_slug:
        progress["slug"] = target_slug
    if args.expected_source_sha:
        progress["source_sha256"] = args.expected_source_sha
        if isinstance(article_json, dict):
            progress["candidate_post"] = article_json
    if identity["request_issue"] and args.action == "run_now":
        # IssueOps prompts are already public on GitHub. Retain only the
        # original parsed publication fields for a failure before staging.
        progress["request_payload"] = {"topic_brief": args.topic_brief, "idea_id": args.idea_id,
                                       "primary_keyword": args.primary_keyword}

    def checkpoint(**fields):
        if fields.get("stage_only") is True:
            identity["stage_only"] = True
        progress.update(fields)
        write_result(out_p, progress)

    checkpoint()
    result: dict[str, Any]
    try:
        if args.action == "audit_candidate":
            if not client:
                raise RuntimeError("CANDIDATE_AUDIT_GITHUB_CLIENT_REQUIRED")
            result = recover_candidate(slot, client, target_slug, args.expected_source_sha,
                                       checkpoint=checkpoint, explicit_adoption_only=True)
        elif args.action == "audit":
            result = handle_audit(slot, target_slug=target_slug)
        elif args.action == "repair":
            result = handle_repair()
        elif args.action == "daily":
            result = handle_daily(slot, client, dry_run=args.dry_run, stage_only=args.stage_only, checkpoint=checkpoint)
        elif args.action == "run_now":
            result = handle_run_now(
                slot,
                client,
                topic_brief=args.topic_brief,
                idea_id=args.idea_id,
                primary_keyword=args.primary_keyword,
                article_json=article_json,
                dry_run=args.dry_run,
                stage_only=args.stage_only,
                checkpoint=checkpoint,
            )
        elif args.action == "resume":
            result = handle_resume(slot, client, target_slug=target_slug, dry_run=args.dry_run or args.stage_only, checkpoint=checkpoint, expected_source_sha=args.expected_source_sha, candidate_post=article_json)
        else:
            raise ValueError(f"Unknown action: {args.action}")

        result = {**progress, **result, **identity}
        if args.action == "audit_candidate":
            # A manually supplied SHA can never produce a publication receipt.
            result["contract_complete"] = False
        live_publish = args.action in {"daily", "run_now", "resume"} and not (args.dry_run or identity["stage_only"])
        if live_publish:
            from scripts.kesher_publish_recovery import complete_receipt
            if not complete_receipt(result):
                result.update(contract_complete=False, status="pending_or_unverified" if result.get("status") in {"success", "already_complete"} else result.get("status"))
        elif args.dry_run or args.stage_only:
            result["contract_complete"] = False
        if result.get("contract_complete") is True:
            result.pop("candidate_post", None)
            result.pop("request_payload", None)
        # Do not emit full draft contents or user prompts into Actions logs.
        print(json.dumps({k: v for k, v in result.items() if k not in {"candidate_post", "request_payload"}}, ensure_ascii=False, indent=2))
        write_result(out_p, result)
        if live_publish:
            return 0 if (result.get("contract_complete") is True or result.get("status") == "merged_and_dispatched_deploy_and_media") else 1
        return 0
    except Exception as exc:
        print(f"FATAL PUBLISHER ERROR: {exc}", file=sys.stderr)
        err_res = {**progress, "status": "error", "contract_complete": False, "error": str(exc)}
        write_result(out_p, err_res)
        return 1


if __name__ == "__main__":
    sys.exit(main())
