import io
import os
import re
import shutil
import tempfile
import zipfile

CHANGELOG_HEADER = "---\nhide:\n  - navigation\ntoc_depth: 2\n---\n\n# Changelog\n"

def build_extract_main_repo(data):
    with tempfile.TemporaryDirectory() as tempdirname:
        with zipfile.ZipFile(io.BytesIO(data), "r") as z:
            z.extractall(tempdirname)
        repo = os.path.join(tempdirname, 'vcmi-develop')

        shutil.move(os.path.join(repo, 'docs'), 'docs')
        shutil.copytree('additional/docs', 'docs', dirs_exist_ok=True)
        shutil.copytree('static', 'docs', dirs_exist_ok=True)

        with open(os.path.join(repo, 'ChangeLog.md'), "r") as file:
            changelog = re.sub(r"^# .*\n?", "", file.read(), flags=re.MULTILINE)
        with open('docs/ChangeLog.md', "w") as file:
            file.write(CHANGELOG_HEADER + changelog)
