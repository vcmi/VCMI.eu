import io
import logging
import os
import shutil
import tempfile
import zipfile

from helper import download, load_vcmi_json

log = logging.getLogger('VCMI')

BUILT_IN_MODS = ["core", "vcmi"]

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
            candidates = [subdir for subdir, _, _ in os.walk(tempdirname) if find_file(subdir, "mod.json")]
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
            if mod_id in result or mod_id.split(".")[0] in BUILT_IN_MODS:
                continue
            path = self.__find_mod(mod_id)
            if path is None:
                log.warning('dependency is not available: ' + mod_id)
                continue
            result.add(mod_id)
            queue.extend(x.lower() for x in self.get_mod_config(path).get("depends") or [])
            if "." in mod_id:
                queue.append(mod_id.rsplit(".", 1)[0])
        return result - {root_id}

    def get_conflicting_submods(self, root_id, dependencies):
        """Returns IDs of optional submods that prevent the mod or its dependencies from being loaded"""
        required = dependencies | {root_id}
        root_ids = {x.split(".")[0] for x in required}
        paths = {k: v for x in root_ids for k, v in self.get_mods(x).items()}
        conflicts = {k: {x.lower() for x in self.get_mod_config(v).get("conflicts") or []} for k, v in paths.items()}
        required_conflicts = set().union(*(conflicts[x] for x in required))
        return {x for x in conflicts if "." in x and x not in required and (x in required_conflicts or conflicts[x] & required)}

    def __find_mod(self, mod_id):
        root = mod_id.split(".")[0]
        return self.get_mods(root).get(mod_id) if root in self.__mod_repo else None
