import os
import traceback

from mdutils.mdutils import MdUtils
from mdutils.tools import Html
from mdutils.tools.Link import Inline
from PIL import Image
import re
import logging
log = logging.getLogger('VCMI')

from mod_media import ModMedia
from helper import get_mod_description, get_value_if_exists, url_ok

def format_text(text):
    return text.replace("\r\n", "<br/>").replace("\n", "<br/>").replace("|", "&#124;")

def build_mod_page(mod_id, mod, storage, server):
    try:
        os.makedirs("docs/Mod Repository/" + mod["modType"], exist_ok=True)
        mdMod = MdUtils(file_name='docs/Mod Repository/' + mod["modType"] + '/' + mod["name"])

        mdMod.new_header(level=1, title=mod["name"])
        mdMod.new_header(level=2, title="Description")
        description = get_mod_description(mod)
        if description:
            mdMod.new_line(re.sub(r"<[^>]*>", "", description.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n").replace("<p", "\n<p")).replace("\n", "<br />"))
        mdMod.new_header(level=2, title="Version")
        mdMod.new_line(mod["version"])
        if "author" in mod:
            mdMod.new_header(level=2, title="Author")
            mdMod.new_line(re.sub(r"<[^>]*>", "", mod["author"]))
        if "contact" in mod:
            mdMod.new_header(level=2, title="Contact")
            mdMod.new_line(re.sub(r"<[^>]*>", "", mod["contact"]))
        mdMod.new_header(level=2, title="Repository")
        mdMod.new_line(Inline.new_link("/".join(mod["download"].split("/")[:5]), text="View mod on GitHub"))
        if "screenshots" in mod:
            mdMod.new_header(level=2, title="Screenshots")
            mdMod.write('<p>')
            for i, screenshot in enumerate(mod["screenshots"]):
                if url_ok(screenshot):
                    mdMod.new_paragraph(Html.image(path=screenshot, size='100'))
            mdMod.write('</p>')

        mdMod.new_header(level=2, title="Submods")
        mods = storage.get_mods(mod_id)
        dependencies = storage.get_dependencies(mod_id)
        root_ids = [mod_id] + sorted({x.split(".")[0] for x in dependencies} - {mod_id})
        config = server.export(mod_id, {x: storage.get_path(x) for x in root_ids}, dependencies)
        m = ModMedia({k: v for x in root_ids for k, v in storage.get_mods(x).items()})
        for submod_id, path in mods.items():
            item = {"id": submod_id, "name": storage.get_mod_config(path)["name"], "config": config.get(submod_id, {})}
            mdMod.new_header(level=3, title=item["name"])
            create_creature_table(mdMod, item, m)
            create_town_screen(mdMod, item, m)
            create_puzzle_map(mdMod, item, m)
            create_spell_table(mdMod, item, m)
            create_artifact_table(mdMod, item, m)
            create_hero_table(mdMod, item, m)
        mdMod.create_md_file()
    except Exception as e:
        log.error('Error: ' + traceback.format_exc())

def create_creature_table(md, mod, media):
    log.info('create creature table for ' + mod["name"])
    if "creatures" in mod["config"]:
        header = ["Name", "Image", "Anim", "Level", "Attack", "Defense", "Damage", "Speed", "HitPoints", "Growth", "AiValue"]
        mdModTable = header.copy()
        for k, v in mod["config"]["creatures"].items():
            if "name" in v:
                image = ""
                imageAnim = ""
                if "animation" in v["graphics"]:
                    imageAnim = Html.image(path=media.get_animation_html(mod["id"], v["graphics"]["animation"]), size='50')
                if "iconLarge" in v["graphics"]:
                    image = Html.image(path=media.get_image_html(mod["id"], v["graphics"]["iconLarge"]), size='50')
                mdModTable.extend([
                    v["name"]["singular"],
                    image,
                    imageAnim,
                    get_value_if_exists(v, "level"),
                    get_value_if_exists(v, "attack"),
                    get_value_if_exists(v, "defense"),
                    str(v["damage"]["min"]) + " - " + str(v["damage"]["max"]) if "damage" in v else "",
                    get_value_if_exists(v, "speed"),
                    get_value_if_exists(v, "hitPoints"),
                    get_value_if_exists(v, "growth"),
                    get_value_if_exists(v, "aiValue")
                ])
        if(len(mdModTable) > len(header)):
            md.new_header(level=4, title="Creatures")
            md.new_table(columns=len(header), rows=int(len(mdModTable)/len(header)), text=mdModTable, text_align='center')

def create_spell_table(md, mod, media):
    log.info('create spell table for ' + mod["name"])
    if "spells" in mod["config"]:
        header = ["Name", "Description", "Schools", "Image"]
        mdModTable = header.copy()
        for k, v in mod["config"]["spells"].items():
            if "name" in v:
                try: description = v["levels"]["none"]["description"]
                except:
                    try: description = v["levels"]["basic"]["description"]
                    except: description = ""
                if "graphics" in v and "iconBook" in v["graphics"]:
                    image = Html.image(path=media.get_image_html(mod["id"], v["graphics"]["iconBook"]), size='50')
                    mdModTable.extend([
                        format_text(v["name"]),
                        format_text(description),
                        ", ".join([k for k, v in v["school"].items() if v == True]),
                        image
                    ])
        if(len(mdModTable) > len(header)):
            md.new_header(level=4, title="Spells")
            md.new_table(columns=len(header), rows=int(len(mdModTable)/len(header)), text=mdModTable, text_align='center')

def create_artifact_table(md, mod, media):
    log.info('create artifact table for ' + mod["name"])
    if "artifacts" in mod["config"]:
        header = ["Name", "Description", "Slot", "Image"]
        mdModTable = header.copy()
        for k, v in mod["config"]["artifacts"].items():
            if "text" in v:
                if "graphics" in v and "image" in v["graphics"] and "slot" in v:
                    image = Html.image(path=media.get_image_html(mod["id"], v["graphics"]["image"]), size='50')
                    slots = v["slot"] if isinstance(v["slot"], list) else [v["slot"]]
                    mdModTable.extend([
                        format_text(v["text"]["name"]),
                        format_text(v["text"].get("description", "")),
                        ", ".join(slots).lower(),
                        image
                    ])
        if(len(mdModTable) > len(header)):
            md.new_header(level=4, title="Artifacts")
            md.new_table(columns=len(header), rows=int(len(mdModTable)/len(header)), text=mdModTable, text_align='center')

def create_hero_table(md, mod, media):
    log.info('create hero table for ' + mod["name"])
    if "heroes" in mod["config"]:
        header = ["Name", "Biography", "Gender", "Image", "Specialty"]
        mdModTable = header.copy()
        for k, v in mod["config"]["heroes"].items():
            if "texts" in v:
                if "images" in v and "large" in v["images"]:
                    image = Html.image(path=media.get_image_html(mod["id"], v["images"]["large"]), size='50')
                    mdModTable.extend([
                        format_text(v["texts"]["name"]),
                        format_text(v["texts"]["biography"]),
                        ("female" if v["female"] else "male") if "female" in v else "male",
                        image,
                        v["texts"]["specialty"]["name"]
                    ])
        if(len(mdModTable) > len(header)):
            md.new_header(level=4, title="Heroes")
            md.new_table(columns=len(header), rows=int(len(mdModTable)/len(header)), text=mdModTable, text_align='center')

def create_town_screen(md, mod, media):
    log.info('create town screen for ' + mod["name"])
    if "factions" in mod["config"]:
        for k, v in mod["config"]["factions"].items():
            if "town" in v and "structures" in v["town"] and "townBackground" in v["town"]:
                md.new_header(level=4, title="Townscreen")
                img = Image.new('RGBA', (1000, 1000), (0, 0, 0, 0))
                tmp_img = media.get_image(mod["id"], v["town"]["townBackground"])
                if tmp_img != None:
                    img.paste(tmp_img, (0, 0), tmp_img)
                for v2 in sorted((x for x in v["town"]["structures"].values() if x), key=lambda x: x.get("z", 0)):
                    tmp_img = media.get_image(mod["id"], v2["animation"])
                    if tmp_img != None:
                        img.paste(tmp_img, (v2["x"], v2["y"]), tmp_img)
                img = img.crop(img.getbbox())
                md.new_paragraph(Html.image(path=media.to_html(img), size='300'))

def create_puzzle_map(md, mod, media):
    log.info('create puzzle map for ' + mod["name"])
    if "factions" in mod["config"]:
        for k, v in mod["config"]["factions"].items():
            if "puzzleMap" in v:
                md.new_header(level=4, title="Puzzlemap")
                img = Image.new('RGBA', (1000, 1000), (0, 0, 0, 0))
                prefix = v["puzzleMap"]["prefix"]
                for i, item in enumerate(v["puzzleMap"]["pieces"]):
                    tmp_img = media.get_image(mod["id"], prefix + str(i).zfill(2))
                    if tmp_img != None:
                        img.paste(tmp_img, (item["x"], item["y"]), tmp_img)
                img = img.crop(img.getbbox())
                md.new_paragraph(Html.image(path=media.to_html(img), size='300'))
