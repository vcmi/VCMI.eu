import re
import urllib.request

import json5
import requests

def get_mod_description(mod):
    # mods with external description.md have it stored as description in English
    return mod.get("english", {}).get("description") or mod.get("description", "")

def load_vcmi_json(data):
    return json5.loads(data.decode("utf-8-sig"))

def download(url):
    return urllib.request.urlopen(url.replace(" ", "%20")).read()

def url_ok(url, timeout=5):
    try:
        r = requests.head(url, allow_redirects=True, timeout=timeout)
        return r.status_code == 200
    except requests.RequestException:
        return False

def strip_tags(text):
    return re.sub(r"<[^>]*>", "", text)

def html_to_text(text):
    """Removes HTML tags, but keeps line breaks and paragraphs"""
    text = re.sub(r"<br ?/?>", "\n", text)
    return strip_tags(text.replace("<p", "\n<p"))

def escape_pipes(text):
    return text.replace("|", "&#124;")

def format_table_cell(text):
    return escape_pipes(text.replace("\r\n", "<br/>").replace("\n", "<br/>"))

def add_table(md, header, rows):
    cells = [*header, *(cell for row in rows for cell in row)]
    md.new_table(columns=len(header), rows=len(rows) + 1, text=cells, text_align='center')
