#!/usr/bin/env python3
"""Check site/: it loads nothing from another host, runs no script and so can set
no cookie, its local links resolve, and every page is in the sitemap."""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://bananatruck.github.io/nerv-fieldnotes/"
POLICY = (
    "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "base-uri 'none'; form-action 'none'"
)
site = Path(sys.argv[1] if len(sys.argv) > 1 else "site")
errors = []


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def exists(target):
    file = target.split("#")[0]
    return file in ("", "./") or (site / file).is_file()


sitemap = (site / "sitemap.xml").read_text()
for path in sorted(site.glob("*.html")):
    page = Page()
    page.feed(path.read_text())
    url = BASE + ("" if path.name == "index.html" else path.name)
    ids = {attrs.get("id") for _, attrs in page.tags}

    def check(ok, message):
        if not ok:
            errors.append(f"{path.name}: {message}")

    check(any(a.get("content") == POLICY for _, a in page.tags), "content security policy")
    check(("link", {"rel": "canonical", "href": url}) in page.tags, "canonical URL")
    check(f"<loc>{url}</loc>" in sitemap, "missing from the sitemap")
    check(sum(tag == "h1" for tag, _ in page.tags) == 1, "needs exactly one h1")
    for tag, attrs in page.tags:
        check(tag not in ("iframe", "form", "object", "embed"), f"<{tag}>")
        check(not any(name == "style" or name.startswith("on") for name in attrs), f"inline code on <{tag}>")
        if tag == "script":
            check(attrs.get("type") == "application/ld+json", "runs a script")
        if tag == "link" and attrs.get("rel") != "canonical":
            check(exists(attrs["href"]), f"loads {attrs['href']}")
        for name in ("src", "srcset"):
            if name in attrs:
                check(exists(attrs[name]), f"loads {attrs[name]}")
        if tag == "a":
            href = attrs["href"]
            if href.startswith("#"):
                check(href[1:] in ids, f"no target for {href}")
            else:
                check(href.startswith("https://") or exists(href), f"broken link {href}")

css = (site / "styles.css").read_text()
for target in re.findall(r'url\("?([^")]+)', css) + re.findall(r"@import\s+(\S+)", css):
    if not exists(target):
        errors.append(f"styles.css: loads {target}")

print("\n".join(errors) or "site ok")
sys.exit(bool(errors))
