import logging
import os

from mdutils.mdutils import MdUtils
from mdutils.tools import Html
from mdutils.tools.Link import Inline
from PIL import Image

from helper import add_table, format_table_cell, get_mod_description, html_to_text, strip_tags, url_ok
from mod_media import ModMedia, to_html

log = logging.getLogger('VCMI')

def build_mod_page(mod_id, mod, storage, server):
    """Returns false if the page is missing or incomplete"""
    try:
        directory = f'docs/Mod Repository/{mod["modType"]}'
        os.makedirs(directory, exist_ok=True)
        md = MdUtils(file_name=f'{directory}/{mod["name"]}')

        add_mod_info(md, mod)
        add_screenshots(md, mod)
        is_complete = try_add_submods(md, mod_id, mod, storage, server)
        md.create_md_file()
        return is_complete
    except Exception:
        log.exception('failed to build page of ' + mod_id)
        return False

def add_mod_info(md, mod):
    md.new_header(level=1, title=mod["name"])
    md.new_header(level=2, title="Description")
    description = get_mod_description(mod)
    if description:
        md.new_line(html_to_text(description).replace("\n", "<br />"))
    md.new_header(level=2, title="Version")
    md.new_line(mod["version"])
    if "author" in mod:
        md.new_header(level=2, title="Author")
        authors = mod["author"] if isinstance(mod["author"], list) else [mod["author"]]
        md.new_line(strip_tags(", ".join(authors)))
    if "contact" in mod:
        md.new_header(level=2, title="Contact")
        md.new_line(strip_tags(mod["contact"]))
    md.new_header(level=2, title="Repository")
    # https://github.com/<owner>/<repository>
    md.new_line(Inline.new_link("/".join(mod["download"].split("/")[:5]), text="View mod on GitHub"))

def add_screenshots(md, mod):
    if "screenshots" not in mod:
        return
    md.new_header(level=2, title="Screenshots")
    md.write('<p>')
    for screenshot in mod["screenshots"]:
        if url_ok(screenshot):
            md.new_paragraph(Html.image(path=screenshot, size='100'))
    md.write('</p>')

def try_add_submods(md, mod_id, mod, storage, server):
    """Returns false on failure. Page without submods is still useful, and is linked from the overview"""
    md.new_header(level=2, title="Submods")
    try:
        return add_submods(md, mod_id, mod, storage, server)
    except Exception:
        log.exception('failed to add submods of ' + mod_id)
        return False

def add_submods(md, mod_id, mod, storage, server):
    dependencies = storage.get_dependencies(mod_id)
    root_ids = [mod_id] + sorted({x.split(".")[0] for x in dependencies} - {mod_id})
    submods = {x: True for x in dependencies} | {x: False for x in storage.get_conflicting_submods(mod_id, dependencies)}
    # VCMI only loads translations into language of the game
    language = mod.get("language", "english") if mod["modType"] == "Translation" else "english"
    config = server.export(mod_id, {x: storage.get_path(x) for x in root_ids}, submods, language)
    media = ModMedia({k: v for x in root_ids for k, v in storage.get_mods(x).items()})

    is_complete = True
    for submod_id, path in storage.get_mods(mod_id).items():
        log.info('create tables for ' + submod_id)
        md.new_header(level=3, title=storage.get_mod_config(path)["name"])
        section = SubmodSection(md, submod_id, config.get(submod_id, {}), media)
        section.add_content()
        is_complete = is_complete and not section.has_errors
    return is_complete

class SubmodSection:
    """Adds game objects of a single submod to the page"""

    def __init__(self, md, mod_id, config, media):
        self.__md = md
        self.__mod_id = mod_id
        self.__config = config
        self.__media = media
        self.has_errors = False

    def add_content(self):
        self.__add_table("Creatures", ["Name", "Image", "Anim", "Level", "Attack", "Defense", "Damage", "Speed", "HitPoints", "Growth", "AiValue"],
            self.__process_objects("creatures", self.__create_creature_row))
        self.__process_objects("factions", self.__add_town_screen)
        self.__process_objects("factions", self.__add_puzzle_map)
        self.__add_table("Spells", ["Name", "Description", "Schools", "Image"], self.__process_objects("spells", self.__create_spell_row))
        self.__add_table("Artifacts", ["Name", "Description", "Slot", "Image"], self.__process_objects("artifacts", self.__create_artifact_row))
        self.__add_table("Heroes", ["Name", "Biography", "Gender", "Image", "Specialty"], self.__process_objects("heroes", self.__create_hero_row))

    def __process_objects(self, content_type, function):
        """Returns results of function for all objects, except None. Objects with unexpected configuration are skipped"""
        results = []
        for name, config in self.__config.get(content_type, {}).items():
            try:
                results.append(function(config))
            except Exception:
                log.exception(f'failed to process {content_type} {self.__mod_id}:{name}')
                self.has_errors = True
        return [x for x in results if x is not None]

    def __add_table(self, title, header, rows):
        if rows:
            self.__md.new_header(level=4, title=title)
            add_table(self.__md, header, rows)

    def __create_icon(self, path):
        return Html.image(path=self.__media.get_image_html(self.__mod_id, path), size='50')

    def __create_creature_row(self, creature):
        if "name" not in creature:
            return None
        graphics = creature["graphics"]
        damage = creature.get("damage")
        return [
            creature["name"]["singular"],
            self.__create_icon(graphics["iconLarge"]) if "iconLarge" in graphics else "",
            Html.image(path=self.__media.get_animation_html(self.__mod_id, graphics["animation"]), size='50') if "animation" in graphics else "",
            creature.get("level", ""),
            creature.get("attack", ""),
            creature.get("defense", ""),
            f'{damage["min"]} - {damage["max"]}' if damage else "",
            creature.get("speed", ""),
            creature.get("hitPoints", ""),
            creature.get("growth", ""),
            creature.get("aiValue", "")
        ]

    def __create_spell_row(self, spell):
        if "name" not in spell or "iconBook" not in spell.get("graphics", {}):
            return None
        levels = spell.get("levels", {})
        descriptions = [levels[x]["description"] for x in ["none", "basic"] if "description" in levels.get(x, {})]
        return [
            format_table_cell(spell["name"]),
            format_table_cell(descriptions[0] if descriptions else ""),
            ", ".join(k for k, v in spell["school"].items() if v),
            self.__create_icon(spell["graphics"]["iconBook"])
        ]

    def __create_artifact_row(self, artifact):
        if "text" not in artifact or "slot" not in artifact or "image" not in artifact.get("graphics", {}):
            return None
        slots = artifact["slot"] if isinstance(artifact["slot"], list) else [artifact["slot"]]
        return [
            format_table_cell(artifact["text"]["name"]),
            format_table_cell(artifact["text"].get("description", "")),
            ", ".join(slots).lower(),
            self.__create_icon(artifact["graphics"]["image"])
        ]

    def __create_hero_row(self, hero):
        if "texts" not in hero or "large" not in hero.get("images", {}):
            return None
        texts = hero["texts"]
        return [
            format_table_cell(texts["name"]),
            format_table_cell(texts["biography"]),
            "female" if hero.get("female") else "male",
            self.__create_icon(hero["images"]["large"]),
            texts["specialty"]["name"]
        ]

    def __add_town_screen(self, faction):
        town = faction.get("town", {})
        if "structures" not in town or "townBackground" not in town:
            return
        structures = sorted((x for x in town["structures"].values() if x), key=lambda x: x.get("z", 0))
        self.__add_composed_image("Townscreen", [(town["townBackground"], 0, 0)] + [(x["animation"], x["x"], x["y"]) for x in structures])

    def __add_puzzle_map(self, faction):
        if "puzzleMap" not in faction:
            return
        puzzle_map = faction["puzzleMap"]
        self.__add_composed_image("Puzzlemap", [(f'{puzzle_map["prefix"]}{i:02}', x["x"], x["y"]) for i, x in enumerate(puzzle_map["pieces"])])

    def __add_composed_image(self, title, parts):
        """parts -- path and position of images, in drawing order"""
        canvas = Image.new('RGBA', (1000, 1000), (0, 0, 0, 0))
        for path, x, y in parts:
            img = self.__media.get_image(self.__mod_id, path)
            if img is not None:
                canvas.paste(img, (x, y), img)
        self.__md.new_header(level=4, title=title)
        self.__md.new_paragraph(Html.image(path=to_html(canvas.crop(canvas.getbbox())), size='300'))
