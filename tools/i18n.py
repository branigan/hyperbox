#!/usr/bin/env python3
"""Translation packs: the Qt `.ts` files in crates/app/i18n (see crates/app/src/i18n.rs).

    i18n update [lang ...]   find every qsTr() word in the QML and add the new ones to each pack
                             (or to the packs named; a name with no pack yet starts one: es_419)
    i18n stats               how much of each pack is done

A word with no translation, or one still marked unfinished, shows in English. The packs keep no
file names or line numbers, so a change elsewhere in the QML does not change them.
`LUPDATE` names Qt's lupdate; else the one beside qmake (`QMAKE`), else the first on the path.
"""

import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKS = ROOT / "crates/app/i18n"
QML = [ROOT / "crates/app/qml", ROOT / "crates/ui/qml"]
NAME = re.compile(r"^[a-z]{2,3}(_[A-Z]{2}|_[0-9]{3})?$")


def lupdate():
    if os.environ.get("LUPDATE"):
        return os.environ["LUPDATE"]
    qmake = os.environ.get("QMAKE", "qmake6")
    for key in ("QT_HOST_BINS", "QT_INSTALL_BINS"):
        try:
            bins = subprocess.run([qmake, "-query", key], capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            continue
        tool = Path(bins) / ("lupdate.exe" if os.name == "nt" else "lupdate")
        if tool.is_file():
            return str(tool)
    for tool in ("lupdate6", "lupdate-qt6", "lupdate"):
        if shutil.which(tool):
            return tool
    sys.exit("lupdate not found: install Qt's Linguist tools, or set LUPDATE")


def packs():
    return sorted(PACKS.glob("hyperbox_*.ts"))


def update(names):
    if names:
        for name in names:
            if not NAME.match(name):
                sys.exit(f"{name}: a pack name is a language, with an optional region (es, es_419, pt_BR)")
        files = [PACKS / f"hyperbox_{name}.ts" for name in names]
    else:
        files = packs()
        if not files:
            sys.exit("no pack yet: name one (tools/i18n.py update es)")
    PACKS.mkdir(parents=True, exist_ok=True)
    tool = lupdate()
    for file in files:
        language = file.stem.removeprefix("hyperbox_")
        subprocess.run(
            [tool, "-silent", "-locations", "none", "-extensions", "qml,js",
             "-source-language", "en", "-target-language", language,
             *map(str, QML), "-ts", str(file)],
            check=True,
        )
        print(f"{file.relative_to(ROOT)}: {summary(file)}")


def summary(file):
    done = unfinished = gone = 0
    for message in ET.parse(file).getroot().iter("message"):
        # lupdate marks a new word unfinished, and a word that left the QML vanished.
        kind = message.find("translation").get("type", "")
        if kind in ("vanished", "obsolete"):
            gone += 1
        elif kind == "unfinished":
            unfinished += 1
        else:
            done += 1
    total = done + unfinished
    share = 100 * done // total if total else 0
    return f"{done} of {total} words done ({share}%), {gone} no longer in the app"


def stats():
    for file in packs():
        print(f"{file.stem.removeprefix('hyperbox_')}: {summary(file)}")


def main():
    args = sys.argv[1:]
    if args[:1] == ["update"]:
        update(args[1:])
    elif args == ["stats"]:
        stats()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
