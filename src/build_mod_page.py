import logging
import os
import re

from helper import get_mod_description
from mod_content import ContentReader
from mod_description import get_authors, get_changelog, get_contact_url, get_description, get_page, get_repository_url, get_summary, get_translations
from mod_media import ModMedia
from templating import write_page

MOD_PAGES_PATH = "docs/Mod Repository"

log = logging.getLogger('VCMI')

def build_mod_page(mod_id, mod, mod_repo, storage, server, images, cache):
    """Returns data for the overview: whether the page is complete, its thumbnail and number of objects"""
    result = {"is_complete": False, "thumbnail": None, "counts": {}, "submods": []}
    try:
        try:
            submods, result["is_complete"] = get_submods(mod_id, mod, storage, server, images, cache)
        except Exception:
            log.exception('failed to read content of ' + mod_id)
            submods = [] # page is still useful, and is linked from the overview

        screenshots = get_screenshots(mod_id, mod, images, cache)
        cover = find_cover(mod, screenshots, submods)
        if cover is not None:
            result["thumbnail"] = images.save_thumbnail(images.load(cover))
        add_anchors(submods)
        result["submods"] = submods
        for submod in submods:
            for content_type, objects in submod["content"].items():
                result["counts"][content_type] = result["counts"].get(content_type, 0) + sum(not x.get("is_special") for x in objects)

        path = f"{MOD_PAGES_PATH}/{get_page(mod)}.md"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_page(path, "mod.md.jinja", mod["name"], get_summary(mod), {
            "template": "mod.html",
            "hide": ["navigation"],
            "mod": {
                "type": mod["modType"],
                "cover": images.publish(cover) if cover is not None else None,
                "version": mod["version"],
                "size": mod.get("downloadSize"),
                "stars": mod.get("githubStars"),
                "authors": get_authors(mod),
                "repository": get_repository_url(mod),
                "contact": get_contact_url(mod)
            }
        },
            image=lambda x: "../../../" + images.publish(x),
            name=mod["name"],
            text=get_description(mod),
            screenshots=screenshots,
            submods=[x for x in submods if x["content"]],
            optional_parts=[x for x in submods if not x["content"] and x["id"] != mod_id],
            mod_id=mod_id,
            dependencies=[get_link(x, mod_repo) for x in mod.get("depends") or []],
            conflicts=[get_link(x, mod_repo) for x in mod.get("conflicts") or []],
            minimum_version=(mod.get("compatibility") or {}).get("min"),
            translations=get_translations(mod),
            changelog=get_changelog(mod),
            license={"name": mod.get("licenseName"), "url": mod.get("licenseURL") if (mod.get("licenseURL") or "").startswith("http") else None}
        )
    except Exception:
        log.exception('failed to build page of ' + mod_id)
        result["is_complete"] = False
    return result

def get_submods(mod_id, mod, storage, server, images, cache):
    """Returns the mod and its submods with their content, and whether all objects were read"""
    submods = cache.load(mod_id + ".content")
    if submods is not None:
        return submods, True

    dependencies = storage.get_dependencies(mod_id)
    root_ids = [mod_id] + sorted({x.split(".")[0] for x in dependencies} - {mod_id})
    submods, is_complete = read_submods(mod_id, mod, root_ids, dependencies, storage, server, images)
    if is_complete:
        cache.store(mod_id + ".content", root_ids, submods)
    return submods, is_complete

def read_submods(mod_id, mod, root_ids, dependencies, storage, server, images):
    states = {x: True for x in dependencies} | {x: False for x in storage.get_conflicting_submods(mod_id, dependencies)}
    # VCMI only loads translations into language of the game
    language = mod.get("language", "english") if mod["modType"] == "Translation" else "english"
    config = server.export(mod_id, {x: storage.get_path(x) for x in root_ids}, states, language)
    media = ModMedia({k: v for x in root_ids for k, v in storage.get_mods(x).items()})

    submods = []
    is_complete = True
    for submod_id, path in storage.get_mods(mod_id).items():
        log.info('read content of ' + submod_id)
        submod = storage.get_mod_config(path)
        reader = ContentReader(submod_id, config.get(submod_id, {}), media, images)
        submods.append({"id": submod_id, "name": submod["name"], "description": get_summary(submod) if get_mod_description(submod) else "", "content": reader.read()})
        is_complete = is_complete and not reader.has_errors
    return submods, is_complete

def get_screenshots(mod_id, mod, images, cache):
    """Returns names of images. Those that could not be loaded before are tried again"""
    urls = mod.get("screenshots") or []
    screenshots = cache.load(mod_id + ".screenshots") or {}
    missing = [x for x in urls if x not in screenshots]
    if missing:
        screenshots |= images.save_screenshots(missing)
        cache.store(mod_id + ".screenshots", [mod_id], {x: screenshots[x] for x in urls if x in screenshots})
    return [screenshots[x] for x in urls if x in screenshots]

def add_anchors(submods):
    """Adds unique ID of each object on the page, e.g. creature-fireNewt"""
    used = set()
    for submod in submods:
        for content_type, objects in submod["content"].items():
            for x in objects:
                anchor = re.sub(r"[^\w-]+", "-", f'{content_type.removesuffix("s").replace("heroe", "hero")}-{x["id"]}')
                while anchor in used:
                    anchor += "-2"
                used.add(anchor)
                x["anchor"] = anchor

def find_cover(mod, screenshots, submods):
    """Returns name of the picture that represents the mod, or None"""
    towns = [x["screen"] for submod in submods for x in submod["content"].get("towns", []) if x["screen"]]
    candidates = towns + screenshots if mod["modType"] == "Town" else screenshots + towns
    return candidates[0] if candidates else None

def get_link(mod_id, mod_repo):
    """Returns name of a mod or submod, and its page if it is known"""
    root_id, _, submod_id = mod_id.lower().partition(".")
    root = mod_repo.get(root_id)
    name = root["name"] if root else root_id
    return {"name": f"{name} ({submod_id})" if submod_id else name, "page": get_page(root) if root else None}
