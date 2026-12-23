import time

import opentimelineio as otio
import pytest
from fastapi.testclient import TestClient

import app
import engine
import speech


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "root", tmp_path)
    with TestClient(
        app.app, base_url="http://localhost", headers={"x-cadova": "1"}
    ) as c:
        yield c


def wait(c):
    for _ in range(800):
        p = c.get("/api").json()[0]
        if not p["busy"]:
            return p
        time.sleep(0.025)
    pytest.fail("timeout")


def test_edit(client, tmp_path, monkeypatch):
    c = client
    src = tmp_path / "test.mp4"
    engine.run(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=size=128x72:d=3",
        "-f",
        "lavfi",
        "-i",
        "sine=duration=3",
        "-af",
        "volume=0:enable='between(t,1,2)'",
        "-c:v",
        "mpeg4",
        src,
    )
    raw = src.read_bytes()
    url = "/api/" + c.post("/api", json={"name": "Test"}).json()["id"]
    assert (
        c.post(url + "/import", files={"file": ("bad.wav", b"bad")}).status_code == 422
    )
    assert c.post(url + "/import", files={"file": ("test.mp4", raw)}).is_success
    mid = wait(c)["media"][0]["file"]
    base = url + "/" + mid + "/"
    assert c.post(base + "detect").is_success
    m = wait(c)["media"][0]
    a, b = m["sounds"]
    assert abs(a[1] - 1000) < 50 and abs(b[0] - 2000) < 50
    assert m["ranges"] == [[0, 3000]]
    assert c.post(base + "cut", json=[[1, 5], [2, 10]]).status_code == 422
    assert c.post(base + "cut", json=[[0, 1000], [2000, 3000]]).is_success
    monkeypatch.setattr(
        speech,
        "transcribe",
        lambda *_: (
            [[200, 600, " Salut"], [1100, 1500, " non"], [2200, 2700, " oui"]],
            "cpu",
        ),
    )
    c.post(base + "speech")
    assert "CPU" in wait(c)["status"]
    s = c.get(url + "/export/srt").text
    assert "non" not in s and "00:00:01,200 --> 00:00:01,700" in s
    wav = tmp_path / "test.wav"
    engine.run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=d=1", wav)
    c.post(url + "/import", files={"file": ("a.wav", wav.read_bytes())})
    audio = wait(c)["media"][1]["file"]
    assert c.post(url + "/" + audio + "/left").is_success
    t = otio.adapters.read_from_string(
        c.get(url + "/export/otio").text, adapter_name="otio_json"
    )
    assert len(t.tracks) == 2
    assert isinstance(t.tracks[0][0], otio.schema.Gap)
    for track in t.tracks:
        assert track.duration().to_seconds() == 3
        assert track[2].source_range.start_time.to_seconds() == 2
    assert src.read_bytes() == raw == c.get(url + "/source/" + mid).content


def test_silero():
    import numpy as np
    from faster_whisper.vad import get_speech_timestamps

    assert get_speech_timestamps(np.zeros(32000, dtype=np.float32)) == []


def test_cpu(monkeypatch):
    import ctranslate2

    monkeypatch.setenv("CADOVA_DEVICE", "auto")
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 0)
    assert list(engine.devices()) == ["cpu"]


def test_failure(client, tmp_path, monkeypatch):
    c = client
    url = "/api/" + c.post("/api", json={"name": "Erreur"}).json()["id"]
    wav = tmp_path / "s.wav"
    engine.run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=d=1", wav)
    c.post(url + "/import", files={"file": ("s.wav", wav.read_bytes())})
    m = wait(c)["media"][0]
    monkeypatch.setenv("CADOVA_MODEL", str(tmp_path))
    c.post(url + "/" + m["file"] + "/speech")
    assert "Erreur" in wait(c)["status"]
    assert c.post(url + "/" + m["file"] + "/cut", json=[]).is_success
    assert c.get(url + "/export/otio").status_code == 422


def test_gpu_fallback(monkeypatch):
    import ctranslate2
    import faster_whisper

    monkeypatch.setenv("CADOVA_DEVICE", "auto")
    monkeypatch.setattr(ctranslate2, "get_cuda_device_count", lambda: 1)
    attempts = []

    class Model:
        def __init__(self, name, device, compute_type, local_files_only):
            attempts.append((device, compute_type))
            assert local_files_only
            if device == "cuda":
                raise RuntimeError("CUDA unavailable")

        def transcribe(self, path, **options):
            assert options["vad_filter"]
            return [], None

    monkeypatch.setattr(faster_whisper, "WhisperModel", Model)
    assert engine.transcribe("test", lambda _: None) == ([], "cpu")
    assert attempts == [("cuda", "float16"), ("cpu", "int8")]


def test_movie(client, tmp_path):
    c = client
    url = "/api/" + c.post("/api", json={"name": "Film"}).json()["id"]
    assert c.post(url + "/rename", json={"name": "Version 2"}).is_success
    assert wait(c)["name"] == "Version 2"
    video = tmp_path / "test.mkv"
    engine.run(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=red:s=160x90:d=1[r];color=blue:s=160x90:d=1[b];[r][b]concat=n=2:v=1:a=0",
        "-c:v",
        "ffv1",
        video,
    )
    audio = tmp_path / "audio.wav"
    engine.run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", audio)
    for path in (video, audio):
        assert c.post(
            url + "/import", files={"file": (path.name, path.read_bytes())}
        ).is_success
    base = url + "/" + wait(c)["media"][0]["file"] + "/"
    c.post(base + "scenes")
    assert wait(c)["media"][0]["scenes"] == [1000]
    assert c.post(base + "cut", json=[[0, 480], [1520, 2000]]).is_success
    assert c.post(base + "render").is_success
    p = wait(c)
    assert p["status"] == "MP4 prêt", p["status"]
    link = url + "/movie/" + p["render"]
    file = tmp_path / "export.mp4"
    file.write_bytes(c.get(link).content)
    info = engine.probe(file)
    assert info["audio"] and info["video"] and abs(info["duration"] - 1960) < 50
    assert c.get(link, headers={"Range": "bytes=0-9"}).status_code == 206
    assert c.post(base + "undo").is_success
    assert wait(c)["media"][0]["ranges"] == [[0, 2000]]
    assert c.get(link).status_code == 404


def test_av_cuts(tmp_path):
    source = tmp_path / "avec son.mp4"
    engine.run(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=red:s=160x90:d=1[r];color=blue:s=160x90:d=1[b];[r][b]concat=n=2:v=1:a=0",
        "-f",
        "lavfi",
        "-i",
        "sine=duration=2",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        source,
    )
    item = dict(engine.probe(source), file=source.name)
    item["ranges"] = [[200, 600], [1200, 1600]]
    project = {"id": "output", "media": [item]}
    engine.render(project, tmp_path, lambda _: None)
    output = tmp_path / "output.mp4"
    assert abs(engine.probe(output)["duration"] - 800) < 45
    import subprocess

    for pos, channel in [("0.2", 0), ("0.6", 2)]:
        pixel = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                pos,
                "-i",
                output,
                "-frames:v",
                "1",
                "-vf",
                "scale=1:1",
                "-pix_fmt",
                "rgb24",
                "-f",
                "rawvideo",
                "-",
            ]
        )
        assert pixel[channel] > 200
    item["ranges"] = [[0, 1]]
    with pytest.raises(ValueError, match="trop court"):
        engine.render(project, tmp_path, lambda _: None)
    assert output.exists()


def sample(c, tmp_path):
    url = "/api/" + c.post("/api", json={"name": "Test"}).json()["id"]
    path = tmp_path / "tone.wav"
    engine.run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=2", path)
    assert c.post(
        url + "/import", files={"file": (path.name, path.read_bytes())}
    ).is_success
    return url, url + "/" + wait(c)["media"][0]["file"] + "/"


def test_recovery(client, tmp_path):
    c = client
    assert c.get("/api", headers={"Origin": "https://example.com"}).status_code == 403
    assert c.get("/api", headers={"Host": "example.com"}).status_code == 400
    url, base = sample(c, tmp_path)
    assert c.post(base + "cut", json=[[100, 800]]).is_success
    assert c.post(base + "undo").is_success
    assert c.post(base + "redo").is_success
    data = c.get(url + "/backup").content
    assert not list(tmp_path.glob("*.zip"))
    restored = c.post("/api/restore", files={"file": ("copy.zip", data)}).json()
    assert restored["media"][0]["ranges"] == [[100, 800]]
    assert restored["media"][0]["file"] != wait(c)["media"][0]["file"]
    assert (
        c.post("/api/restore", files={"file": ("copy.zip", b"bad")}).status_code == 422
    )
    assert c.post(base + "undo").is_success
    assert c.post(base + "cut", json=[]).is_success
    assert c.post(base + "redo").status_code == 409
    with app.db() as conn:
        proj = app.get(conn, restored["id"])
        proj["busy"] = True
        app.save(conn, proj)
    with TestClient(app.app, base_url="http://localhost") as restarted:
        assert any(
            p["status"].startswith("Interrompu") and not p["busy"]
            for p in restarted.get("/api").json()
        )


def test_audio(client, tmp_path):
    c = client
    url, base = sample(c, tmp_path)
    assert c.post(base + "detect?adaptive=true&margin=160").is_success
    m = wait(c)["media"][0]
    assert -55 <= m["threshold"] <= -30
    assert engine.preserve_pauses([[100, 300], [400, 600]], 700, 100) == [[0, 700]]
    path = url + "/listen/" + m["file"]
    raw = c.get(path).content
    enhanced = c.get(path + "?enhanced=true").content
    assert raw[:4] == enhanced[:4] == b"RIFF" and raw != enhanced
    assert c.post(base + "enhance").is_success
    assert wait(c)["media"][0]["enhanced"]
    assert c.post(base + "render").is_success
    assert wait(c)["status"] == "MP4 prêt"
    assert c.post(base + "original").is_success
    assert "render" not in wait(c)
    assert c.get(path).content == raw


def test_speech_controls(client, tmp_path, monkeypatch):
    from threading import Event

    import models

    c = client
    url, base = sample(c, tmp_path)
    assert c.post(url + "/install?model=oops").status_code == 422
    assert set(c.get("/api/models").json()["models"]) == set(models.NAMES)
    start = Event()
    resume = Event()

    def fake_download(name, check):
        start.set()
        resume.wait(3)
        check()

    monkeypatch.setattr(models, "fetch", fake_download)
    c.post(url + "/install?model=tiny")
    assert start.wait(2)
    assert c.post(base + "cut", json=[]).status_code == 409
    assert c.post(url + "/cancel").is_success
    resume.set()
    assert wait(c)["status"] == "Traitement annulé"
    monkeypatch.setattr(speech, "transcribe", lambda *_: ([[200, 600, " Mot"]], "cpu"))
    c.post(base + "speech")
    mid = wait(c)["media"][0]["file"]
    assert c.post(
        url + "/words/" + mid, json={"index": 0, "text": "Bonjour"}
    ).is_success
    assert "00:00:00,200 --> 00:00:00,600\nBonjour" in c.get(url + "/export/srt").text
    from faster_whisper.audio import decode_audio

    assert len(decode_audio(str(tmp_path / mid))) == 32000


def test_agent(client, tmp_path, monkeypatch):
    import assistant_api as assistant

    c = client
    url, base = sample(c, tmp_path)
    assert c.get("/agent/projects").status_code == 403
    monkeypatch.setenv("CADOVA_AGENT_TOKEN", "t" * 36)
    c.headers["Authorization"] = "Bearer " + "t" * 36
    data = c.get("/agent/projects").json()[0]
    endpoint = base.replace("/api/", "/agent/") + "propose"
    proposal = {
        "summary": "Coupe",
        "keep": [{"start": 0, "end": 2400, "reason": "Intro"}],
    }
    assert c.post(endpoint, json=proposal).status_code == 422
    proposal["keep"][0]["end"] = 800
    assert c.post(endpoint, json=proposal).is_success
    assert wait(c)["media"][0]["ranges"] == data["media"][0]["ranges"]
    assert c.post(base + "dismiss").is_success
    assert "review" not in wait(c)["media"][0]
    assert c.post(base + "analyze").status_code == 422
    import json

    import httpx

    real = httpx.Client

    def reply(request):
        assert request.url.host == "127.0.0.1"
        if request.method == "GET":
            return httpx.Response(200, json={"data": [{"id": "test"}]})
        return httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(proposal)}}]}
        )

    monkeypatch.setattr(
        assistant.httpx,
        "Client",
        lambda **kw: real(transport=httpx.MockTransport(reply), **kw),
    )
    assert (
        assistant.analyze({"duration": 900, "words": [[0, 800, "Intro"]]}) == proposal
    )


def test_effects(client, tmp_path):
    import effects

    c = client
    url, base = sample(c, tmp_path)
    assert c.post(url + "/animate", json={}).status_code == 409
    c.post(base + "cut", json=[[0, 480], [1000, 1520]])
    assert c.get(url + "/events").json()["cuts"] == [480]
    c.post(base + "render")
    p = wait(c)
    assert c.post(url + "/animate", json={"title": "Cadova"}).is_success
    result = wait(c)
    assert result["render"] == p["render"]
    assert c.get(url + "/movie/" + result["styled"]).content[4:8] == b"ftyp"
    result["media"][0]["words"] = [[1100, 1300, " Bienvenue"]]
    assert effects.events(result)["words"] == [[580, 780, "Bienvenue"]]
    assert "Bienvenue" in effects.script(result)


def test_cancel_native_work(tmp_path):
    import sys

    def abort():
        raise app.Cancelled()

    with pytest.raises(app.Cancelled):
        speech.transcribe(tmp_path / "unused.wav", lambda msg: None, "tiny", abort)
    calls = []

    def after_start():
        if calls:
            abort()
        calls.append(True)

    token = engine.cancellation.set(after_start)
    try:
        with pytest.raises(app.Cancelled):
            engine.run(sys.executable, "-c", "import time;time.sleep(10)")
    finally:
        engine.cancellation.reset(token)


def test_cut_boundaries(client, tmp_path):
    import timeline

    p = {
        "media": [
            {
                "words": [[90, 110, " A"], [180, 220, " <B>"], [290, 340, " C"]],
                "ranges": [[0, 100], [100, 200], [300, 320]],
            }
        ]
    }
    assert timeline.events(p)["words"] == [[100, 110, "A"], [200, 220, "C"]]
    p["media"][0]["ranges"] = [[150, 250]]
    assert "&lt;B&gt;" in timeline.subtitles(p, True)
    url, base = sample(client, tmp_path)
    client.post(base + "cut", json=[[100, 800]])
    doc = client.get("/api?compact=true").json()[0]
    assert doc["canUndo"] == 1 and "history" not in doc
    assert client.get(url + "/captions.vtt").text.startswith("WEBVTT")
