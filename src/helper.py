import json5
import requests
import urllib.request

def get_value_if_exists(elem, val):
    return elem[val] if val in elem else ""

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
