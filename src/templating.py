import os
import re

import material
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup, escape

ICONS_PATH = os.path.join(os.path.dirname(material.__file__), "templates/.icons")

def read_icon(name):
    """Returns icon of the theme as SVG, e.g. 'material/castle'"""
    with open(os.path.join(ICONS_PATH, name + ".svg"), encoding="utf-8") as file:
        return Markup(re.sub(r"<!--.*?-->", "", file.read()))

def compact(text):
    """HTML in Markdown must not contain empty or indented lines. Line breaks of preformatted text are kept as entities"""
    parts = re.split(r"(<pre\b.*?</pre>)", str(text), flags=re.DOTALL | re.IGNORECASE)
    parts = [x.replace("\n", "&#10;") if i % 2 else x for i, x in enumerate(parts)]
    return Markup("\n".join(x.strip() for x in "".join(parts).splitlines() if x.strip()))

def markdown_text(text):
    """Escapes text that is placed in Markdown, e.g. in a heading, so that it is shown as it is"""
    text = re.sub(r"([\\`*_{}\[\]()#+\-.!])", r"\\\1", " ".join(str(text).split()))
    return escape(text)

# text of mods is escaped, since it is not trusted
environment = Environment(loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), "templates")), autoescape=True, undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
environment.globals["icon"] = read_icon
environment.filters["compact"] = compact
environment.filters["markdown_text"] = markdown_text

def write_page(path, template, title, description, meta, **kwargs):
    """meta -- values that are available in templates of the theme as page.meta. Templates have to escape them, except for title and description"""
    # the theme does not escape these two, and shows titles in the navigation of all pages
    meta = {"title": str(escape(title)), "description": str(escape(description))} | meta
    content = environment.get_template(template).render(**kwargs)
    with open(path, "w", encoding="utf-8") as file:
        file.write(f"---\n{yaml.safe_dump(meta, allow_unicode=True, sort_keys=False)}---\n\n{content}")
