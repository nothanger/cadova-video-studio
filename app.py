import json
import os
import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from threading import Event
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.middleware.trustedhost import TrustedHostMiddleware

import assistant_api as assistant
import effects
import engine
import models
import projects as documents
import speech
import timeline as timing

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
        app.state.jobs = {}
        try:
            yield
        finally:
            for flag in list(app.state.jobs.values()):
                flag.set()


app = FastAPI(lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def local(request, next_call):
    origin = request.headers.get("origin")
    if origin and origin != "http://" + request.headers.get("host", ""):
        return Response(status_code=403)
    if request.headers.get("sec-fetch-site") == "cross-site":
        return Response(status_code=403)
    if request.method != "GET" and request.headers.get("x-cadova") != "1":
        return Response(status_code=403)
    response = await next_call(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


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
def projects(compact: bool = False):
    with db() as c:
        sql = "select data from projects"
        if compact:
            sql = """select json_set(json_remove(data,'$.history','$.redo'),
              '$.canUndo',coalesce(json_array_length(data,'$.history'),0),
              '$.canRedo',coalesce(json_array_length(data,'$.redo'),0)) from projects"""
        return [json.loads(r[0]) for r in c.execute(sql)]


@app.post("/api")
def create(body: Name):
    p = dict(
        id=uuid4().hex, name=body.name.strip(), media=[], busy=False, status="Prêt"
    )
    with db() as c:
        save(c, p)
    return p


@app.get("/api/{pid}/backup")
def backup(pid: str):
    with db() as c:
        p = get(c, pid, True)
    path = root / (uuid4().hex + ".zip")
    try:
        documents.archive(p, root, path)
        return FileResponse(
            path,
            filename="cadova.zip",
            background=BackgroundTask(path.unlink, missing_ok=True),
        )
    except Exception:
        path.unlink(missing_ok=True)
        raise


@app.post("/api/restore")
def restore(file: UploadFile):
    created = []
    try:
        p = documents.recover(file.file, root, created)
        with db() as c:
            save(c, p)
        return p
    except Exception as exc:
        for path in created:
            path.unlink(missing_ok=True)
        raise HTTPException(422, "Sauvegarde illisible : " + str(exc)[:180])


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
            p.pop("redo", None)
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


@app.get("/api/{pid}/events")
def events(pid: str):
    with db() as c:
        return effects.events(get(c, pid))


@app.post("/api/{pid}/animate")
def animate(pid: str, body: effects.Style):
    with db() as c:
        p = get(c, pid, True)
        if not p.get("render"):
            raise HTTPException(409, "Générer le montage avant l’habillage")
        p.update(style=body.model_dump(), busy=True, status="Rendu des effets")
        p.pop("styled", None)
        save(c, p)
    app.state.jobs[pid] = Event()
    app.state.pool.submit(process, p, p["media"][0], "animate")


@app.get("/api/{pid}/movie/{version}")
def movie(pid: str, version: str, download: bool = False):
    with db() as c:
        p = get(c, pid)
    if p.get("render") and version == p.get("styled"):
        return FileResponse(
            root / (p["id"] + "-styled.mp4"), filename="cadova-effets.mp4"
        )
    path = root / (p["id"] + ".mp4")
    if version != p.get("render") or not path.is_file():
        raise HTTPException(404, "Relancer le rendu")
    return FileResponse(
        path, media_type="video/mp4", filename="cadova.mp4" if download else None
    )


@app.get("/api/{pid}/listen/{mid}")
def listen(pid: str, mid: str, start: int = 0, enhanced: bool = False):
    with db() as c:
        m = media(get(c, pid), mid)
    if not m["audio"] or not 0 <= start < m["duration"]:
        raise HTTPException(422, "Extrait indisponible")
    try:
        return Response(
            engine.audio_preview(root / m["file"], start, enhanced),
            media_type="audio/wav",
        )
    except Exception:
        raise HTTPException(422, "Impossible de décoder cet extrait")


@app.get("/agent/projects", dependencies=[Depends(assistant.authorize)])
def agent_projects():
    return [
        dict(
            id=p["id"],
            name=p["name"],
            media=[
                {key: m[key] for key in ("file", "duration", "name", "words", "ranges")}
                for m in p["media"]
            ],
        )
        for p in projects()
    ]


@app.post("/agent/{pid}/{mid}/propose", dependencies=[Depends(assistant.authorize)])
def propose(pid: str, mid: str, body: assistant.Review):
    with db() as c:
        p = get(c, pid, True)
        m = media(p, mid)
        try:
            m["review"] = assistant.validate(body, m)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        p["status"] = "Proposition à vérifier"
        save(c, p)


class Cancelled(Exception):
    pass


@app.get("/api/models")
def available_models():
    return models.catalog()


@app.post("/api/{pid}/cancel")
def cancel(pid: str):
    flag = app.state.jobs.get(pid)
    if flag is None:
        raise HTTPException(409, "Aucune tâche active")
    flag.set()


@app.get("/api/status")
def statuses():
    with db() as c:
        return {
            key: dict(busy=bool(busy), status=status)
            for key, busy, status in c.execute(
                "select id,json_extract(data,'$.busy'),json_extract(data,'$.status') from projects"
            )
        }


class Correction(BaseModel):
    index: int = Field(ge=0)
    text: str = Field(max_length=100, pattern=r"\S")


@app.post("/api/{pid}/words/{mid}")
def correct(pid: str, mid: str, body: Correction):
    with db() as c:
        p = get(c, pid, True)
        media(p, mid).pop("review", None)
        words = media(p, mid)["words"]
        if body.index >= len(words):
            raise HTTPException(422, "Mot absent")
        old = words[body.index][2]
        words[body.index][2] = (" " if old.startswith(" ") else "") + " ".join(
            body.text.split()
        )
        p.pop("styled", None)
        p["status"] = "Sous-titres enregistrés"
        save(c, p)


def process(
    p, m, action, model=None, threshold=-35, minimum=0.4, adaptive=False, margin=0
):
    flag = app.state.jobs[p["id"]]

    def check():
        if flag.is_set():
            raise Cancelled()

    def report(status):
        check()
        with db() as c:
            c.execute(
                "update projects set data=json_set(data,'$.status',?) where id=?",
                (status, p["id"]),
            )

    token = engine.cancellation.set(check)
    try:
        check()
        path = root / m["file"] if m else None
        if action == "animate":
            effects.animate(p, root, check)
            p["styled"] = uuid4().hex
            status = "MP4 animé prêt"
        elif action == "analyze":
            report("Analyse locale · LM Studio")
            try:
                m["review"] = assistant.analyze(m)
            except Exception as exc:
                raise ValueError(
                    "LM Studio · vérifier le serveur local, le modèle et la réponse JSON. "
                    + str(exc)[:160]
                ) from exc
            status = "Proposition à vérifier"
        elif action == "install":
            report("Téléchargement de " + model + " · Hugging Face")
            models.fetch(model, check)
            status = "Modèle installé · " + model
        elif action == "render":
            engine.render(p, root, report)
            p.pop("styled", None)
            p["render"] = uuid4().hex
            status = "MP4 prêt"
        elif action == "detect":
            if adaptive:
                threshold = engine.room_threshold(path)
            m["sounds"] = engine.preserve_pauses(
                engine.sounds(path, m["duration"], threshold, minimum),
                m["duration"],
                margin,
            )
            m["threshold"] = threshold
            status = "Détection terminée"
        elif action == "scenes":
            m["scenes"] = engine.scenes(path, m["duration"])
            status = f"{len(m['scenes'])} changements de scène"
        else:
            m["words"], device = speech.transcribe(path, report, model, check)
            m.pop("review", None)
            p.pop("styled", None)
            status = f"{len(m['words'])} mots · {device.upper()}"
        if action != "render":
            check()
    except Cancelled:
        with db() as c:
            p = get(c, p["id"])
        status = "Traitement annulé"
    except Exception as e:
        status = "Erreur · " + str(e)[:500]
    finally:
        engine.cancellation.reset(token)
    p.update(busy=False, status=status)
    with db() as c:
        app.state.jobs.pop(p["id"], None)
        save(c, p)


@app.post("/api/{pid}/install")
def install_model(pid: str, model: str):
    if model not in models.NAMES:
        raise HTTPException(422, "Modèle invalide")
    with db() as c:
        p = get(c, pid, True)
        p.update(busy=True, status="Téléchargement en attente")
        save(c, p)
    app.state.jobs[pid] = Event()
    app.state.pool.submit(process, p, None, "install", model)


@app.post("/api/{pid}/{mid}/{action}")
def edit(
    pid: str,
    mid: str,
    action: str,
    ranges: list[tuple[int, int]] | None = None,
    model: str | None = None,
    threshold: float = -35,
    minimum: float = 0.4,
    adaptive: bool = False,
    margin: int = 0,
):
    if model is not None and model not in models.NAMES:
        raise HTTPException(422, "Modèle invalide")
    if not 0 <= margin <= 1000:
        raise HTTPException(422, "Marge invalide")
    if not -80 <= threshold <= -10 or not 0.1 <= minimum <= 5:
        raise HTTPException(422, "Paramètres de silence invalides")
    with db() as c:
        p = get(c, pid, True)
        m = media(p, mid)
        items = p["media"]
        index = items.index(m)
        if action in ("cut", "left", "right"):
            documents.snapshot(p, "history")
            p.pop("redo", None)
        if action in ("cut", "undo", "redo", "left", "right"):
            p.pop("render", None)
        if action == "render":
            if not any(x["ranges"] for x in items):
                raise HTTPException(422, "Montage vide")
            p.update(busy=True, status="Rendu en attente")
        elif action == "analyze":
            if not m["words"]:
                raise HTTPException(422, "Transcription nécessaire")
            p.update(busy=True, status="Analyse en attente")
        elif action == "dismiss":
            m.pop("review", None)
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
        elif action in ("enhance", "original"):
            if not m["audio"]:
                raise HTTPException(422, "Aucun son")
            p.pop("render", None)
            m["enhanced"] = action == "enhance"
        elif action == "cut":
            try:
                documents.validate_ranges(ranges, m["duration"])
            except ValueError as exc:
                raise HTTPException(422, str(exc))
            m["ranges"] = ranges
            m.pop("review", None)
        elif action in ("undo", "redo"):
            try:
                documents.restore_edit(p, "history" if action == "undo" else "redo")
            except ValueError as exc:
                raise HTTPException(409, str(exc))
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
        app.state.jobs[pid] = Event()
        app.state.pool.submit(
            process, p, m, action, model, threshold, minimum, adaptive, margin
        )


@app.get("/api/{pid}/captions.vtt")
def web_captions(pid: str):
    with db() as c:
        p = get(c, pid)
    return Response(
        timing.subtitles(p, True),
        media_type="text/vtt",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/{pid}/export/{fmt}")
def download(pid: str, fmt: str):
    with db() as c:
        p = get(c, pid, True)
    if fmt == "srt" and any(m["ranges"] for m in p["media"]):
        return Response(
            timing.subtitles(p),
            media_type="application/octet-stream",
            headers={"Content-Disposition": 'attachment; filename="cadova.srt"'},
        )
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
