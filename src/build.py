import logging
import os
import shutil
import sys
import tempfile

from build_extract_main_repo import build_extract_main_repo
from build_mod_overview import build_mod_overview
from build_mod_page import build_mod_page
from helper import download, load_vcmi_json
from mod_storage import ModStorage
from vcmi_server import VcmiServer

VCMI_URL = "https://github.com/vcmi/vcmi/archive/refs/heads/develop.zip"
SETTINGS_SCHEMA_URL = "https://raw.githubusercontent.com/vcmi/vcmi/develop/config/schemas/settings.json"

log = logging.getLogger('VCMI')

def load_mod(entry):
    # entry is either URL of mod.json, or object with this URL and additional fields. Fields of mod.json take priority
    if isinstance(entry, str):
        entry = {"mod": entry}
    return entry | load_vcmi_json(download(entry["mod"]))

def load_mod_repo():
    """Returns all available mods by mod ID"""
    settings_schema = load_vcmi_json(download(SETTINGS_SCHEMA_URL))
    url = settings_schema["properties"]["launcher"]["properties"]["defaultRepositoryURL"]["default"]
    return {k.lower(): load_mod(v) for k, v in load_vcmi_json(download(url))["availableMods"].items()}

def build_mod_pages(mods, mod_repo):
    # mods that are kept on disk since other mods need them
    dependencies = {x.lower().split(".")[0] for mod in mods.values() for x in mod.get("depends", [])}

    with tempfile.TemporaryDirectory() as tempdirname:
        mods_path = os.path.join(tempdirname, "mods")
        os.makedirs(mods_path)
        storage = ModStorage(mod_repo, mods_path)
        server = VcmiServer(os.path.join(tempdirname, "server"))

        for mod_id, mod in mods.items():
            build_mod_page(mod_id, mod, storage, server)
            if mod_id not in dependencies:
                storage.remove(mod_id)

def main(selected_ids):
    """selected_ids -- IDs of mods to build, for local tests. Builds all mods if empty"""
    logging.basicConfig(
        level=logging.DEBUG,
        format='[%(asctime)s] {%(filename)s:%(lineno)d} %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler(stream=sys.stdout)]
    )
    log.info('started')
    shutil.rmtree("docs", ignore_errors=True)

    log.info('Download mod repo')
    mod_repo = load_mod_repo()
    mods = {k: v for k, v in mod_repo.items() if not selected_ids or k in selected_ids}

    log.info('Create main page')
    build_extract_main_repo(download(VCMI_URL))
    log.info('Create mod pages')
    build_mod_overview(mods)
    build_mod_pages(mods, mod_repo)
    log.info('finished')

if __name__ == "__main__":
    main(sys.argv[1:])
