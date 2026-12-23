"""Whisper in a disposable process so native library errors cannot take down SQLite or the API."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import engine


def transcribe(path, report, model, check):
    with tempfile.TemporaryDirectory() as temp:
        result = Path(temp) / "words.json"
        status = Path(temp) / "progress.txt"
        for device in engine.devices():
            report(f"Chargement · {device.upper()}")
            env = {
                **os.environ,
                "CADOVA_DEVICE": device,
                "HF_HUB_OFFLINE": "1",
                "PYTHONUTF8": "1",
            }
            status.unlink(missing_ok=True)
            result.unlink(missing_ok=True)
            with subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "speech",
                    str(path),
                    model or "",
                    str(result),
                    str(status),
                ],
                env=env,
                stderr=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
            ) as child:
                last = ""
                try:
                    while child.poll() is None:
                        check()
                        if status.exists():
                            message = status.read_text(
                                encoding="utf-8", errors="replace"
                            )
                            if message and message != last:
                                report(message)
                                last = message
                        try:
                            child.wait(timeout=0.3)
                        except subprocess.TimeoutExpired:
                            pass
                finally:
                    if child.poll() is None:
                        child.kill()
                check()
                if child.returncode == 0:
                    return json.loads(result.read_text(encoding="utf8")), device
                if device == "cuda" and os.getenv("CADOVA_DEVICE", "auto") == "auto":
                    report("CUDA indisponible · reprise sur CPU")
                    continue
                message = status.read_text(encoding="utf8") if status.exists() else ""
                raise RuntimeError(
                    f"Whisper {device} · vérifier modèle et bibliothèques. {message[:240]}"
                )


if __name__ == "__main__":
    _, source, choice, out, progress = sys.argv

    def update(text):
        Path(progress).write_text(text, encoding="utf8")

    try:
        words, _device = engine.transcribe(source, update, choice or None)
        Path(out).write_text(json.dumps(words), encoding="utf8")
    except Exception as exc:
        update(str(exc))
        sys.exit(1)
