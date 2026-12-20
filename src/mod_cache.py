import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata

from helper import get_fingerprint

SOURCE_PATH = os.path.dirname(__file__)
# changes in these files may lead to different data
RELEVANT_FILES = ["mod_content.py", "mod_images.py", "mod_media.py", "mod_storage.py", "vcmi_server.py"]
RELEVANT_PACKAGES = ["homm3data", "json5", "numpy", "pillow"]

class ModCache:
    """Stores data that was extracted from files of mods, so that unchanged mods do not have to be downloaded again"""

    def __init__(self, directory, mod_repo, vcmi_version, images):
        self.__directory = directory
        self.__mod_repo = mod_repo
        self.__images = images
        os.makedirs(directory, exist_ok=True)

        version = hashlib.sha256(vcmi_version.encode())
        for filename in RELEVANT_FILES:
            with open(os.path.join(SOURCE_PATH, filename), "rb") as file:
                version.update(file.read())
        for package in RELEVANT_PACKAGES:
            version.update(metadata.version(package).encode())
        self.__version = version.hexdigest()

        # changes whenever a commit or new release changes the archive of a mod
        with ThreadPoolExecutor(8) as executor:
            self.__fingerprints = dict(zip(mod_repo, executor.map(lambda x: get_fingerprint(x["download"]), mod_repo.values())))

    def __get_key(self, root_ids):
        """Returns None if it is not known whether one of the mods has changed"""
        fingerprints = [self.__fingerprints.get(x) for x in root_ids]
        return [self.__version, *fingerprints] if all(fingerprints) else None

    def __get_path(self, name):
        return os.path.join(self.__directory, name + ".json")

    def load(self, name):
        """Returns stored data, or None if it does not exist or is outdated"""
        try:
            with open(self.__get_path(name), encoding="utf-8") as file:
                text = file.read()
            entry = json.loads(text)
            is_valid = entry["key"] == self.__get_key(entry["root_ids"]) and all(self.__images.exists(x) for x in self.__images.find_names(text))
            return entry["data"] if is_valid else None
        except (OSError, ValueError, KeyError):
            return None

    def store(self, name, root_ids, data):
        """root_ids -- mods that the data depends on"""
        key = self.__get_key(root_ids)
        if key is not None:
            with open(self.__get_path(name), "w", encoding="utf-8") as file:
                json.dump({"key": key, "root_ids": root_ids, "data": data}, file, ensure_ascii=False)
