import logging
import os
import re

from mod_content import get_submods
from mod_description import get_authors, get_changelog, get_contact_url, get_description, get_page, get_repository_url, get_summary, get_translations
from templating import write_page

MOD_PAGES_PATH = "docs/Mod Repository"

log = logging.getLogger('VCMI')

def build_mod_page(mod_id, mod, mod_repo, storage, server, images, cache):
    """Returns data for the overview: whether the page is complete, its thumbnail and number of objects"""
    result = {"is_complete": False, "has_page": False, "thumbnail": None, "counts": {}, "submods": []}
    submods, screenshots, cover = [], [], None
    # the page is still useful without content, and other pages link to it
    try:
        submods, result["is_complete"] = get_submods(mod_id, mod, storage, server, images, cache)
    except Exception:
        log.exception('failed to read content of ' + mod_id)
    try:
        screenshots = get_screenshots(mod_id, mod, images, cache)
        cover = find_cover(mod, screenshots, submods)
        if cover is not None:
            result["thumbnail"] = images.save_thumbnail(images.load(cover))
    except Exception:
        log.exception('failed to read screenshots of ' + mod_id)
        result["is_complete"] = False

    try:
        add_anchors(submods)
        for submod in submods:
            submod["summary"] = get_summary(submod) if submod["description"] else ""
            for content_type, objects in submod["content"].items():
                result["counts"][content_type] = result["counts"].get(content_type, 0) + sum(not x.get("is_special") for x in objects)
        result["submods"] = submods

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
            dependencies=[get_link(x, mod_repo) for x in mod.get("depends") or [] if isinstance(x, str)],
            conflicts=[get_link(x, mod_repo) for x in mod.get("conflicts") or [] if isinstance(x, str)],
            minimum_version=(mod.get("compatibility") or {}).get("min"),
            translations=get_translations(mod),
            changelog=get_changelog(mod),
            license={"name": mod.get("licenseName"), "url": mod.get("licenseURL") if (mod.get("licenseURL") or "").startswith("http") else None}
        )
        result["has_page"] = True
    except Exception:
        log.exception('failed to build page of ' + mod_id)
        result["is_complete"] = False
    return result

def get_screenshots(mod_id, mod, images, cache):
    """Returns names of images. Those that could not be loaded before are tried again"""
    urls = mod.get("screenshots") or []
    screenshots = cache.load_screenshots(mod_id) or {}
    missing = [x for x in urls if x not in screenshots]
    if missing:
        screenshots |= images.save_screenshots(missing)
        cache.store_screenshots(mod_id, {x: screenshots[x] for x in urls if x in screenshots})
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
