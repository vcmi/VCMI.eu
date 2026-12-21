import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata

from helper import get_fingerprint

SOURCE_PATH = os.path.dirname(__file__)
# changes in these files may lead to different data
RELEVANT_FILES = ["helper.py", "mod_content.py", "mod_images.py", "mod_media.py", "mod_storage.py", "vcmi_server.py"]
RELEVANT_PACKAGES = ["homm3data", "json5", "numpy", "pillow"]
# screenshots only depend on their address and on how images are stored
SCREENSHOT_FILES = ["mod_images.py"]
SCREENSHOT_PACKAGES = ["pillow"]

def get_code_version(files, packages):
    version = hashlib.sha256()
    for filename in files:
        with open(os.path.join(SOURCE_PATH, filename), "rb") as file:
            version.update(file.read())
    for package in packages:
        version.update(metadata.version(package).encode())
    return version.hexdigest()

class ModCache:
    """Stores data that was extracted from files of mods, so that unchanged mods do not have to be downloaded again"""

    def __init__(self, directory, mod_repo, vcmi_version, images):
        self.__directory = directory
        self.__mod_repo = mod_repo
        self.__images = images
        os.makedirs(directory, exist_ok=True)

        self.__version = vcmi_version + " " + get_code_version(RELEVANT_FILES, RELEVANT_PACKAGES)
        self.__screenshot_version = get_code_version(SCREENSHOT_FILES, SCREENSHOT_PACKAGES)

        # changes whenever a commit or new release changes the archive of a mod
        with ThreadPoolExecutor(8) as executor:
            self.__fingerprints = dict(zip(mod_repo, executor.map(lambda x: get_fingerprint(x["download"]), mod_repo.values())))

    def __get_key(self, root_ids):
        """Returns None if it is not known whether one of the mods has changed"""
        fingerprints = [self.__fingerprints.get(x) for x in root_ids]
        return [self.__version, *fingerprints] if all(fingerprints) else None

    def __get_path(self, name):
        return os.path.join(self.__directory, name + ".json")

    def __read(self, name):
        """Returns stored entry if all of its images exist"""
        try:
            with open(self.__get_path(name), encoding="utf-8") as file:
                text = file.read()
            entry = json.loads(text)
            return entry if isinstance(entry, dict) and all(self.__images.exists(x) for x in self.__images.find_names(text)) else None
        except (OSError, ValueError):
            return None

    def __write(self, name, entry):
        with open(self.__get_path(name), "w", encoding="utf-8") as file:
            json.dump(entry, file, ensure_ascii=False)

    def load(self, name):
        """Returns stored data, or None if it does not exist or is outdated"""
        entry = self.__read(name)
        return entry["data"] if entry and entry.get("key") == self.__get_key(entry.get("root_ids") or []) else None

    def store(self, name, root_ids, data):
        """root_ids -- mods that the data depends on"""
        key = self.__get_key(root_ids)
        if key is not None:
            self.__write(name, {"key": key, "root_ids": root_ids, "data": data})

    def load_screenshots(self, mod_id):
        """Returns names of stored images by address of the screenshots. They do not depend on files of the mod"""
        entry = self.__read(mod_id + ".screenshots")
        return entry["data"] if entry and entry.get("key") == self.__screenshot_version else None

    def store_screenshots(self, mod_id, data):
        self.__write(mod_id + ".screenshots", {"key": self.__screenshot_version, "data": data})
