import http.client
import logging
import re
import time
import urllib.error
import urllib.request

import json5
import requests

log = logging.getLogger('VCMI')

def get_mod_description(mod):
    # mods with external description.md have it stored as description in English
    return (mod.get("english") or {}).get("description") or mod.get("description") or ""

def load_vcmi_json(data):
    return json5.loads(data.decode("utf-8-sig"))

def download(url, attempts=4, timeout=60):
    url = url.replace(" ", "%20")
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.read()
        except (OSError, http.client.HTTPException) as e:
            is_permanent = isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429
            if is_permanent or attempt == attempts:
                raise
            log.warning(f'download of {url} failed, attempt {attempt}: {e}')
            time.sleep(5 * attempt)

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
