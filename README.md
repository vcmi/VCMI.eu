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
- To use an executable that is not in `PATH`, set `VCMI_SERVER` to its path
