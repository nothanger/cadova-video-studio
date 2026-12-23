import time

import opentimelineio as otio
import pytest
from fastapi.testclient import TestClient

import app
import engine


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "root", tmp_path)
    with TestClient(
        app.app, base_url="http://localhost", headers={"x-cadova": "1"}
    ) as c:
        yield c


def wait(c):
    for _ in range(200):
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
        engine,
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
