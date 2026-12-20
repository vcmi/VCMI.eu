import hashlib
import logging
import os
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from PIL import Image

from helper import download

log = logging.getLogger('VCMI')

IMAGE_DIRECTORY = "assets/mods"
SCREENSHOT_SIZE = (1920, 1200)
THUMBNAIL_SIZE = (480, 270)

class ImageStore:
    """Stores images of mods. Images are identified by name, and only published ones are part of the website"""

    def __init__(self, directory, docs_path):
        self.__directory = directory
        self.__docs_path = docs_path
        self.__published = set()
        os.makedirs(directory, exist_ok=True)
        os.makedirs(os.path.join(docs_path, IMAGE_DIRECTORY), exist_ok=True)

    def __get_path(self, name):
        return os.path.join(self.__directory, name)

    def exists(self, name):
        return os.path.isfile(self.__get_path(name))

    def find_names(self, text):
        """Returns names of all images that the text contains"""
        return set(re.findall(r"\b[0-9a-f]{20}\.webp\b", text))

    def load(self, name):
        with Image.open(self.__get_path(name)) as img:
            return img.convert("RGB")

    def publish(self, name):
        """Adds image to the website and returns its path"""
        path = f"{IMAGE_DIRECTORY}/{name}"
        if name not in self.__published:
            shutil.copy(self.__get_path(name), os.path.join(self.__docs_path, path))
            self.__published.add(name)
        return path

    def remove_unpublished(self):
        for name in set(os.listdir(self.__directory)) - self.__published:
            os.remove(self.__get_path(name))

    def __save(self, img, **kwargs):
        buffered = BytesIO()
        img.save(buffered, format="WEBP", **kwargs)
        data = buffered.getvalue()
        # identical images, e.g. of creatures that are used in several mods, are only stored once
        name = hashlib.sha256(data).hexdigest()[:20] + ".webp"
        with open(self.__get_path(name), "wb") as file:
            file.write(data)
        return name

    def save_icon(self, img):
        return self.__save(img, lossless=True)

    def save_picture(self, img):
        return self.__save(img, quality=84)

    def save_animation(self, frames):
        return self.__save(frames[0], append_images=frames[1:], save_all=True, duration=100, loop=0, quality=82)

    def save_thumbnail(self, img):
        """Crops image to the same size as all other thumbnails"""
        width, height = img.size
        scale = max(THUMBNAIL_SIZE[0] / width, THUMBNAIL_SIZE[1] / height)
        img = img.resize((round(width * scale), round(height * scale)), Image.Resampling.LANCZOS)
        left, top = (img.width - THUMBNAIL_SIZE[0]) // 2, (img.height - THUMBNAIL_SIZE[1]) // 2
        return self.__save(img.crop((left, top, left + THUMBNAIL_SIZE[0], top + THUMBNAIL_SIZE[1])), quality=80)

    def save_screenshots(self, urls):
        """Returns names of images by URL, without those that can not be loaded"""
        def save(url):
            try:
                img = Image.open(BytesIO(download(url))).convert("RGB")
                img.thumbnail(SCREENSHOT_SIZE)
                return self.save_picture(img)
            except Exception as e:
                log.warning(f'failed to load screenshot {url}: {e}')
                return None

        with ThreadPoolExecutor(4) as executor:
            return {url: name for url, name in zip(urls, executor.map(save, urls)) if name is not None}
