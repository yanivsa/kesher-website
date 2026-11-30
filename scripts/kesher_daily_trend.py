"""Read a pre-researched daily article from an owner-authored, non-triggering issue.

The existing daily publisher remains the sole dispatch owner. Trend signals are
editorial inputs, not proof of any news claim. This module never creates issues,
dispatches workflows, fetches arbitrary source URLs, or grants release approval.
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

SCHEMA = "kesher-trend-brief-v1"
MAX_BODY = 60000
ARTICLE_FIELDS = {
    "title", "category", "subcategory", "tags", "serviceUrl", "serviceLabel",
    "excerpt", "directAnswer", "evidence", "content", "primaryKeyword", "imageAlt",
}
CATEGORIES = {"ייעוץ זוגי", "הדרכת הורים", "הנחיית הורים", "גישור", "גישור משפחתי"}
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){2,6}")
PUBMED_RE = re.compile(r"https://pubmed\.ncbi\.nlm\.nih\.gov/[0-9]+/?")
ALLOWED_TAGS = {"p", "h3", "ul", "ol", "li", "strong", "em", "blockquote", "a"}


def normalized(value):
    return " ".join(str(value or "").casefold().split())


def valid_https(url):
    if not isinstance(url, str) or len(url) > 2048:
        return False
    try:
        parsed = urlsplit(url)
        return parsed.scheme == "https" and bool(parsed.hostname) and not (
            parsed.username or parsed.password or parsed.port not in (None, 443)
        ) and not re.search(r"[\s<>\\]", url)
    except ValueError:
        return False


class ArticleHTML(HTMLParser):
    def __init__(self, allowed_links):
        super().__init__(convert_charrefs=True)
        self.allowed_links = allowed_links
        self.links = set()
        self.text = []
        self.headings = 0

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            raise ValueError("TREND_HTML_TAG")
        if tag == "a":
            if len(attrs) != 1 or attrs[0][0] != "href" or attrs[0][1] not in self.allowed_links:
                raise ValueError("TREND_HTML_LINK")
            self.links.add(attrs[0][1])
        elif attrs:
            raise ValueError("TREND_HTML_ATTRIBUTE")
        if tag == "h3":
            self.headings += 1

    def handle_endtag(self, tag):
        if tag not in ALLOWED_TAGS:
            raise ValueError("TREND_HTML_TAG")

    def handle_startendtag(self, tag, attrs):
        raise ValueError("TREND_HTML_SELF_CLOSING")

    def handle_data(self, value):
        self.text.append(value)

    def handle_comment(self, data):
        raise ValueError("TREND_HTML_COMMENT")

    def handle_decl(self, decl):
        raise ValueError("TREND_HTML_DECL")

    def handle_pi(self, data):
        raise ValueError("TREND_HTML_PI")


def _strict_json(raw):
    """Reject ambiguous provider or editorial JSON, including nested duplicate keys."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("TREND_DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    def invalid_constant(_):
        raise ValueError("TREND_INVALID_JSON_CONSTANT")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


def parse_issue(issue, slot, posts):
    target = date.fromisoformat(slot)
    if issue.get("title") != f"[TrendBrief] {slot}" or issue.get("state") != "open":
        raise ValueError("TREND_ISSUE_IDENTITY")
    if issue.get("author_association") != "OWNER" or (issue.get("user") or {}).get("login") != "yanivsa":
        raise ValueError("TREND_ISSUE_OWNER")
    created = datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00")).astimezone(ZoneInfo("Asia/Jerusalem")).date()
    if not target - timedelta(days=1) <= created <= target:
        raise ValueError("TREND_ISSUE_STALE")
    body = issue.get("body")
    if not isinstance(body, str) or len(body.encode("utf-8")) > MAX_BODY:
        raise ValueError("TREND_BODY_SIZE")
    data = _strict_json(body)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or data.get("slot") != slot:
        raise ValueError("TREND_PACKET_SCHEMA")
    research = data.get("research")
    if not isinstance(research, dict) or not str(research.get("relevance") or "").strip():
        raise ValueError("TREND_RELEVANCE")
    mode = research.get("selection_mode", "trend")
    backlog_id = None
    backlog_entry = None
    if mode == "editorial_backlog":
        backlog_id = research.get("backlog_id")
        catalog = _strict_json((Path(__file__).resolve().parents[1] / "docs" / "kesher-editorial-backlog.json").read_text(encoding="utf-8"))
        if not isinstance(backlog_id, str):
            raise ValueError("EDITORIAL_BACKLOG_ID")
        backlog_entry = next((row for row in catalog["entries"] if row["id"] == backlog_id), None)
        if not backlog_entry:
            raise ValueError("EDITORIAL_BACKLOG_ID")
        connection = research.get("core_connection")
        if not isinstance(connection, str) or len(connection.strip()) < 25:
            raise ValueError("EDITORIAL_CORE_CONNECTION")
        if any(p.get("editorialBacklogId") == backlog_id for p in posts):
            raise ValueError("EDITORIAL_BACKLOG_USED")
        check = research.get("trend_check")
        sources = check.get("sources") if isinstance(check, dict) else None
        if not isinstance(check, dict) or check.get("outcome") != "no_relevant_verified_trend" or not isinstance(sources, list) or not 2 <= len(sources) <= 8 or not all(valid_https(u) for u in sources):
            raise ValueError("EDITORIAL_TREND_CHECK")
        domains = {urlsplit(u).hostname.removeprefix("www.") for u in sources}
        if len(domains) < 2 or not any(d in {"reddit.com", "trends.google.com"} for d in domains):
            raise ValueError("EDITORIAL_TREND_CHECK")
        if research.get("trend_signal") is not None or research.get("news") != []:
            raise ValueError("EDITORIAL_BACKLOG_MUST_NOT_CLAIM_TREND")
        news = []
    elif mode == "trend":
        signal = research.get("trend_signal")
        if not isinstance(signal, dict) or not valid_https(signal.get("url")) or not str(signal.get("description") or "").strip():
            raise ValueError("TREND_SIGNAL")
        news = research.get("news")
        if not isinstance(news, list) or not 2 <= len(news) <= 8:
            raise ValueError("TREND_NEWS_COUNT")
    else:
        raise ValueError("TREND_SELECTION_MODE")
    news_urls = set()
    hosts = set()
    for row in news:
        if not isinstance(row, dict) or not valid_https(row.get("url")) or not str(row.get("title") or "").strip():
            raise ValueError("TREND_NEWS_SOURCE")
        published = date.fromisoformat(row["published_date"])
        if not target - timedelta(days=7) <= published <= target:
            raise ValueError("TREND_NEWS_STALE")
        news_urls.add(row["url"])
        hosts.add(urlsplit(row["url"]).hostname.removeprefix("www."))
    if mode == "trend" and len(hosts) < 2:
        raise ValueError("TREND_NEWS_INDEPENDENCE")
    article = data.get("article")
    if not isinstance(article, dict):
        raise ValueError("TREND_ARTICLE")
    slug = article.get("slug")
    if not isinstance(slug, str) or not SLUG_RE.fullmatch(slug):
        raise ValueError("TREND_SLUG")
    if article.get("category") not in CATEGORIES:
        raise ValueError("TREND_CATEGORY")
    if backlog_entry and article.get("category") != backlog_entry.get("core_category"):
        raise ValueError("EDITORIAL_CORE_CATEGORY")
    keyword = normalized(article.get("primaryKeyword"))
    if not keyword or not re.search(r"[\u0590-\u05ff]", keyword) or keyword not in normalized(article.get("title")):
        raise ValueError("TREND_KEYWORD")
    existing = {str(p.get("slug") or p.get("id") or "") for p in posts}
    if slug in existing or any(
        normalized(p.get("primaryKeyword")) == keyword or
        normalized(p.get("title")) == normalized(article.get("title")) for p in posts
    ):
        raise ValueError("TREND_DUPLICATE")
    if not all(isinstance(article.get(k), str) and article[k].strip() for k in ARTICLE_FIELDS - {"tags", "evidence"}):
        raise ValueError("TREND_ARTICLE_FIELDS")
    if not isinstance(article.get("tags"), list) or not all(isinstance(t, str) for t in article["tags"]):
        raise ValueError("TREND_TAGS")
    evidence = article.get("evidence")
    if not isinstance(evidence, list) or not evidence or not all(
        isinstance(e, dict) and valid_https(e.get("url")) for e in evidence
    ) or not any(PUBMED_RE.fullmatch(e["url"]) for e in evidence):
        raise ValueError("TREND_ACADEMIC_EVIDENCE")
    service = article["serviceUrl"]
    # The reviewed mediation service exists independently of the article catalog.
    # A first article in this category must not depend on a previous article.
    # Keep all other service checks unchanged and deny cross-category aliases.
    mediation = article["category"] in {"גישור", "גישור משפחתי"}
    service_matches = (service == "/services/mediation" if mediation else
        any(p.get("serviceUrl") == service and p.get("category") == article["category"] for p in posts))
    if not re.fullmatch(r"/services/[a-z0-9-]+", service) or not service_matches:
        raise ValueError("TREND_SERVICE")
    internal = {f"/blog/{s}" for s in existing if s}
    source_links = news_urls | {e["url"] for e in evidence}
    html = ArticleHTML(internal | {service} | source_links)
    html.feed(article["content"])
    html.close()
    words = " ".join(html.text).split()
    if not 1000 <= len(words) <= 1100 or html.headings < 5:
        raise ValueError("TREND_ARTICLE_LENGTH")
    if keyword not in normalized(" ".join(words[:100])):
        raise ValueError("TREND_KEYWORD_OPENING")
    if len(html.links & internal) < 3 or service not in html.links or not news_urls <= html.links:
        raise ValueError("TREND_REQUIRED_LINKS")
    if backlog_id and len(html.links & {e["url"] for e in evidence}) < 2:
        raise ValueError("EDITORIAL_BACKLOG_REQUIRED_EVIDENCE_LINKS")
    post = {k: article[k] for k in ARTICLE_FIELDS}
    if backlog_id:
        post["editorialBacklogId"] = backlog_id
    post.update(id=slug, slug=slug, date=slot, updatedAt=slot, author="שירה סהרוני",
                controllerManaged=True, image=f"/images/generated/blog/{slug}.jpg",
                imageProvider="CuratedEditorial", imageIsFallback=False)
    from scripts.kesher_cloud_article_generator import validate_article_candidate
    validate_article_candidate(post)
    from scripts.kesher_editorial_quality import candidate_errors
    editorial_errors = candidate_errors(post, posts)
    if editorial_errors:
        raise ValueError(f"EDITORIAL_QUALITY_HOLD: {editorial_errors}")
    return post


def select_from_issues(issues, slot, posts):
    candidates = [i for i in issues if i.get("title") == f"[TrendBrief] {slot}" and "pull_request" not in i]
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError("TREND_PACKET_AMBIGUOUS")
    return candidates[0]["number"], parse_issue(candidates[0], slot, posts)


MAX_ISSUE_PAGES = 10
ISSUE_PAGE_SIZE = 100
MAX_ISSUE_PAGE_BYTES = 8 * 1024 * 1024


ISSUE_REPOSITORY_URL = "https://api.github.com/repos/yanivsa/kesher-website"
# Deliberately accept the bounded GitHub pagination subset, not arbitrary Link
# parameters. Unknown/malformed headers cause a hold rather than a false end.
_LINK = re.compile(r'\s*<[^<>\r\n]+>\s*;\s*rel\s*=\s*(?:"([A-Za-z]+(?:[ \t]+[A-Za-z]+)*)"|([A-Za-z]+))\s*(,|$)', re.IGNORECASE)


def _has_next_link(headers):
    values = headers.get_all("Link", [])
    if not values:
        return False
    raw = ",".join(values)
    if not raw or len(raw) > 16384 or "\r" in raw or "\n" in raw:
        raise ValueError("TREND_ISSUE_LINK_INVALID")
    pos = 0
    relations = set()
    while pos < len(raw):
        match = _LINK.match(raw, pos)
        if not match:
            raise ValueError("TREND_ISSUE_LINK_INVALID")
        for relation in (match.group(1) or match.group(2)).lower().split():
            if relation not in {"next", "prev", "first", "last"} or relation in relations:
                raise ValueError("TREND_ISSUE_LINK_INVALID")
            relations.add(relation)
        pos = match.end()
        if match.group(3) and not raw[pos:].strip():
            raise ValueError("TREND_ISSUE_LINK_INVALID")
    return "next" in relations


class _RejectIssueRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the authenticated request, even to a same-host redirect.
        raise ValueError("TREND_ISSUE_REDIRECT")


def _open_issue_page(request, timeout):
    return urllib.request.build_opener(_RejectIssueRedirect()).open(request, timeout=timeout)


def _read_issue_inventory(client):
    """Read all bounded pages from the exact repository, never follow an arbitrary Link URL."""
    if client.base_url != ISSUE_REPOSITORY_URL:
        raise ValueError("TREND_ISSUE_REPOSITORY")
    seen = set()
    rows = []
    for page in range(1, MAX_ISSUE_PAGES + 1):
        request = urllib.request.Request(
            client.base_url + f"/issues?state=open&sort=created&direction=desc&per_page={ISSUE_PAGE_SIZE}&page={page}",
            headers=client._headers(),
        )
        with _open_issue_page(request, timeout=15) as response:
            if response.status != 200:
                raise ValueError("TREND_ISSUE_HTTP_STATUS")
            raw = response.read(MAX_ISSUE_PAGE_BYTES + 1)
            has_next = _has_next_link(response.headers)
        if len(raw) > MAX_ISSUE_PAGE_BYTES:
            raise ValueError("TREND_ISSUE_LIST_TOO_LARGE")
        batch = _strict_json(raw)
        if not isinstance(batch, list) or len(batch) > ISSUE_PAGE_SIZE:
            raise ValueError("TREND_ISSUE_LIST")
        for row in batch:
            if (not isinstance(row, dict) or type(row.get("number")) is not int
                    or row["number"] <= 0 or row.get("state") != "open"
                    or not isinstance(row.get("title"), str)):
                raise ValueError("TREND_ISSUE_LIST")
            if row["number"] in seen:
                raise ValueError("TREND_ISSUE_INVENTORY_CHANGED")
            seen.add(row["number"])
            rows.append(row)
        if has_next and len(batch) != ISSUE_PAGE_SIZE:
            raise ValueError("TREND_ISSUE_INVENTORY_INCOMPLETE")
        # Even without Link, a full page could hide another packet; read the
        # next numbered page. A short final page is the terminal observation.
        if not has_next and len(batch) < ISSUE_PAGE_SIZE:
            return rows
    raise ValueError("TREND_ISSUE_INVENTORY_LIMIT")


def load_daily_trend(client, slot, posts):
    """Bounded read of a stable open issue inventory; ambiguous or incomplete is a hold."""
    first = _read_issue_inventory(client)
    second = _read_issue_inventory(client)
    # Include exact body, owner, date and title of matching packets. Any
    # change to membership or ordering makes offset pagination untrustworthy.
    if [r["number"] for r in first] != [r["number"] for r in second]:
        raise ValueError("TREND_ISSUE_INVENTORY_CHANGED")
    def packets(rows):
        return [r for r in rows if r["title"] == f"[TrendBrief] {slot}" and "pull_request" not in r]
    if packets(first) != packets(second):
        raise ValueError("TREND_PACKET_CHANGED")
    return select_from_issues(second, slot, posts)
