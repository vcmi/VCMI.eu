# How to update

add new md file in `additional/docs/blog/posts`.

# How to build

Mod pages are generated from configuration exported by `vcmiserver`, so VCMI 1.8 or newer and `7z` are required:

```sh
pip install -r requirements.txt
pip install -e .
python3 src/build.py
mkdocs serve
```

- To build pages of only some mods, pass their IDs: `python3 src/build.py neutral-heroes moon-artifacts`
- Content of mods is cached in `.cache/mods` until their archive changes. Remove this directory to read all mods again
- To use an executable that is not in `PATH`, set `VCMI_SERVER` to its path

# How to update the shield on the home page

The 3D model and its fallback image are created from `tools/vcmi-shield-v3.blend` (requires Blender 5.0 or newer):

```sh
mkdir output
blender -b --factory-startup tools/vcmi-shield-v3.blend -P tools/build_shield.py -- "$PWD/output"
mv output/shield.glb static/assets/
mv output/shield.webp static/img/main/
```
