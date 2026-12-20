import os
import shutil
import logging
import sys
import tempfile

from helper import download, load_vcmi_json

from build_extract_main_repo import build_extract_main_repo
from build_mod_overview import build_mod_overview
from build_mod_page import build_mod_page
from mod_storage import ModStorage
from vcmi_server import VcmiServer

logging.basicConfig(
    level=logging.DEBUG, 
    format='[%(asctime)s] {%(filename)s:%(lineno)d} %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(stream=sys.stdout)]
)
log = logging.getLogger('VCMI')
log.info('started')

def load_mod(entry):
    # entry is either URL of mod.json, or object with this URL and additional fields. Fields of mod.json take priority
    if isinstance(entry, str):
        entry = {"mod": entry}
    return entry | load_vcmi_json(download(entry["mod"]))

shutil.rmtree("docs", ignore_errors=True)

vcmi_url = "https://github.com/vcmi/vcmi/archive/refs/heads/develop.zip"
settings_schema = load_vcmi_json(download("https://raw.githubusercontent.com/vcmi/vcmi/develop/config/schemas/settings.json"))
vcmi_mod_url = settings_schema["properties"]["launcher"]["properties"]["defaultRepositoryURL"]["default"]

log.info('Download mod repo')
repo = download(vcmi_url)
repo_mod = {k.lower(): load_mod(v) for k, v in load_vcmi_json(download(vcmi_mod_url))["availableMods"].items()}

# optional arguments: IDs of mods to build, for local tests
selected_mods = {k: v for k, v in repo_mod.items() if len(sys.argv) == 1 or k in sys.argv[1:]}

# mods that are kept on disk since other mods need them
dependencies = {x.lower().split(".")[0] for mod in selected_mods.values() for x in mod.get("depends", [])}

log.info('Create main page')
build_extract_main_repo(repo)
log.info('Create mod pages')
with tempfile.TemporaryDirectory() as tempdirname:
    mods_path = os.path.join(tempdirname, "mods")
    os.makedirs(mods_path)
    storage = ModStorage(repo_mod, mods_path)
    server = VcmiServer(os.path.join(tempdirname, "server"))

    def build_page(mod_id, mod):
        build_mod_page(mod_id, mod, storage, server)
        if mod_id not in dependencies:
            storage.remove(mod_id)

    build_mod_overview(selected_mods, cb=build_page)
log.info('finished')

#mkdocs serve
