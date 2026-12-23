"""Whitelist and offline inspection of Whisper models. Download only on explicit request."""

import os
import subprocess
import sys
from pathlib import Path

NAMES = ("tiny", "base", "small", "medium", "large-v3", "turbo")


def catalog():
    from faster_whisper.utils import download_model

    def installed(name):
        try:
            path = (
                Path(name)
                if Path(name).is_absolute()
                else Path(download_model(name, local_files_only=True))
            )
            return all(
                (path / f).is_file()
                for f in ("config.json", "model.bin", "tokenizer.json")
            )
        except (ValueError, OSError, RuntimeError):
            return False

    default = os.getenv("CADOVA_MODEL", "tiny")
    return {
        "device": os.getenv("CADOVA_DEVICE", "auto"),
        "default": Path(default).name,
        "ready": installed(default),
        "models": {name: installed(name) for name in NAMES},
    }


def fetch(name, check):
    if name not in NAMES:
        raise ValueError("Modèle inconnu")
    env = {**os.environ, "HF_HUB_OFFLINE": "0"}
    with subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import sys;from faster_whisper.utils import download_model;download_model(sys.argv[1])",
            name,
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) as proc:
        try:
            while proc.poll() is None:
                check()
                try:
                    proc.wait(timeout=0.4)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            if proc.poll() is None:
                proc.kill()
        if proc.returncode or not catalog()["models"][name]:
            raise ValueError(
                "Échec du téléchargement. Vérifier Hugging Face, le réseau et l’espace disque."
            )
