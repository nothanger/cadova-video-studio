"""Optional end-to-end check using a local Chromium executable."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

from engine import run


def smoke():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        path = Path(temp) / "sample.wav"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=1", path)
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port)],
            env={**os.environ, "CADOVA_HOME": temp},
        )
        try:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page()
            page.set_default_timeout(15000)
            page.on("pageerror", lambda e: print(e))
            page.on("dialog", lambda d: d.accept("Démo"))
            for _ in range(50):
                try:
                    with socket.create_connection(("127.0.0.1", port)):
                        break
                except OSError:
                    time.sleep(0.1)
            page.goto(f"http://127.0.0.1:{port}")
            page.get_by_text("Créer un projet").click()
            page.get_by_text("Paramètres", exact=True).click()
            page.get_by_label("Marge de respiration").fill("180")
            page.locator("dialog[open]").get_by_text("Fermer").click()
            page.locator("input[accept*=audio]").set_input_files(path)
            page.get_by_text("Détecter les silences").click()
            page.get_by_text("Garder 1 extrait").click()
            page.get_by_text("Montage enregistré").wait_for()
            with page.expect_download() as dl:
                page.get_by_text("Exporter OTIO").click()
            assert dl.value.path().stat().st_size > 100
            page.locator("video").first.evaluate("(v) => {v.currentTime = 0.48}")
            page.get_by_text("Couper au curseur").click()
            page.get_by_label("Retirer l’extrait 2").click()
            page.get_by_text("Timeline · 0.48 s").wait_for()
            page.get_by_text("Annuler").click()
            page.get_by_text("Timeline · 1.00 s").wait_for()
            page.get_by_text("Créer le MP4").click()
            page.get_by_text("Voir le montage").click(timeout=30000)
            page.locator("dialog[open]").get_by_text("Fermer").click()
            with page.expect_download() as mp4:
                page.get_by_text("Télécharger MP4").click()
            assert mp4.value.path().read_bytes()[4:8] == b"ftyp"
            page.get_by_text("Habillage", exact=True).click()
            page.get_by_placeholder("Titre animé").fill("Mon film")
            page.get_by_text("Rendre avec effets").click()
            with page.expect_download() as styled:
                page.get_by_text("MP4 animé", exact=True).click(timeout=30000)
            assert styled.value.path().read_bytes()[4:8] == b"ftyp"
            browser.close()
        finally:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    smoke()
