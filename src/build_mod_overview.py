from build_mod_browser import build_mod_browser
from mod_description import get_language_name, get_languages, get_page, get_summary, get_translations
from templating import write_page

TYPE_ICONS = {
    "AI": "material/brain", "Artifacts": "material/ring", "Campaigns": "material/flag-variant", "Creatures": "material/paw", "Expansion": "material/star-four-points",
    "Graphical": "material/palette", "Heroes": "material/account-star", "Interface": "material/monitor-dashboard", "Maps": "material/map", "Mechanics": "material/cog",
    "Music": "material/music", "Objects": "material/pine-tree", "Skills": "material/school", "Spells": "material/auto-fix", "Templates": "material/vector-polygon",
    "Town": "material/castle", "Translation": "material/translate"
}

def build_mod_overview(mods, pages, images):
    """pages -- results of build_mod_page by mod ID"""
    cards = []
    for mod_id, mod in mods.items():
        page = pages[mod_id]
        cards.append({
            "name": mod["name"],
            "page": get_page(mod),
            "type": mod["modType"],
            "icon": TYPE_ICONS.get(mod["modType"], "material/puzzle"),
            "thumbnail": page["thumbnail"],
            "summary": get_summary(mod),
            "counts": [f"{count} {name if count != 1 else name.removesuffix('s').replace('heroe', 'hero')}" for name, count in page["counts"].items() if count],
            "languages": len(get_translations(mod)),
            "language_ids": get_languages(mod),
            "stars": mod.get("githubStars") or 0,
            "size": mod.get("downloadSize") or 0
        })
    cards.sort(key=lambda x: (-x["stars"], x["name"].lower()))

    types = {}
    for card in cards:
        types[card["type"]] = types.get(card["type"], 0) + 1
    types = dict(sorted(types.items(), key=lambda x: (-x[1], x[0])))

    languages = {x: get_language_name(x) for x in sorted({x for card in cards for x in card["language_ids"]}, key=get_language_name)}

    description = "Mods for VCMI: towns, creatures, heroes, maps, graphics and translations"
    write_page("docs/Mod Repository/Overview.md", "overview.md.jinja", "Mods", description, {
        "template": "mods.html",
        "hide": ["navigation", "toc"],
        "count": len(cards)
    }, cards=cards, types=types, languages=languages, counts=build_mod_browser(mods, pages, images), image=lambda x: "../../" + images.publish(x))
