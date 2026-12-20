import json
import logging
import os
import re
import shutil
import subprocess

from helper import download

log = logging.getLogger('VCMI')

# Text files of Heroes III used by tests of VCMI. Sufficient for loading of game configuration
H3_DATA_URL = "https://github.com/vcmi-mods/vcmi-test-data/releases/download/v2.0/heroes3.7z"
CONTENT_TYPES = ["creatures", "spells", "artifacts", "heroes", "factions"]

class VcmiServer:
    """Runs vcmiserver with its own data directory to export configuration of mods"""

    def __init__(self, directory):
        self.__directory = directory
        self.__mods_path = os.path.join(directory, "data/vcmi/Mods")
        self.__settings_path = os.path.join(directory, "config/vcmi/modSettings.json")
        self.__export_path = os.path.join(directory, "cache/vcmi/extracted/configuration")

        # games are not in PATH of all users
        self.__executable = shutil.which(os.environ.get("VCMI_SERVER", "vcmiserver"), path=os.environ["PATH"] + ":/usr/games")
        if self.__executable is None:
            raise FileNotFoundError("vcmiserver not found. Install VCMI 1.8 or set VCMI_SERVER to path of the executable")

        os.makedirs(os.path.dirname(self.__settings_path))
        self.__install_h3_data(os.path.join(directory, "data/vcmi"))

    def __install_h3_data(self, data_path):
        os.makedirs(data_path)
        archive = os.path.join(self.__directory, "heroes3.7z")
        with open(archive, "wb") as file:
            file.write(download(H3_DATA_URL))
        subprocess.run(["7z", "x", "-y", "-o" + data_path, archive], check=True, stdout=subprocess.DEVNULL)

    def export(self, root_id, root_paths, dependencies):
        """Returns configuration of all active mods: result[mod ID][content type][object name]

        root_paths -- directories of the mod and of root mods of its dependencies, by mod ID
        dependencies -- mod IDs to activate in addition to submods that are active by default
        """
        self.__install_mods(root_paths)
        self.__write_preset(list(root_paths), dependencies)
        self.__run()

        # server removes mods that can not be loaded from the preset and does not report an error
        if root_id not in self.__read_active_mods():
            log.error('mod was not loaded by VCMI, probably due to missing dependencies: ' + root_id)

        return self.__load_export()

    def __install_mods(self, root_paths):
        shutil.rmtree(self.__mods_path, ignore_errors=True)
        os.makedirs(self.__mods_path)
        for mod_id, path in root_paths.items():
            os.symlink(os.path.abspath(path), os.path.join(self.__mods_path, mod_id))

    def __write_preset(self, root_ids, dependencies):
        settings = {}
        for mod_id in dependencies:
            root, _, submod = mod_id.partition(".")
            if submod:
                settings.setdefault(root, {})[submod] = True
        preset = {"mods": ["vcmi"] + root_ids, "settings": settings}
        with open(self.__settings_path, "w") as file:
            json.dump({"activePreset": "default", "presets": {"default": preset}}, file)

    def __read_active_mods(self):
        with open(self.__settings_path) as file:
            return json.load(file)["presets"]["default"]["mods"]

    def __run(self):
        shutil.rmtree(self.__export_path, ignore_errors=True)
        env = os.environ | {f"XDG_{x.upper()}_HOME": os.path.join(self.__directory, x) for x in ["data", "config", "cache"]}
        subprocess.run([self.__executable, "--export-config"], check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)

    def __load_export(self):
        result = {}
        for content_type in CONTENT_TYPES:
            directory = os.path.join(self.__export_path, content_type)
            for filename in sorted(os.listdir(directory)):
                # <mod ID>_<content type>.<object name>.json
                mod_id, name = filename.removesuffix(".json").split("_" + content_type + ".", 1)
                if mod_id == "core":
                    continue
                with open(os.path.join(directory, filename), encoding="utf-8") as file:
                    # every entry is preceded by a comment with ID of its mod
                    data = json.loads(re.sub(r"^\s*//.*$", "", file.read(), flags=re.MULTILINE))
                result.setdefault(mod_id, {}).setdefault(content_type, {})[name] = data
        return result
