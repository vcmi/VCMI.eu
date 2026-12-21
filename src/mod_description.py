"""Data of mods that does not depend on their files"""
import html
import re
import textwrap

import nh3
from markdown_it import MarkdownIt

from helper import get_mod_description, strip_tags

SUMMARY_LENGTH = 150
BULLET = "[•●▪]"
HTML_PATTERN = re.compile(r"</?(a|b|br|code|div|em|h[1-6]|i|li|ol|p|span|strong|table|u|ul)\b[^>]*>", re.IGNORECASE)
ALLOWED_TAGS = {"a", "b", "blockquote", "br", "code", "em", "h3", "h4", "hr", "i", "li", "ol", "p", "pre", "s", "strong", "table", "tbody", "td", "th", "thead", "tr", "u", "ul"}

def get_page(mod):
    """Returns path of the page in directory of the mod repository, without extension"""
    return f'{mod["modType"]}/{mod["name"]}'

def get_description(mod):
    """Returns description as safe HTML. Mods use HTML, Markdown or plain text, as in the launcher"""
    text = get_mod_description(mod).replace("\r\n", "\n").strip()
    result = read_html(text) if HTML_PATTERN.search(text) else read_markdown(text)

    # name of the mod is already the title of the page, and its sections are headings of level 2
    heading = re.match(r"\s*<h[1-6][^>]*>(.*?)</h[1-6]>", result, flags=re.DOTALL | re.IGNORECASE)
    if heading and to_plain_text(heading[1]).lower() == mod["name"].lower():
        result = result[heading.end():]
    result = re.sub(r"(</?)h([1-6])\b", lambda x: f'{x[1]}h{3 if x[2] in "12" else 4}', result, flags=re.IGNORECASE)
    return nh3.clean(result, tags=ALLOWED_TAGS, attributes={"a": {"href"}}, url_schemes={"http", "https"}, link_rel=None).strip()

def read_html(text):
    if not re.search(r"<(ul|ol)\b", text, flags=re.IGNORECASE):
        # lists that only consist of line breaks and bullets. Bullets inside of a line are separators
        intro, *items = re.split(rf"(?:^|(?:<br\s*/?>\s*)+){BULLET}\s*", text)
        if items:
            items = [re.sub(r"(<br\s*/?>|\s)+$", "", x) for x in items]
            text = intro + "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"
    return re.sub(r"(<br\s*/?>\s*){3,}", "<br><br>", text)

def read_markdown(text):
    text = re.sub(rf"^[ \t]*{BULLET}[ \t]*", "- ", text, flags=re.MULTILINE)
    text = re.sub(r"(?<![(<\"'=\[\]])\bhttps?://[^\s<>]+[^\s<>.,;:!?)]", lambda x: f"<{x[0]}>", text)
    # images are not supported in descriptions
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    return MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"]).render(text)

def to_plain_text(text):
    """Returns text of HTML without tags"""
    return " ".join(html.unescape(strip_tags(re.sub(r"<(br|/p|/li|/td|/th|/h\d|ul|ol|table)\b", r" <\1", text))).split())

def get_summary(mod):
    """Returns start of the description as plain text"""
    text = re.sub(r"<(h3|h4|pre|table)>.*?</\1>", " ", get_description(mod), flags=re.DOTALL)
    # text before the first list is usually sufficient, and items of lists are difficult to read in a single line
    intro = to_plain_text(re.split(r"<[uo]l>", text)[0])
    return textwrap.shorten(intro if len(intro) > 40 else to_plain_text(text), SUMMARY_LENGTH, placeholder=" …").removesuffix(":")

def get_authors(mod):
    author = mod["author"] if isinstance(mod.get("author"), list) else [mod.get("author") or ""]
    return strip_tags(", ".join(author))

def get_contact_url(mod):
    """Returns None if the contact is not a web address. Others are not shown, since they are often private email addresses"""
    contact = (mod.get("contact") or "").strip()
    if re.fullmatch(r"(https?://)?[\w.-]+\.[a-z]{2,}(/\S*)?", contact):
        return contact if contact.startswith("http") else "https://" + contact
    return None

def get_repository_url(mod):
    # https://github.com/<owner>/<repository>
    return "/".join(mod["download"].split("/")[:5])

LANGUAGE_NAMES = {"tchinese": "Traditional Chinese"}

def get_language_name(language):
    return LANGUAGE_NAMES.get(language, language.capitalize())

def get_languages(mod):
    """Returns IDs of the languages that the mod can be played in, e.g. ["english", "polish"]"""
    language = mod.get("language") if isinstance(mod.get("language"), str) else "english"
    return sorted({language} | {k for k, v in mod.items() if isinstance(v, dict) and "translations" in v})

def get_translations(mod):
    """Returns progress in percent by language, or None if it is not known"""
    translations = {get_language_name(k): v.get("progress") if isinstance(v.get("progress"), (int, float)) else None for k, v in mod.items() if isinstance(v, dict) and "translations" in v}
    return dict(sorted(translations.items(), key=lambda x: (-(x[1] or 0), x[0])))

def parse_version(text):
    """Returns first version number of the text as list, e.g. [1, 30] for 'v1.30 (10/11/2026)'"""
    match = re.search(r"\d+(\.\d+)*", text)
    return [int(x) for x in match[0].split(".")] if match else []

def get_changelog(mod):
    """Returns changes by version, newest first as in the launcher. Order in mod.json is different in every mod"""
    changelog = mod.get("changelog")
    if not isinstance(changelog, dict):
        return {}
    versions = sorted(changelog, key=parse_version, reverse=True)
    return {x: [str(line) for line in changelog[x]] for x in versions if isinstance(changelog[x], list)}
