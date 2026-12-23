"""Operations on project documents. No mutation of source files."""

import json
import re
import shutil
import zipfile
from pathlib import Path
from uuid import uuid4

import engine


def snapshot(p, key):
    stack = p.setdefault(key, [])
    stack.append([{"file": m["file"], "ranges": m["ranges"]} for m in p["media"]])
    del stack[:-50]


def restore_edit(p, key):
    if not p.get(key):
        raise ValueError("Historique vide")
    snapshot(p, "redo" if key == "history" else "history")
    items = {m["file"]: m for m in p["media"]}
    ordered = []
    for entry in p[key].pop():
        item = items.pop(entry["file"], None)
        if item:
            item["ranges"] = entry["ranges"]
            ordered.append(item)
    p["media"] = ordered + list(items.values())


def validate_ranges(ranges, duration):
    last = 0
    if not isinstance(ranges, list):
        raise ValueError("Plages manquantes")
    for a, b in ranges:
        if type(a) is not int or type(b) is not int or not last <= a < b <= duration:
            raise ValueError("Points de coupe invalides")
        last = b


def archive(p, root, path):
    with zipfile.ZipFile(path, "w", allowZip64=True) as z:
        z.writestr("project.json", json.dumps({"version": 1, "project": p}))
        for m in p["media"]:
            z.write(root / m["file"], m["file"])


def recover(stream, root, created):
    with zipfile.ZipFile(stream) as z:
        if z.getinfo("project.json").file_size > 64 * 1024**2:
            raise ValueError("Manifeste trop volumineux")
        doc = json.loads(z.read("project.json"))
        if doc["version"] != 1:
            raise ValueError("Version de sauvegarde inconnue")
        p = doc["project"]
        result = dict(
            id=uuid4().hex,
            name=str(p["name"])[:90] + " · copie",
            busy=False,
            status="Projet restauré",
            media=[],
        )
        if sum(i.file_size for i in z.infolist()) > shutil.disk_usage(root).free:
            raise ValueError("Espace disque insuffisant")
        seen = set()
        for src in p["media"]:
            key = src["file"]
            if (
                not re.fullmatch(
                    r"[a-f0-9]{32}\.(mp4|mov|wav|mp3|mkv|webm|avi|m4a|flac|ogg)", key
                )
                or key in seen
            ):
                raise ValueError("Source invalide")
            seen.add(key)
            dest = root / (uuid4().hex + Path(key).suffix)
            with z.open(key) as data, dest.open("xb") as out:
                created.append(dest)
                shutil.copyfileobj(data, out)
            m = engine.probe(dest)
            validate_ranges(src["ranges"], m["duration"])
            words = src["words"]
            for x, y, w in words:
                if (
                    type(x) is not int
                    or type(y) is not int
                    or not 0 <= x <= y
                    or not isinstance(w, str)
                ):
                    raise ValueError("Sous-titres invalides")
            m.update(
                file=dest.name,
                name=str(src["name"]),
                ranges=src["ranges"],
                words=words,
                enhanced=src.get("enhanced") is True,
            )
            result["media"].append(m)
        return result
