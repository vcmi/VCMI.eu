import base64
import logging
import os
import zipfile
from functools import partial
from io import BytesIO

import numpy as np
from homm3data import deffile, pcxfile
from PIL import Image

from helper import load_vcmi_json
from mod_storage import find_file

log = logging.getLogger('VCMI')

IMAGE_EXTENSIONS = [".png", ".bmp", ".jpg", ".tga", ".pcx"]
FILE_EXTENSIONS = IMAGE_EXTENSIONS + [".def", ".json"]

def read_file(path):
    with open(path, "rb") as file:
        return file.read()

class ModMedia:
    """Finds and decodes images and animations of mods"""

    def __init__(self, mods):
        """mods -- directories of mods by mod ID"""
        self.__files = {mod_id: self.__list_files(path) for mod_id, path in mods.items()}

    def __list_files(self, path):
        files = {}
        archive = find_file(path, "content.zip")
        if archive is not None:
            z = zipfile.ZipFile(archive)
            for name in z.namelist():
                files[name.lower()] = partial(z.read, name)
        content = find_file(path, "content")
        if content is not None:
            for subdir, dirs, filenames in os.walk(content):
                for filename in filenames:
                    fullpath = os.path.join(subdir, filename)
                    files[os.path.relpath(fullpath, content).lower()] = partial(read_file, fullpath)
        return files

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
        img = pcxfile.read_pcx(data) if pcxfile.is_pcx(data) else Image.open(BytesIO(data))
        return self.__get_transparent_image(img)

    def __get_transparent_image(self, img):
        orig_color = (0, 255, 255, 255)
        replacement_color = (0, 0, 0, 0)
        data = np.array(img.convert('RGBA'))
        data[(data == orig_color).all(axis = -1)] = replacement_color
        return Image.fromarray(data, mode='RGBA')

    def __load_animation(self, mod_id, path):
        """Returns functions that load frames: result[group][frame]"""
        groups = {}

        data = self.__find(mod_id, path, [".def"])
        if data is not None:
            with deffile.open(BytesIO(data)) as d:
                for group in d.get_groups():
                    groups[group] = [partial(self.__read_def_frame, d, group, x) for x in range(d.get_frame_count(group))]

        data = self.__find(mod_id, path, [".json"])
        if data is not None:
            config = load_vcmi_json(data)
            basepath = config.get("basepath", "")
            for sequence in config.get("sequences", []):
                groups[sequence.get("group", 0)] = [partial(self.__load_image, mod_id, basepath + x) for x in sequence["frames"]]
            for image in config.get("images", []):
                frames = groups.setdefault(image.get("group", 0), [])
                frames.extend([lambda: None] * (image.get("frame", 0) + 1 - len(frames)))
                if "file" in image:
                    frames[image.get("frame", 0)] = partial(self.__load_image, mod_id, basepath + image["file"])
                elif "defFile" in image:
                    frames[image.get("frame", 0)] = partial(self.__load_frame, mod_id, basepath + image["defFile"], image.get("defGroup", 0), image.get("defFrame", 0))

        return groups

    def __read_def_frame(self, d, group, frame):
        try:
            return d.read_image('combined', group, frame)
        except TypeError: # homm3data fails on frames without image data
            return None

    def __load_frame(self, mod_id, path, group, frame):
        frames = self.__load_animation(mod_id, path).get(group, [])
        return frames[frame]() if frame < len(frames) else None

    def get_image(self, mod_id, path):
        """Returns image, or first frame of an animation, or None if there is no such file"""
        img = self.__load_image(mod_id, path)
        return img if img is not None else self.__load_frame(mod_id, path, 0, 0)

    def get_image_html(self, mod_id, path):
        img = self.get_image(mod_id, path)
        return self.to_html(img) if img is not None else ""

    def get_animation_html(self, mod_id, path):
        """Returns first group of an animation as GIF"""
        groups = self.__load_animation(mod_id, path)
        if not groups:
            return ""
        frames = [x() for x in groups[min(groups)]]
        frames = [x for x in frames if x is not None]
        boxes = [x for x in (frame.convert("RGBa").getbbox() for frame in frames) if x is not None]
        if not boxes:
            return ""
        bounding_box = (min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes))
        frames = [x.crop(bounding_box) for x in frames]
        return self.to_html(frames[0], format="GIF", append_images=frames[1:], save_all=True, duration=100, loop=0, disposal=2)

    def to_html(self, img, format="PNG", **kwargs):
        buffered = BytesIO()
        img.save(buffered, format=format, **kwargs)
        return "data:image/" + format.lower() + ";base64," + base64.b64encode(buffered.getvalue()).decode()
