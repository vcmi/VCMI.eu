import os
import re

from templating import write_page

POSTS_PATH = "blog/posts"
ABBREVIATIONS = ["AI", "GUI", "H3", "HD", "RMG", "UI", "VCMI", "WoG"]

def build_changelog(text):
    """text -- changelog of VCMI, in which every version is a heading such as '1.7.4 -> 1.7.5' or '0.96 -> 0.97 (Nov 01 2014)'"""
    parts = re.split(r"^## +(.+?)\s*$", text, flags=re.MULTILINE)
    releases = [read_release(title, content) for title, content in zip(parts[1::2], parts[2::2])]

    series = {}
    for release in releases:
        series.setdefault(release["series"], release["id"])

    write_page("docs/ChangeLog.md", "changelog.md.jinja", "Changelog", "Changes in all versions of VCMI", {
        "template": "changelog.html",
        "hide": ["navigation", "toc"],
        "oldest_year": min(re.findall(r"\b(?:19|20)\d\d\b", " ".join(x["note"] or "" for x in releases)), default=None)
    }, releases=releases, series=series)

def read_release(title, content):
    match = re.fullmatch(r"(?:(\S+) *->? *)?(\S+)(?: +\((.*)\))?", title)
    previous, version, note = match.groups() if match else (None, title, None)
    post = f"{POSTS_PATH}/vcmi-{version}-release.md"
    return {
        # same as ID that was created from the heading, since there may be links to it
        "id": re.sub(r"[-\s]+", "-", re.sub(r"[^\w\s-]", "", title).strip().lower()),
        "version": version,
        "previous": previous,
        "note": note,
        "series": get_series(version),
        "is_major": bool(re.fullmatch(r"\d+\.\d+\.0", version)),
        "count": len(re.findall(r"^[*-] ", content, flags=re.MULTILINE)),
        "post": post if os.path.exists(os.path.join("docs", post)) else None,
        "content": re.sub(r"^(###+) +(.+?)\s*$", lambda x: f"{x[1]} {format_heading(x[2])}", content, flags=re.MULTILINE).strip()
    }

def get_series(version):
    """Returns e.g. 1.7 for 1.7.5. All versions before 1.0 are one series"""
    match = re.match(r"([1-9]\d*\.\d+)", version)
    return match[1] if match else "0.x"

def format_heading(text):
    """Old versions have headings in capital letters"""
    if not text.isupper() or text in ABBREVIATIONS:
        return text
    abbreviations = {x.upper(): x for x in ABBREVIATIONS}
    text = " ".join(abbreviations.get(x, x.lower()) for x in text.split())
    return text[0].upper() + text[1:]
