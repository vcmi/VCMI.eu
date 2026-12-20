import os
import textwrap

from mdutils.mdutils import MdUtils
from mdutils.tools.Link import Inline

from helper import add_table, escape_pipes, format_table_cell, get_mod_description, html_to_text

DESCRIPTION_LENGTH = 300

def build_mod_overview(mods):
    os.makedirs("docs/Mod Repository", exist_ok=True)
    md = MdUtils(file_name='docs/Mod Repository/Overview', title='Overview')
    add_table(md, ["Mod", "Type", "Description", "Version", "Translations"], [create_row(mod) for mod in mods.values()])
    md.create_md_file()

def create_row(mod):
    name = escape_pipes(mod["name"])
    translations = [k for k, v in mod.items() if isinstance(v, dict) and "translations" in v]
    return [
        Inline.new_link(f'../{mod["modType"]}/{name}', text=name),
        mod["modType"],
        format_table_cell(shorten(html_to_text(get_mod_description(mod) or "(no description provided)"))),
        mod["version"],
        ", ".join(translations)
    ]

def shorten(text):
    parts = textwrap.wrap(text, width=DESCRIPTION_LENGTH, break_long_words=False, replace_whitespace=False)
    if not parts or len(parts[0]) == len(text):
        return text
    return parts[0] + " [...]"
