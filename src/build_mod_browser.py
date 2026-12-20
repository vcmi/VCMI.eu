"""Lists of all towns, creatures, heroes, artifacts and spells of all mods, which are shown in the overview of mods"""
import json
import os
import urllib.parse

from mod_content import split_words
from mod_description import get_page, to_plain_text

BROWSER_PATH = "docs/assets/mod-browser"
DESCRIPTION_LENGTH = 220
# towns of the original game, whose creatures may be used by mods
ORIGINAL_TOWNS = ["castle", "rampart", "tower", "inferno", "necropolis", "dungeon", "stronghold", "fortress", "conflux"]

def shorten(html):
    text = to_plain_text(html)
    return text if len(text) <= DESCRIPTION_LENGTH else text[:DESCRIPTION_LENGTH].rsplit(" ", 1)[0] + " …"

def build_mod_browser(mods, pages, images):
    """Writes data of every type into its own file. Returns number of objects by type"""
    mod_ids = list(mods)
    town_names = {x: x.capitalize() for x in ORIGINAL_TOWNS}
    objects = {x: [] for x in ["towns", "creatures", "heroes", "artifacts", "spells"]}

    for mod_index, mod_id in enumerate(mod_ids):
        for submod in pages[mod_id]["submods"]:
            for content_type, items in submod["content"].items():
                for item in items:
                    if not item.get("is_special"):
                        objects[content_type].append((mod_index, item))
                    if content_type == "towns":
                        town_names[item["id"].split(":")[-1]] = item["name"]

    def url(mod_index, item):
        return urllib.parse.quote(get_page(mods[mod_ids[mod_index]])) + "/#" + item["anchor"]

    def icon(name):
        return images.publish(name).rsplit("/", 1)[-1] if name else None

    def town_thumbnail(item):
        return images.publish(images.save_thumbnail(images.load(item["screen"]))).rsplit("/", 1)[-1] if item["screen"] else None

    convert = {
        "towns": lambda m, x: {"n": x["name"], "i": town_thumbnail(x), "a": x.get("alignment") or "", "d": shorten(x["description"])},
        "creatures": lambda m, x: {"n": x["name"], "i": icon(x["icon"]), "t": town_names.get((x.get("faction") or "").split(":")[-1], split_words(x.get("faction") or "").capitalize()), "l": x["level"],
                                   "s": [x["stats"]["Attack"], x["stats"]["Defense"], *x["damage"], x["stats"]["Health"], x["stats"]["Speed"], x["stats"]["Growth"], x["stats"]["AI value"]]},
        "heroes": lambda m, x: {"n": x["name"], "i": icon(x["icon"]), "c": x["class"], "g": x["gender"], "p": x["specialty"]},
        "artifacts": lambda m, x: {"n": x["name"], "i": icon(x["icon"]), "c": x["class"], "s": x["slots"], "d": shorten(x["description"])},
        "spells": lambda m, x: {"n": x["name"], "i": icon(x["icon"]), "l": x["level"], "k": x["schools"], "d": shorten(x["description"])}
    }

    os.makedirs(BROWSER_PATH, exist_ok=True)
    for content_type, items in objects.items():
        data = {
            "mods": [mods[x]["name"] for x in mod_ids],
            "items": [convert[content_type](m, x) | {"m": m, "u": url(m, x)} for m, x in items]
        }
        with open(os.path.join(BROWSER_PATH, content_type + ".json"), "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, separators=(",", ":"))
    return {k: len(v) for k, v in objects.items()}
