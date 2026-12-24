"""Page with the dependencies between all mods"""
import json

from mod_description import get_page
from templating import write_page

# fields of mod.json, see docs/modders/Mod_File_Format.md of VCMI
RELATIONS = {"depends": "requires", "softDepends": "optional", "conflicts": "conflicts"}

def build_mod_graph(mod_repo, pages):
    """mod_repo -- all mods by ID. pages -- results of build_mod_page by ID of the mods that have a page"""
    submod_names = {x["id"].lower(): x["name"] for page in pages.values() for x in page["submods"]}
    edges = {}
    for mod_id, mod in mod_repo.items():
        for field, kind in RELATIONS.items():
            for entry in mod.get(field) or []:
                if not isinstance(entry, str):
                    continue
                entry = entry.lower()
                target = entry.split(".")[0]
                # mods that were removed from the repository can not be enabled anyway
                if target == mod_id or (target not in mod_repo and kind != "requires"):
                    continue
                parts = edges.setdefault((mod_id, target, kind), set())
                if entry != target:
                    parts.add(submod_names.get(entry, entry.split(".", 1)[1]))

    def get_name(mod_id):
        return mod_repo[mod_id]["name"] if mod_id in mod_repo else mod_id

    node_ids = sorted({x for edge in edges for x in edge[:2]}, key=lambda x: get_name(x).lower())
    index = {x: i for i, x in enumerate(node_ids)}
    nodes = [{"id": x, "name": get_name(x), "url": get_page(mod_repo[x]) + "/" if x in pages else None, "missing": x not in mod_repo} for x in node_ids]
    links = [{"s": index[s], "t": index[t], "k": k, "p": sorted(p)} for (s, t, k), p in sorted(edges.items())]

    rows = []
    for source in node_ids:
        relations = {kind: [] for kind in RELATIONS.values()}
        for link in links:
            if node_ids[link["s"]] == source:
                relations[link["k"]].append(nodes[link["t"]] | {"parts": link["p"]})
        if any(relations.values()):
            rows.append({"mod": nodes[index[source]], "relations": relations})

    required = {}
    for link in links:
        if link["k"] == "requires":
            required[link["t"]] = required.get(link["t"], 0) + 1
    most_required = [(nodes[k], v) for k, v in sorted(required.items(), key=lambda x: -x[1])[:5]]

    # an attribute, since instant navigation of the theme runs every script element of a page, also JSON
    data = json.dumps({"nodes": nodes, "links": links}, ensure_ascii=False, separators=(",", ":"))
    description = "How mods for VCMI depend on each other: which mods require other mods, can use them or conflict with them"
    # the navigation sorts files by name, and the tab of the mod repository opens the first one, Overview.md
    write_page("docs/Mod Repository/dependencies.md", "graph.md.jinja", "Dependencies of mods", description, {
        "template": "mod-graph.html",
        "hide": ["navigation", "toc"],
        "count": len(rows)
    }, rows=rows, most_required=most_required, data=data)
