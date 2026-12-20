import io
import os
import shutil
import tempfile
import zipfile

from build_changelog import build_changelog
from helper import download

ARCHIVE_URL = "https://github.com/vcmi/vcmi/archive/refs/heads/{}.zip"
# the documentation of the first branch is shown by default, the others are in a directory named after their branch
DOCS_BRANCHES = ["master", "develop"]

def extract(data, path):
    """Returns directory of the extracted repository"""
    with zipfile.ZipFile(io.BytesIO(data), "r") as z:
        z.extractall(path)
    [name] = os.listdir(path)
    return os.path.join(path, name)

def exclude_from_search(path):
    """Search would otherwise find each page in several versions"""
    for directory, _, filenames in os.walk(path):
        for filename in filenames:
            if filename.endswith(".md"):
                with open(os.path.join(directory, filename), "r+", encoding="utf-8") as file:
                    text = file.read()
                    front_matter = "search:\n  exclude: true\n"
                    text = "---\n" + front_matter + text[4:] if text.startswith("---\n") else f"---\n{front_matter}---\n\n{text}"
                    file.seek(0)
                    file.write(text)

def build_extract_main_repo(branch):
    """branch -- branch of VCMI whose changelog is shown"""
    with tempfile.TemporaryDirectory() as tempdirname:
        repos = {x: extract(download(ARCHIVE_URL.format(x)), os.path.join(tempdirname, x)) for x in dict.fromkeys([*DOCS_BRANCHES, branch])}

        shutil.move(os.path.join(repos[DOCS_BRANCHES[0]], 'docs'), 'docs')
        for name in DOCS_BRANCHES[1:]:
            shutil.move(os.path.join(repos[name], 'docs'), os.path.join('docs', name))
            exclude_from_search(os.path.join('docs', name))
        shutil.copytree('additional/docs', 'docs', dirs_exist_ok=True)
        shutil.copytree('static', 'docs', dirs_exist_ok=True)

        with open(os.path.join(repos[branch], 'ChangeLog.md'), encoding="utf-8") as file:
            build_changelog(file.read())
