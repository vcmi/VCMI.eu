import io
import logging
import os
import shutil
import tempfile
import zipfile

from helper import download, load_vcmi_json

log = logging.getLogger('VCMI')

def find_file(directory, name):
    for entry in os.listdir(directory):
        if entry.lower() == name:
            return os.path.join(directory, entry)
    return None

class ModStorage:
    """Downloads mods and locates their submods. Mod IDs are lowercase, as in VCMI: 'mod.submod'"""

    def __init__(self, mod_repo, directory):
        self.__mod_repo = mod_repo
        self.__directory = directory

    def get_path(self, root_id):
        path = os.path.join(self.__directory, root_id)
        if not os.path.isdir(path):
            self.__download(root_id, path)
        return path

    def remove(self, root_id):
        shutil.rmtree(os.path.join(self.__directory, root_id), ignore_errors=True)

    def __download(self, root_id, path):
        url = self.__mod_repo[root_id]["download"]
        log.info('download mod: ' + url)
        with tempfile.TemporaryDirectory(dir=self.__directory) as tempdirname:
            with zipfile.ZipFile(io.BytesIO(download(url)), "r") as z:
                z.extractall(tempdirname)
            candidates = [subdir for subdir, dirs, files in os.walk(tempdirname) if any(x.lower() == "mod.json" for x in files)]
            if not candidates:
                raise FileNotFoundError("No mod.json in " + url)
            shutil.move(min(candidates, key=lambda x: x.count(os.sep)), path)

    def get_mods(self, root_id):
        """Returns directories of a mod and all its submods, by mod ID"""
        mods = {}
        self.__collect_mods(root_id, self.get_path(root_id), mods)
        return mods

    def __collect_mods(self, mod_id, path, mods):
        if find_file(path, "mod.json") is None:
            return
        mods[mod_id] = path
        submods = find_file(path, "mods")
        if submods is not None:
            for name in sorted(os.listdir(submods), key=str.lower):
                if os.path.isdir(os.path.join(submods, name)):
                    self.__collect_mods(mod_id + "." + name.lower(), os.path.join(submods, name), mods)

    def get_mod_config(self, path):
        with open(find_file(path, "mod.json"), "rb") as file:
            return load_vcmi_json(file.read())

    def get_dependencies(self, root_id):
        """Returns IDs of all available direct and indirect dependencies of a mod"""
        result = set()
        queue = [root_id]
        while queue:
            mod_id = queue.pop()
            root = mod_id.split(".")[0]
            if root not in self.__mod_repo:
                log.warning('dependency is not in mod repository: ' + mod_id)
                result.discard(mod_id)
                continue
            path = self.get_mods(root).get(mod_id)
            if path is None:
                log.warning('dependency does not exist: ' + mod_id)
                result.discard(mod_id)
                continue
            required = {x.lower() for x in self.get_mod_config(path).get("depends", [])}
            if "." in mod_id:
                required.add(mod_id.rsplit(".", 1)[0])
            queue.extend(required - result - {root_id})
            result |= required - {root_id}
        return result
