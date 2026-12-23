"""Optional local check with cached Tiny and FFmpeg built with flite. No download."""

import os
import subprocess
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient

import app

os.environ["CADOVA_DEVICE"] = "cpu"
with tempfile.TemporaryDirectory() as tmp:
    app.root = Path(tmp)
    with TestClient(
        app.app, base_url="http://localhost", headers={"X-Cadova": "1"}
    ) as c:
        url = "/api/" + c.post("/api", json={"name": "Tiny test"}).json()["id"]
        assert c.get("/api/models").json()["models"]["tiny"]
        fixture = app.root / "demo.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "flite=text='Hello and welcome to the video studio. Today we are testing a new project.':voice=slt",
                fixture,
            ],
            check=True,
        )
        audio = fixture.read_bytes()
        assert c.post(url + "/import", files={"file": ("demo.wav", audio)}).is_success

        def wait():
            for _ in range(600):
                p = c.get("/api").json()[0]
                if not p["busy"]:
                    print(p["status"])
                    return p
                time.sleep(0.15)
            raise TimeoutError()

        mid = wait()["media"][0]["file"]
        base = url + "/" + mid + "/"
        assert c.post(base + "speech?model=tiny").is_success
        p = wait()
        assert len(p["media"][0]["words"]) >= 10
        assert c.post(
            url + "/words/" + mid, json={"index": 0, "text": "Bonjour"}
        ).is_success
        assert c.post(base + "cut", json=[[0, 2200], [2600, 4360]]).is_success
        assert "Bonjour" in c.get(url + "/captions.vtt").text
        assert "Bonjour" in c.get(url + "/export/srt").text
        assert c.post(base + "render").is_success
        p = wait()
        assert "render" in p
        assert c.post(url + "/animate", json={"title": "Démonstration"}).is_success
        p = wait()
        assert "styled" in p
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                next(app.root.glob("*-styled.mp4")),
                "-f",
                "null",
                "-",
            ],
            check=True,
        )
