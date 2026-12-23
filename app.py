import json
import os
import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import engine

root = Path(os.getenv("CADOVA_HOME", Path.home() / ".cadova-video")).resolve()


@contextmanager
def db():
    c = sqlite3.connect(root / "studio.db")
    try:
        with c:
            c.execute("begin immediate")
            yield c
    finally:
        c.close()


@asynccontextmanager
async def lifespan(app):
    root.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.execute("create table if not exists projects(id text primary key, data text)")
        c.execute(
            "update projects set data=json_set(data,'$.busy',0,'$.status','Interrompu au redémarrage') where json_extract(data,'$.busy')"
        )
    with ThreadPoolExecutor(max_workers=1) as pool:
        app.state.pool = pool
        yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local(request, next_call):
    if request.method != "GET" and request.headers.get("x-cadova") != "1":
        return Response(status_code=403)
    return await next_call(request)


def get(c, pid, write=False):
    row = c.execute("select data from projects where id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Projet introuvable")
    p = json.loads(row[0])
    if write and p["busy"]:
        raise HTTPException(409, "Traitement en cours")
    return p


def save(c, p):
    c.execute("insert or replace into projects values(?,?)", (p["id"], json.dumps(p)))


def media(p, mid):
    for m in p["media"]:
        if m["file"] == mid:
            return m
    raise HTTPException(404, "Source introuvable")


class Name(BaseModel):
    name: str = Field(max_length=100, pattern=r"\S")


@app.get("/api")
def projects():
    with db() as c:
        return [json.loads(r[0]) for r in c.execute("select data from projects")]


@app.post("/api")
def create(body: Name):
    p = dict(
        id=uuid4().hex, name=body.name.strip(), media=[], busy=False, status="Prêt"
    )
    with db() as c:
        save(c, p)
    return p


@app.post("/api/{pid}/import")
def upload(pid: str, file: UploadFile):
    with db() as c:
        get(c, pid, True)
    name = file.filename or "source"
    suffix = Path(name).suffix.lower()
    if suffix not in ".mp4 .mov .wav .mp3 .mkv .webm .avi .m4a .flac .ogg".split():
        raise HTTPException(422, "Format non pris en charge")
    path = root / (uuid4().hex + suffix)
    try:
        with path.open("xb") as f:
            shutil.copyfileobj(file.file, f)
        m = dict(name=name, file=path.name, **engine.probe(path))
        with db() as c:
            p = get(c, pid, True)
            p.pop("render", None)
            p["media"].append(m)
            p["status"] = "Import terminé"
            save(c, p)
    except Exception as e:
        path.unlink(missing_ok=True)
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(422, str(e))


@app.get("/api/{pid}/source/{mid}")
def source(pid: str, mid: str):
    with db() as c:
        return FileResponse(
            root / media(get(c, pid), mid)["file"],
            headers={"X-Content-Type-Options": "nosniff"},
        )


@app.post("/api/{pid}/rename")
def rename(pid: str, body: Name):
    with db() as c:
        p = get(c, pid, True)
        p["name"] = body.name.strip()
        save(c, p)


@app.get("/api/{pid}/movie/{version}")
def movie(pid: str, version: str, download: bool = False):
    with db() as c:
        p = get(c, pid)
    path = root / (p["id"] + ".mp4")
    if version != p.get("render") or not path.is_file():
        raise HTTPException(404, "Relancer le rendu")
    return FileResponse(
        path, media_type="video/mp4", filename="cadova.mp4" if download else None
    )


def process(p, m, action, model=None, threshold=-35, minimum=0.4):
    def report(status):
        p["status"] = status
        with db() as c:
            save(c, p)

    try:
        path = root / m["file"]
        if action == "render":
            engine.render(p, root, report)
            p["render"] = uuid4().hex
            status = "MP4 prêt"
        elif action == "detect":
            m["sounds"] = engine.sounds(path, m["duration"], threshold, minimum)
            status = "Détection terminée"
        elif action == "scenes":
            m["scenes"] = engine.scenes(path, m["duration"])
            status = f"{len(m['scenes'])} changements de scène"
        else:
            m["words"], device = engine.transcribe(path, report, model)
            status = f"{len(m['words'])} mots · {device.upper()}"
    except Exception as e:
        status = "Erreur · " + str(e)[:500]
    p["busy"] = False
    report(status)


@app.post("/api/{pid}/{mid}/{action}")
def edit(
    pid: str,
    mid: str,
    action: str,
    ranges: list[tuple[int, int]] | None = None,
    model: str | None = None,
    threshold: float = -35,
    minimum: float = 0.4,
):
    if model is not None and model not in (
        "tiny",
        "base",
        "small",
        "medium",
        "large-v3",
        "turbo",
    ):
        raise HTTPException(422, "Modèle invalide")
    if not -80 <= threshold <= -10 or not 0.1 <= minimum <= 5:
        raise HTTPException(422, "Paramètres de silence invalides")
    with db() as c:
        p = get(c, pid, True)
        m = media(p, mid)
        items = p["media"]
        index = items.index(m)
        if action in ("cut", "left", "right"):
            history = p.setdefault("history", [])
            history.append(
                [
                    {"file": x["file"], "ranges": [list(r) for r in x["ranges"]]}
                    for x in items
                ]
            )
            del history[:-50]
        if action in ("cut", "undo", "left", "right"):
            p.pop("render", None)
        if action == "render":
            if not any(x["ranges"] for x in items):
                raise HTTPException(422, "Montage vide")
            p.update(busy=True, status="Rendu en attente")
        elif action in ("detect", "speech", "scenes"):
            if action == "scenes" and not m["video"]:
                raise HTTPException(422, "Aucune piste vidéo")
            if action != "scenes" and not m["audio"]:
                raise HTTPException(422, "Aucune piste sonore")
            p.update(
                busy=True,
                status="Analyse des silences"
                if action == "detect"
                else "Analyse des scènes"
                if action == "scenes"
                else "Chargement du modèle local",
            )
        elif action == "cut":
            last = 0
            if ranges is None:
                raise HTTPException(422, "Plages manquantes")
            for a, b in ranges:
                if not last <= a < b <= m["duration"]:
                    raise HTTPException(422, "Points de coupe invalides")
                last = b
            m["ranges"] = ranges
        elif action == "undo":
            history = p.get("history", [])
            if not history:
                raise HTTPException(409, "Aucune modification à annuler")
            snapshot = history.pop()
            by_file = {x["file"]: x for x in items}
            restored = []
            for entry in snapshot:
                item = by_file.pop(entry["file"], None)
                if item is not None:
                    item["ranges"] = entry["ranges"]
                    restored.append(item)
            p["media"] = restored + list(by_file.values())
        elif action in ("left", "right"):
            items.insert(
                max(0, index + (-1 if action == "left" else 1)), items.pop(index)
            )
        else:
            raise HTTPException(404)
        if not p["busy"]:
            p["status"] = "Montage enregistré"
        save(c, p)
    if p["busy"]:
        app.state.pool.submit(process, p, m, action, model, threshold, minimum)


@app.get("/api/{pid}/export/{fmt}")
def download(pid: str, fmt: str):
    with db() as c:
        p = get(c, pid, True)
    try:
        timeline, srt = engine.export(p, root)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if fmt not in ("otio", "srt"):
        raise HTTPException(404)
    return Response(
        timeline if fmt == "otio" else srt,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="cadova.{fmt}"'},
    )


if Path("dist").exists():
    app.mount("/", StaticFiles(directory="dist", html=True))
