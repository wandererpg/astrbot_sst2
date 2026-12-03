import html
import json
import re
import xml.etree.ElementTree as ET
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .lexicon import contains, find_entries, public_term


BILI_API = "https://api.bilibili.com/x/web-interface/search/type"
BING_SEARCH = "https://www.bing.com/search"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
SOURCE_PATHS = {
    "www.bilibili.com": r"/video/BV[0-9A-Za-z]{10}/?",
    "www.233leyuan.com": r"/post-detail/[0-9]+/?",
    "tieba.baidu.com": r"/p/[0-9]+/?",
    "steamcommunity.com": r"/(?:app/2868840|app/646570)/(?:discussions|eventcomments)/[0-9/]+/?",
    "www.taptap.cn": r"/(?:moment|topic)/[0-9]+/?",
    "sts.huijiwiki.com": r"/wiki/[^?#]+",
    "slayspiredb.com": r"/zh-hans/[^?#]+",
    "www.gamersky.com": r"/news/[0-9/]+\.shtml",
}
SPIRE_TITLE = re.compile(r"尖塔|爬塔|slay\s*the\s*spire|\bsts2?\b|安东尼|东尼|鸡煲|塔二", re.I)
TAGS = re.compile(r"<[^>]*>")
BODY_LIMIT = 256_000


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, *, referer=""):
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    if referer:
        headers["Referer"] = referer
    with build_opener(NoRedirects()).open(Request(url, headers=headers), timeout=5) as response:
        body = response.read(BODY_LIMIT + 1)
    if len(body) > BODY_LIMIT:
        raise ValueError("公开搜索结果超过大小限制")
    return body


def clean(value, size):
    value = html.unescape(TAGS.sub("", str(value or "")))
    return " ".join(value.split())[:size]


def bilibili_results(term):
    seen = set()
    for keyword in (f"杀戮尖塔 {term}", f"尖塔梗 {term}"):
        query = urlencode({"search_type": "video", "keyword": keyword, "page_size": 10})
        data = json.loads(fetch(f"{BILI_API}?{query}", referer="https://www.bilibili.com/"))
        if data.get("code") != 0:
            raise ValueError("B 站搜索暂不可用")
        found_any = False
        for row in (data.get("data") or {}).get("result") or []:
            if not isinstance(row, dict):
                continue
            video = str(row.get("bvid", ""))
            if video in seen or not re.fullmatch(r"BV[0-9A-Za-z]{10}", video):
                continue
            seen.add(video)
            found_any = True
            yield {
                "title": clean(row.get("title"), 140),
                "snippet": clean(row.get("description"), 240),
                "author": clean(row.get("author"), 48),
                "url": f"https://www.bilibili.com/video/{video}/",
            }
        if found_any:
            break


def bing_results(term):
    query = urlencode({"format": "rss", "q": f'杀戮尖塔 "{term}"'})
    root = ET.fromstring(fetch(f"{BING_SEARCH}?{query}"))
    for item in root.findall("./channel/item"):
        parts = urlsplit(item.findtext("link", ""))
        allowed = SOURCE_PATHS.get(parts.netloc.lower())
        if parts.scheme not in {"http", "https"} or not allowed or not re.fullmatch(allowed, parts.path):
            continue
        yield {
            "title": clean(item.findtext("title"), 140),
            "snippet": clean(item.findtext("description"), 240),
            "url": urlunsplit(("https", parts.netloc.lower(), parts.path, "", "")),
        }


def search_public(query):
    term = public_term(query)
    if not term:
        return {"status": "invalid_term", "message": "请使用简短的梗名或关键词。"}
    entries = find_entries(term, exact=True)
    references = list(dict.fromkeys(url for entry in entries for url in entry.get("sources", [])))
    aliases = tuple(alias for entry in entries for alias in entry.get("aliases", []))
    terms = (term, *aliases)
    hits = {}
    available = False
    for provider in (bilibili_results, bing_results):
        try:
            for row in provider(term):
                content = f'{row["title"]} {row["snippet"]}'
                known_source = row["url"] in references
                if known_source or (SPIRE_TITLE.search(content) and any(contains(content, name) for name in terms)):
                    hits[row["url"]] = row
                if len(hits) >= 5:
                    break
            available = True
        except (URLError, OSError, ValueError, AttributeError, TypeError, ET.ParseError):
            continue
        if len(hits) >= 5:
            break
    return {
        "status": "found" if hits else ("no_match" if available else "unavailable"),
        "term": term,
        "results": list(hits.values()),
        "local_references": references,
        "note": "标题和摘要是未经核实的公开搜索线索，口语化总结即可，区分常见用法和最早出处。",
        "search_links": [
            "https://search.bilibili.com/all?" + urlencode({"keyword": f"杀戮尖塔 {term}"}),
            BING_SEARCH + "?" + urlencode({"q": f'杀戮尖塔 "{term}"'}),
        ],
    }
