"""Reads the mods and their submods, and converts exported game objects into data that is shown on their pages"""
import logging
import re

from markupsafe import escape
from PIL import Image

from helper import get_mod_description
from mod_media import ModMedia

log = logging.getLogger('VCMI')

CANVAS_SIZE = (1000, 1000)

def format_text(text, title=""):
    """Converts text of the game to HTML. Highlighted text is in curly brackets: {text} or {color|text}"""
    text = re.sub(r"\{(?:[^{}|]*\|)?([^{}]*)\}", lambda x: f"\0{x[1]}\1", text.replace("\r\n", "\n").strip())
    # title is usually repeated in the first line
    first_line, _, other = text.partition("\n")
    if re.sub(r"[\0\1]", "", first_line).strip().lower() == title.strip().lower() or (first_line.startswith("\0") and first_line.rstrip().endswith("\1") and other):
        text = other.strip()
    html = str(escape(text)).replace("\0", "<b>").replace("\1", "</b>")
    return re.sub(r"\n+", "<br>", html)

def split_words(identifier):
    """Returns readable text for identifiers such as 'rightHand' or 'mod:fireNewt'"""
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", identifier.split(":")[-1]).replace("_", " ")
    return words.lower()

class ContentReader:
    """Reads game objects of a single submod"""

    def __init__(self, mod_id, config, media, images):
        self.__mod_id = mod_id
        self.__config = config
        self.__media = media
        self.__images = images
        self.has_errors = False

    def read(self):
        """Returns lists of objects by type, without types that the submod does not have"""
        content = {
            "towns": self.__process_objects("factions", self.__read_town),
            "creatures": sorted(self.__process_special_objects("creatures", self.__read_creature), key=lambda x: (x["level"], x["ai_value"])),
            "heroes": self.__process_objects("heroes", self.__read_hero),
            "artifacts": self.__process_objects("artifacts", self.__read_artifact),
            "spells": sorted(self.__process_special_objects("spells", self.__read_spell), key=lambda x: (x["level"], x["name"]))
        }
        return {k: v for k, v in content.items() if v}

    def __process_objects(self, content_type, function):
        """Returns results of function for all objects, except None. Objects with unexpected configuration are skipped"""
        results = []
        for name, config in self.__config.get(content_type, {}).items():
            try:
                result = function(config)
                if result is not None:
                    result["id"] = name
                results.append(result)
            except Exception:
                log.exception(f'failed to process {content_type} {self.__mod_id}:{name}')
                self.has_errors = True
        return [x for x in results if x is not None]

    def __process_special_objects(self, content_type, function):
        """Special objects are shown separately, unless the submod has no others"""
        results = self.__process_objects(content_type, function)
        if all(x["is_special"] for x in results):
            for x in results:
                x["is_special"] = False
        return results

    def __save_icon(self, path):
        img = self.__media.get_image(self.__mod_id, path) if path else None
        return self.__images.save_icon(img) if img is not None else None

    def __read_creature(self, creature):
        if "name" not in creature:
            return None
        graphics = creature["graphics"]
        frames = self.__media.get_animation(self.__mod_id, graphics["animation"]) if "animation" in graphics else []
        damage = creature.get("damage", {"min": 0, "max": 0})
        return {
            "name": creature["name"]["singular"],
            "faction": creature.get("faction"),
            "damage": [damage["min"], damage["max"]],
            "level": creature.get("level", 0),
            "is_special": bool(creature.get("special")),
            "ai_value": creature.get("aiValue", 0),
            "icon": self.__save_icon(graphics.get("iconLarge")),
            "animation": {"image": self.__images.save_animation(frames), "width": frames[0].width, "height": frames[0].height} if frames else None,
            "stats": {
                "Attack": creature.get("attack"),
                "Defense": creature.get("defense"),
                "Damage": damage["min"] if damage["min"] == damage["max"] else f'{damage["min"]}–{damage["max"]}',
                "Health": creature.get("hitPoints"),
                "Speed": creature.get("speed"),
                "Growth": creature.get("growth"),
                "AI value": creature.get("aiValue")
            }
        }

    def __read_spell(self, spell):
        if "name" not in spell or "iconBook" not in spell.get("graphics", {}):
            return None
        levels = spell.get("levels", {})
        descriptions = [levels[x]["description"] for x in ["none", "basic"] if levels.get(x, {}).get("description")]
        is_special = spell.get("type") == "ability" or bool(spell.get("flags", {}).get("special"))
        return {
            "name": spell["name"],
            "level": spell.get("level", 0),
            "is_special": is_special,
            "icon": self.__save_icon(spell["graphics"]["iconBook"]),
            "schools": [split_words(k) for k, v in spell.get("school", {}).items() if v],
            "details": [split_words(k) for k, v in spell.get("school", {}).items() if v] + ([] if is_special else [f'level {spell.get("level", 0)}']),
            "description": format_text(descriptions[0], spell["name"]) if descriptions else ""
        }

    def __read_artifact(self, artifact):
        if "text" not in artifact or "slot" not in artifact or "image" not in artifact.get("graphics", {}):
            return None
        slots = artifact["slot"] if isinstance(artifact["slot"], list) else [artifact["slot"]]
        slots = list(dict.fromkeys(split_words(x) for x in slots))
        name = artifact["text"]["name"]
        return {
            "name": name,
            "icon": self.__save_icon(artifact["graphics"]["image"]),
            "class": split_words(artifact.get("class") or ""),
            "slots": slots,
            "details": [split_words(x) for x in [artifact.get("class")] if x] + slots,
            "description": format_text(artifact["text"].get("description", ""), name)
        }

    def __read_hero(self, hero):
        if "texts" not in hero or "large" not in hero.get("images", {}):
            return None
        texts = hero["texts"]
        return {
            "name": texts["name"],
            "icon": self.__save_icon(hero["images"]["large"]),
            "class": split_words(hero.get("class") or ""),
            "gender": "female" if hero.get("female") else "male",
            "details": ["female" if hero.get("female") else "male"] + [split_words(x) for x in [hero.get("class")] if x],
            "specialty": texts["specialty"]["name"],
            "description": format_text(texts["biography"], texts["name"])
        }

    def __read_town(self, faction):
        town = faction.get("town", {})
        if "structures" not in town or "townBackground" not in town:
            return None
        structures = sorted((x for x in town["structures"].values() if x), key=lambda x: x.get("z", 0))
        screen = self.__compose([(town["townBackground"], 0, 0)] + [(x["animation"], x["x"], x["y"]) for x in structures])
        puzzle_map = faction.get("puzzleMap")
        puzzle = self.__compose([(f'{puzzle_map["prefix"]}{i:02}', x["x"], x["y"]) for i, x in enumerate(puzzle_map["pieces"])]) if puzzle_map else None
        return {
            "name": faction.get("name", ""),
            "alignment": faction.get("alignment"),
            "description": format_text(faction.get("description", "")),
            "details": [x + " alignment" for x in [faction.get("alignment")] if x],
            "screen": self.__images.save_picture(screen) if screen else None,
            "puzzle": self.__images.save_picture(puzzle) if puzzle else None
        }

    def __compose(self, parts):
        """parts -- path and position of images, in drawing order. Returns None if there are no images"""
        canvas = Image.new('RGBA', CANVAS_SIZE, (0, 0, 0, 0))
        for path, x, y in parts:
            img = self.__media.get_image(self.__mod_id, path)
            if img is not None:
                canvas.paste(img, (x, y), img)
        box = canvas.getbbox()
        return canvas.crop(box) if box else None

def get_submods(mod_id, mod, storage, server, images, cache):
    """Returns the mod and its submods with their content, and whether all objects were read"""
    submods = cache.load(mod_id + ".content")
    if submods is not None:
        return submods, True

    dependencies = storage.get_dependencies(mod_id)
    root_ids = [mod_id] + sorted({x.split(".")[0] for x in dependencies} - {mod_id})
    submods, is_complete = read_submods(mod_id, mod, root_ids, dependencies, storage, server, images)
    if is_complete:
        cache.store(mod_id + ".content", root_ids, submods)
    return submods, is_complete

def read_submods(mod_id, mod, root_ids, dependencies, storage, server, images):
    states = {x: True for x in dependencies} | {x: False for x in storage.get_conflicting_submods(mod_id, dependencies)}
    # VCMI only loads translations into language of the game
    language = mod.get("language", "english") if mod["modType"] == "Translation" else "english"
    config = server.export(mod_id, {x: storage.get_path(x) for x in root_ids}, states, language)
    media = ModMedia({k: v for x in root_ids for k, v in storage.get_mods(x).items()})

    submods = []
    is_complete = True
    for submod_id, path in storage.get_mods(mod_id).items():
        log.info('read content of ' + submod_id)
        submod = storage.get_mod_config(path)
        reader = ContentReader(submod_id, config.get(submod_id, {}), media, images)
        submods.append({"id": submod_id, "name": submod["name"], "description": get_mod_description(submod), "content": reader.read()})
        is_complete = is_complete and not reader.has_errors
    return submods, is_complete
