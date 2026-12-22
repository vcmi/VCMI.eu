"""Numbers of downloads from the sources of VCMI, which are shown on the download page"""
import json
import logging
import os
import re
import urllib.request

import yaml

log = logging.getLogger('VCMI')

GITHUB_RELEASES_URL = "https://api.github.com/repos/vcmi/vcmi/releases?per_page=100&page={}"
GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=is.xyz.vcmi&hl=en"
FLATHUB_URL = "https://flathub.org/api/v2/stats/eu.vcmi.VCMI"
HOMEBREW_URL = "https://formulae.brew.sh/api/cask/vcmi.json"
LAUNCHPAD_URL = "https://api.launchpad.net/1.0/~vcmi/+archive/ubuntu/{}?ws.op=getPublishedBinaries&binary_name=vcmi&exact_match=true&status=Published&ws.size=300"
PPAS = ["ppa", "vcmi-latest"]
TIMEOUT_SECONDS = 30

def fetch(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; VCMI website build)"} | (headers or {}))
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read().decode("utf-8")

def get_github_downloads():
    """Downloads of all releases, without files with debug symbols"""
    # the limit of requests without token is shared by all builds on the same server
    headers = {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]} if os.environ.get("GITHUB_TOKEN") else {}
    total = 0
    for page in range(1, 100):
        releases = json.loads(fetch(GITHUB_RELEASES_URL.format(page), headers))
        if not releases:
            return total
        total += sum(x["download_count"] for release in releases for x in release["assets"] if not x["name"].startswith("pdb"))
    return total

def get_google_play_downloads():
    """Rounded number of the store page, e.g. 500K+. The store has no interface for it"""
    match = re.search(r">([\d.,]+[KMB]?\+)</div><div[^>]*>Downloads<", fetch(GOOGLE_PLAY_URL))
    return match[1] if match else None

def get_launchpad_downloads():
    """Downloads of the builds that are published at the moment. Older builds would need thousands of requests"""
    total = 0
    for ppa in PPAS:
        for binary in json.loads(fetch(LAUNCHPAD_URL.format(ppa)))["entries"]:
            total += int(fetch(binary["self_link"] + "?ws.op=getDownloadCount"))
    return total

SOURCES = [
    ("GitHub", "downloads of all releases", get_github_downloads),
    ("Google Play", "downloads", get_google_play_downloads),
    ("Flathub", "installs", lambda: json.loads(fetch(FLATHUB_URL))["installs_total"]),
    ("Homebrew", "installs in the last year", lambda: json.loads(fetch(HOMEBREW_URL))["analytics"]["install"]["365d"]["vcmi"]),
    ("Ubuntu PPA", "downloads of the current builds", get_launchpad_downloads)
]

def build_download_stats(path="docs/download.md"):
    """Adds the numbers to the metadata of the download page. Sources that do not respond are left out"""
    stats = []
    for name, description, function in SOURCES:
        try:
            value = function()
        except Exception:
            log.exception('failed to get downloads from ' + name)
            continue
        if value:
            stats.append({"name": name, "value": f"{value:,}" if isinstance(value, int) else value, "description": description})

    with open(path, encoding="utf-8") as file:
        _, front_matter, content = file.read().split("---\n", 2)
    meta = yaml.safe_load(front_matter) | {"stats": stats}
    with open(path, "w", encoding="utf-8") as file:
        file.write(f"---\n{yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)}---\n{content}")
