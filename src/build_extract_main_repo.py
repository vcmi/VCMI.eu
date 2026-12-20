import io
import os
import shutil
import tempfile
import zipfile

from build_changelog import build_changelog

def build_extract_main_repo(data):
    with tempfile.TemporaryDirectory() as tempdirname:
        with zipfile.ZipFile(io.BytesIO(data), "r") as z:
            z.extractall(tempdirname)
        repo = os.path.join(tempdirname, 'vcmi-develop')

        shutil.move(os.path.join(repo, 'docs'), 'docs')
        shutil.copytree('additional/docs', 'docs', dirs_exist_ok=True)
        shutil.copytree('static', 'docs', dirs_exist_ok=True)

        with open(os.path.join(repo, 'ChangeLog.md'), encoding="utf-8") as file:
            build_changelog(file.read())
