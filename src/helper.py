import http.client
import logging
import re
import time
import urllib.error
import urllib.request

import json5

log = logging.getLogger('VCMI')

def get_mod_description(mod):
    # mods with external description.md have it stored as description in English
    return (mod.get("english") or {}).get("description") or mod.get("description") or ""

def load_vcmi_json(data):
    return json5.loads(data.decode("utf-8-sig"))

def get_fingerprint(url):
    """Returns value that changes together with the file, or None if it is not available"""
    try:
        request = urllib.request.Request(url.replace(" ", "%20"), method="HEAD")
        with urllib.request.urlopen(request, timeout=30) as response:
            etag = response.headers.get("ETag")
            return f"{url} {etag}" if etag else None
    except (OSError, http.client.HTTPException) as e:
        log.warning(f'failed to check {url}: {e}')
        return None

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

def strip_tags(text):
    return re.sub(r"<[^>]*>", "", text)

def html_to_text(text):
    """Removes HTML tags, but keeps line breaks and paragraphs"""
    text = re.sub(r"<br ?/?>", "\n", text)
    return strip_tags(text.replace("<p", "\n<p"))
