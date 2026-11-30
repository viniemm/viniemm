"""Refresh the auto-updated sections of README.md.

- building: most recently pushed public repos (from the GitHub API)
- writing:  latest posts from the viniemm.com RSS feed

Standard library only. Set GITHUB_TOKEN to avoid API rate limits.
"""

import json
import os
import pathlib
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

USER = "viniemm"
FEED_URL = "https://viniemm.com/rss.xml"
SKIP_REPOS = {USER, f"{USER}.github.io"}
N_BUILDING = 5
N_WRITING = 5

ROOT = pathlib.Path(__file__).parent.resolve()


def get(url, accept="application/json"):
    headers = {"Accept": accept, "User-Agent": f"{USER}-readme-bot"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
        return r.read()


def replace_section(content, marker, chunk):
    pattern = re.compile(rf"<!-- {marker} starts -->.*?<!-- {marker} ends -->", re.DOTALL)
    return pattern.sub(lambda _: f"<!-- {marker} starts -->\n{chunk}\n<!-- {marker} ends -->", content)


def fetch_building():
    repos = json.loads(get(f"https://api.github.com/users/{USER}/repos?type=owner&sort=pushed&per_page=50"))
    repos = [
        r for r in repos
        if not r["fork"] and not r["archived"] and not r["private"] and r["name"] not in SKIP_REPOS
    ][:N_BUILDING]
    lines = []
    for r in repos:
        desc = (r["description"] or "").strip()
        line = f"* [**{r['name']}**]({r['html_url']})"
        if desc:
            line += f": {desc}"
        line += f" · updated {r['pushed_at'][:10]}"
        lines.append(line)
    return "\n".join(lines) or "* Nothing public yet. Check back soon."


def fetch_writing():
    try:
        root = ET.fromstring(get(FEED_URL, accept="application/rss+xml"))
        items = root.findall("./channel/item")[:N_WRITING]
    except Exception as e:  # feed not live yet, or temporarily down
        print(f"writing feed unavailable: {e}")
        items = []
    lines = []
    for item in items:
        title = item.findtext("title", "").strip()
        link = item.findtext("link", "").strip()
        pub = item.findtext("pubDate")
        date = parsedate_to_datetime(pub).strftime("%Y-%m-%d") if pub else ""
        lines.append(f"* [{title}]({link})" + (f" · {date}" if date else ""))
    return "\n".join(lines) or "* First posts are on the way at [viniemm.com](https://viniemm.com)."


if __name__ == "__main__":
    path = ROOT / "README.md"
    readme = path.read_text()
    readme = replace_section(readme, "building", fetch_building())
    readme = replace_section(readme, "writing", fetch_writing())
    path.write_text(readme)
    print(readme)
