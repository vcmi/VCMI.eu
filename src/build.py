import json
import logging
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from build_download_stats import build_download_stats
from build_extract_main_repo import build_extract_main_repo
from build_mod_graph import build_mod_graph
from build_mod_overview import build_mod_overview
from build_mod_page import build_mod_page
from helper import download, load_vcmi_json
from mod_cache import ModCache
from mod_description import get_page
from mod_images import ImageStore
from mod_storage import ModStorage
from vcmi_server import VcmiServer

# branch of VCMI that provides the changelog and the mod repository. vcmiserver must be built from the same branch
VCMI_BRANCH = os.environ.get("VCMI_BRANCH", "master")
SETTINGS_SCHEMA_URL = f"https://raw.githubusercontent.com/vcmi/vcmi/{VCMI_BRANCH}/config/schemas/settings.json"

# the build fails if more mods have missing or incomplete pages, to not replace a working website due to incompatible changes in VCMI
MAX_FAILED_MODS_SHARE = 0.1

CACHE_PATH = ".cache/mods"

log = logging.getLogger('VCMI')

def load_mod(entry):
    # entry is either URL of mod.json, or object with this URL and additional fields. Fields of mod.json take priority
    if isinstance(entry, str):
        entry = {"mod": entry}
    mod = entry | load_vcmi_json(download(entry["mod"]))
    for field in ["name", "modType", "version", "download"]:
        if not isinstance(mod.get(field), str):
            raise ValueError("missing or invalid field: " + field)
    return mod

def load_mod_repo():
    """Returns all available mods by mod ID, with None for mods that can not be loaded"""
    settings_schema = load_vcmi_json(download(SETTINGS_SCHEMA_URL))
    url = settings_schema["properties"]["launcher"]["properties"]["defaultRepositoryURL"]["default"]
    entries = {k.lower(): v for k, v in load_vcmi_json(download(url))["availableMods"].items()}

    def try_load_mod(mod_id):
        try:
            return load_mod(entries[mod_id])
        except Exception:
            log.exception('failed to load ' + mod_id)
            return None

    with ThreadPoolExecutor(8) as executor:
        return dict(zip(entries, executor.map(try_load_mod, entries)))

def write_mod_index(mods):
    """Names and pages of mods, for the lobby page. API of the lobby only provides IDs"""
    os.makedirs("docs/assets", exist_ok=True)
    with open("docs/assets/mods.json", "w", encoding="utf-8") as file:
        json.dump({k: {"name": v["name"], "page": get_page(v)} for k, v in mods.items()}, file, ensure_ascii=False)

def build_mod_pages(mods, mod_repo, images):
    """Returns results of build_mod_page by mod ID"""
    pages = {}
    # mods that are kept on disk since other mods need them
    dependencies = {x.lower().split(".")[0] for mod in mods.values() for x in mod.get("depends") or [] if isinstance(x, str)}

    with tempfile.TemporaryDirectory() as tempdirname:
        mods_path = os.path.join(tempdirname, "mods")
        os.makedirs(mods_path)
        storage = ModStorage(mod_repo, mods_path)
        server = VcmiServer(os.path.join(tempdirname, "server"))
        cache = ModCache(os.path.join(CACHE_PATH, "data"), mod_repo, server.get_version(), images)

        for mod_id, mod in mods.items():
            pages[mod_id] = build_mod_page(mod_id, mod, mod_repo, storage, server, images, cache)
            if mod_id not in dependencies:
                storage.remove(mod_id)
    return pages

def main(selected_ids):
    """selected_ids -- IDs of mods to build, for local tests. Builds all mods if empty"""
    logging.basicConfig(
        level=logging.DEBUG,
        format='[%(asctime)s] {%(filename)s:%(lineno)d} %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler(stream=sys.stdout)]
    )
    log.info(f'started, VCMI branch {VCMI_BRANCH}')
    shutil.rmtree("docs", ignore_errors=True)

    log.info('Download mod repo')
    mod_repo = load_mod_repo()
    selected_mods = {k: v for k, v in mod_repo.items() if not selected_ids or k in selected_ids}
    mods = {k: v for k, v in selected_mods.items() if v is not None}
    mod_repo = {k: v for k, v in mod_repo.items() if v is not None}

    log.info('Create main page')
    build_extract_main_repo(VCMI_BRANCH)
    build_download_stats()
    log.info('Create mod pages')
    images = ImageStore(os.path.join(CACHE_PATH, "images"), "docs")
    pages = build_mod_pages(mods, mod_repo, images)
    # mods without page are not linked
    published = {k: v for k, v in mods.items() if pages[k]["has_page"]}
    build_mod_overview(published, pages, images)
    build_mod_graph(mod_repo, {k: pages[k] for k in published})
    if not selected_ids:
        images.remove_unpublished()
    write_mod_index(published)
    failed_mods = [x for x in selected_mods if x not in mods or not pages[x]["is_complete"]]
    log.info('finished')

    if failed_mods:
        log.error(f'{len(failed_mods)} of {len(selected_mods)} mods have missing or incomplete pages: {", ".join(failed_mods)}')
    if not selected_mods or len(failed_mods) > MAX_FAILED_MODS_SHARE * len(selected_mods):
        sys.exit('Too many mods failed')

if __name__ == "__main__":
    main(sys.argv[1:])
