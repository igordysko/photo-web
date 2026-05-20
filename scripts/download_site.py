import os
import re
from collections import deque
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.request import Request, urlopen

START_URL = "https://www.evadyskova.eu/"
OUT_DIR = "/Users/igor.dysko/dev/workspaces/eva-new-web/reference/source-site"
ALLOWED_HOSTS = {"www.evadyskova.eu", "evadyskova.eu"}
UA = "Mozilla/5.0 (compatible; site-archiver/1.0)"


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()
        self.js = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "href" in attrs:
            self.links.add(attrs["href"])
        elif tag == "script" and "src" in attrs:
            self.js.add(attrs["src"])


def clean_url(url: str) -> str:
    url, _ = urldefrag(url)
    return url


def in_scope(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.netloc in ALLOWED_HOSTS


def is_html_candidate(url: str) -> bool:
    path = urlparse(url).path.lower()
    if path.endswith((
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".webp",
        ".svg",
        ".ico",
        ".bmp",
        ".tiff",
        ".avif",
        ".heic",
    )):
        return False
    return not path.endswith(".js")


def is_js(url: str) -> bool:
    return urlparse(url).path.lower().endswith(".js")


def local_path(url: str, is_html: bool) -> str:
    parsed = urlparse(url)
    path = parsed.path

    if not path or path.endswith("/"):
        path = path + "index.html"

    filename = os.path.basename(path)
    dirpath = os.path.dirname(path).lstrip("/")

    if is_html and not filename.lower().endswith((".html", ".htm")):
        filename = filename + ".html"

    if parsed.query:
        safe_q = re.sub(r"[^a-zA-Z0-9._-]+", "_", parsed.query)
        stem, ext = os.path.splitext(filename)
        filename = f"{stem}__q_{safe_q}{ext or ('.html' if is_html else '')}"

    return os.path.join(OUT_DIR, parsed.netloc, dirpath, filename)


def fetch(url: str):
    request = Request(url, headers={"User-Agent": UA})
    with urlopen(request, timeout=20) as response:
        content_type = (response.headers.get("Content-Type") or "").lower()
        data = response.read()
    return data, content_type


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    visited_html = set()
    visited_js = set()
    queue = deque([START_URL])

    while queue:
        current = clean_url(queue.popleft())

        if not in_scope(current) or current in visited_html or not is_html_candidate(current):
            continue

        try:
            data, content_type = fetch(current)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip html] {current} -> {exc}")
            continue

        path_l = urlparse(current).path.lower()
        if "text/html" not in content_type and not path_l.endswith((".html", ".htm", "/")):
            continue

        visited_html.add(current)
        html_out = local_path(current, is_html=True)
        os.makedirs(os.path.dirname(html_out), exist_ok=True)
        with open(html_out, "wb") as file:
            file.write(data)
        print(f"[html] {current}")

        parser = LinkParser()
        parser.feed(data.decode("utf-8", errors="ignore"))

        for href in parser.links:
            linked = clean_url(urljoin(current, href))
            if in_scope(linked) and is_html_candidate(linked):
                queue.append(linked)

        for script_src in parser.js:
            script_url = clean_url(urljoin(current, script_src))
            if not in_scope(script_url) or not is_js(script_url) or script_url in visited_js:
                continue

            try:
                js_data, _ = fetch(script_url)
            except Exception as exc:  # noqa: BLE001
                print(f"[skip js] {script_url} -> {exc}")
                continue

            visited_js.add(script_url)
            js_out = local_path(script_url, is_html=False)
            os.makedirs(os.path.dirname(js_out), exist_ok=True)
            with open(js_out, "wb") as file:
                file.write(js_data)
            print(f"[js]   {script_url}")

    print(f"Done. HTML files: {len(visited_html)}, JS files: {len(visited_js)}")


if __name__ == "__main__":
    main()

