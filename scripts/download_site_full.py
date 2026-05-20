import os
import re
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.request import Request, urlopen

START_URL = "https://www.evadyskova.eu/"
OUT_DIR = "/Users/igor.dysko/dev/workspaces/eva-new-web/reference/full-site"
ALLOWED_HOSTS = {"www.evadyskova.eu", "evadyskova.eu"}
UA = "Mozilla/5.0 (compatible; site-archiver/1.0)"

CSS_URL_RE = re.compile(r"url\(([^)]+)\)", re.IGNORECASE)


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_links = set()
        self.asset_links = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)

        # In-site page links
        if tag == "a" and "href" in attrs:
            self.html_links.add(attrs["href"])

        # Static assets used by the page
        for key in ("src", "href", "poster"):
            value = attrs.get(key)
            if value:
                self.asset_links.add(value)


def clean_url(url: str) -> str:
    url, _ = urldefrag(url)
    return url


def in_scope(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.netloc in ALLOWED_HOSTS


def local_path(url: str, is_html: bool) -> str:
    parsed = urlparse(url)
    path = parsed.path

    if not path or path.endswith("/"):
        path = path + "index.html"

    filename = os.path.basename(path)
    dirpath = os.path.dirname(path).lstrip("/")

    if is_html and not filename.lower().endswith((".html", ".htm")):
        filename += ".html"

    if parsed.query:
        safe_q = re.sub(r"[^a-zA-Z0-9._-]+", "_", parsed.query)
        stem, ext = os.path.splitext(filename)
        filename = f"{stem}__q_{safe_q}{ext or ('.html' if is_html else '')}"

    return os.path.join(OUT_DIR, parsed.netloc, dirpath, filename)


def fetch(url: str):
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=20) as response:
        content_type = (response.headers.get("Content-Type") or "").lower()
        data = response.read()
    return data, content_type


def find_css_assets(css_text: str) -> set[str]:
    matches = set()
    for raw in CSS_URL_RE.findall(css_text):
        value = raw.strip().strip('"\'')
        if value and not value.startswith("data:"):
            matches.add(value)
    return matches


def looks_like_html(url: str, content_type: str) -> bool:
    if "text/html" in content_type:
        return True
    path = urlparse(url).path.lower()
    if path.endswith((".html", ".htm", "/")):
        return True
    return path == ""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    html_seen = set()
    asset_seen = set()
    html_queue = deque([START_URL])
    asset_queue = deque()

    while html_queue:
        page_url = clean_url(html_queue.popleft())
        if page_url in html_seen or not in_scope(page_url):
            continue

        try:
            data, content_type = fetch(page_url)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip html] {page_url} -> {exc}")
            continue

        if not looks_like_html(page_url, content_type):
            continue

        html_seen.add(page_url)
        out_path = local_path(page_url, is_html=True)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as out_file:
            out_file.write(data)
        print(f"[html]  {page_url}")

        html_text = data.decode("utf-8", errors="ignore")
        parser = LinkParser()
        parser.feed(html_text)

        for href in parser.html_links:
            next_url = clean_url(urljoin(page_url, href))
            if in_scope(next_url):
                html_queue.append(next_url)

        for raw_asset in parser.asset_links:
            asset_url = clean_url(urljoin(page_url, raw_asset))
            if in_scope(asset_url):
                asset_queue.append(asset_url)

    while asset_queue:
        asset_url = clean_url(asset_queue.popleft())
        if asset_url in asset_seen or not in_scope(asset_url):
            continue
        if asset_url in html_seen:
            continue

        try:
            data, content_type = fetch(asset_url)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip asset] {asset_url} -> {exc}")
            continue

        if looks_like_html(asset_url, content_type):
            if asset_url not in html_seen:
                html_queue.append(asset_url)
            continue

        asset_seen.add(asset_url)
        out_path = local_path(asset_url, is_html=False)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as out_file:
            out_file.write(data)
        print(f"[asset] {asset_url}")

        # Parse CSS files to discover background images and fonts.
        if "text/css" in content_type or asset_url.lower().endswith(".css"):
            css_text = data.decode("utf-8", errors="ignore")
            for ref in find_css_assets(css_text):
                next_asset = clean_url(urljoin(asset_url, ref))
                if in_scope(next_asset):
                    asset_queue.append(next_asset)

    # Process any late HTML URLs discovered while downloading assets.
    while html_queue:
        page_url = clean_url(html_queue.popleft())
        if page_url in html_seen or not in_scope(page_url):
            continue
        try:
            data, content_type = fetch(page_url)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip html] {page_url} -> {exc}")
            continue
        if not looks_like_html(page_url, content_type):
            continue
        html_seen.add(page_url)
        out_path = local_path(page_url, is_html=True)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "wb") as out_file:
            out_file.write(data)
        print(f"[html]  {page_url}")

    print(f"Done. HTML: {len(html_seen)}, assets: {len(asset_seen)}")


if __name__ == "__main__":
    main()

