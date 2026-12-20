"""Data of mods that does not depend on their files"""
import re
import textwrap

from helper import get_mod_description, html_to_text, strip_tags

SUMMARY_LENGTH = 150

def get_page(mod):
    """Returns path of the page in directory of the mod repository, without extension"""
    return f'{mod["modType"]}/{mod["name"]}'

def get_description(mod):
    """Returns description as Markdown, in which headings fit into structure of the page"""
    description = get_mod_description(mod).replace("\r\n", "\n")
    if re.search(r"<br|<p\b", description):
        # line breaks of HTML are kept, and lists are converted to Markdown
        description = re.sub(r"^[ \t]*•[ \t]*", "\n- ", html_to_text(re.sub(r"</?b>", "**", description)), flags=re.MULTILINE)
        description = re.sub(r"(?<=\S)\n(?=\S)", "  \n", description)
    else:
        description = strip_tags(description)
    return re.sub(r"^#+[ \t]*(.+?)[ \t#]*$", r"#### \1", description, flags=re.MULTILINE).strip()

def get_summary(mod):
    """Returns start of the description as plain text"""
    text = re.sub(r"^#.*$", "", get_description(mod), flags=re.MULTILINE)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = " ".join(re.sub(r"[*`]|(?<!\w)_|_(?!\w)|^\s*- ", "", text, flags=re.MULTILINE).split())
    return textwrap.shorten(text, SUMMARY_LENGTH, placeholder=" …")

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

def get_translations(mod):
    """Returns progress in percent by language, or None if it is not known"""
    translations = {k.capitalize(): v.get("progress") for k, v in mod.items() if isinstance(v, dict) and "translations" in v}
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
