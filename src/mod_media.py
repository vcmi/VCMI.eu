import base64
import os
import zipfile
from functools import partial
from io import BytesIO

import numpy as np
from homm3data import deffile, pcxfile
from PIL import Image

from helper import load_vcmi_json
from mod_storage import find_file

IMAGE_EXTENSIONS = [".png", ".bmp", ".jpg", ".tga", ".pcx"]
FILE_EXTENSIONS = IMAGE_EXTENSIONS + [".def", ".json"]

def to_html(img, format="PNG", **kwargs):
    """Returns image as data URL"""
    buffered = BytesIO()
    img.save(buffered, format=format, **kwargs)
    return f"data:image/{format.lower()};base64,{base64.b64encode(buffered.getvalue()).decode()}"

def read_file(path):
    with open(path, "rb") as file:
        return file.read()

def list_files(mod_path):
    """Returns functions that read files of a mod, by lowercase path"""
    files = {}
    archive = find_file(mod_path, "content.zip")
    if archive is not None:
        z = zipfile.ZipFile(archive)
        files.update({name.lower(): partial(z.read, name) for name in z.namelist()})
    content = find_file(mod_path, "content")
    if content is not None:
        for subdir, _, filenames in os.walk(content):
            for filename in filenames:
                path = os.path.join(subdir, filename)
                files[os.path.relpath(path, content).lower()] = partial(read_file, path)
    return files

def make_transparent(img):
    """Replaces cyan, which is the transparent color of Heroes III"""
    data = np.array(img.convert('RGBA'))
    data[(data == (0, 255, 255, 255)).all(axis=-1)] = (0, 0, 0, 0)
    return Image.fromarray(data, mode='RGBA')

def read_def_frame(d, group, frame):
    try:
        return d.read_image('combined', group, frame)
    except TypeError: # homm3data fails on frames without image data
        return None

class ModMedia:
    """Finds and decodes images and animations of mods"""

    def __init__(self, mods):
        """mods -- directories of mods by mod ID"""
        self.__files = {mod_id: list_files(path) for mod_id, path in mods.items()}

    def __find(self, mod_id, path, extensions):
        """Returns contents of a file. Files of the mod itself take priority, followed by its parent mods and all other mods"""
        path = path.lower().strip("/")
        stem, extension = os.path.splitext(path)
        if extension in FILE_EXTENSIONS:
            path = stem

        parents = [x for x in self.__files if mod_id == x or mod_id.startswith(x + ".")]
        parents.sort(key=len, reverse=True)
        for source in parents + [x for x in self.__files if x not in parents]:
            for directory in ["sprites/", "data/"]:
                for extension in extensions:
                    read = self.__files[source].get(directory + path + extension)
                    if read is not None:
                        return read()
        return None

    def __load_image(self, mod_id, path):
        data = self.__find(mod_id, path, IMAGE_EXTENSIONS)
        if data is None:
            return None
        return make_transparent(pcxfile.read_pcx(data) if pcxfile.is_pcx(data) else Image.open(BytesIO(data)))

    def __load_animation(self, mod_id, path):
        """Returns functions that load frames: result[group][frame]. Frames from json override frames from def"""
        groups = {}

        data = self.__find(mod_id, path, [".def"])
        if data is not None:
            with deffile.open(BytesIO(data)) as d:
                for group in d.get_groups():
                    groups[group] = [partial(read_def_frame, d, group, x) for x in range(d.get_frame_count(group))]

        data = self.__find(mod_id, path, [".json"])
        if data is not None:
            self.__apply_json_animation(mod_id, load_vcmi_json(data), groups)

        return groups

    def __apply_json_animation(self, mod_id, config, groups):
        basepath = config.get("basepath", "")
        for sequence in config.get("sequences", []):
            groups[sequence.get("group", 0)] = [partial(self.__load_image, mod_id, basepath + x) for x in sequence["frames"]]
        for image in config.get("images", []):
            frames = groups.setdefault(image.get("group", 0), [])
            index = image.get("frame", 0)
            frames.extend([lambda: None] * (index + 1 - len(frames)))
            if "file" in image:
                frames[index] = partial(self.__load_image, mod_id, basepath + image["file"])
            elif "defFile" in image:
                frames[index] = partial(self.__load_frame, mod_id, basepath + image["defFile"], image.get("defGroup", 0), image.get("defFrame", 0))

    def __load_frame(self, mod_id, path, group, frame):
        frames = self.__load_animation(mod_id, path).get(group, [])
        return frames[frame]() if frame < len(frames) else None

    def get_image(self, mod_id, path):
        """Returns image, or first frame of an animation, or None if there is no such file"""
        img = self.__load_image(mod_id, path)
        return img if img is not None else self.__load_frame(mod_id, path, 0, 0)

    def get_image_html(self, mod_id, path):
        img = self.get_image(mod_id, path)
        return to_html(img) if img is not None else ""

    def get_animation_html(self, mod_id, path):
        """Returns first group of an animation as GIF, cropped to its visible part"""
        groups = self.__load_animation(mod_id, path)
        if not groups:
            return ""
        frames = [x for x in (load() for load in groups[min(groups)]) if x is not None]
        boxes = [x for x in (frame.convert("RGBa").getbbox() for frame in frames) if x is not None]
        if not boxes:
            return ""
        left, top, right, bottom = zip(*boxes)
        frames = [x.crop((min(left), min(top), max(right), max(bottom))) for x in frames]
        return to_html(frames[0], format="GIF", append_images=frames[1:], save_all=True, duration=100, loop=0, disposal=2)
