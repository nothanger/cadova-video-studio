import json
import os
import re
import subprocess
import time
from contextvars import ContextVar

import opentimelineio as otio

from models import NAMES

cancellation = ContextVar("cancel", default=None)


def run(*args):
    check = cancellation.get()
    if check:
        check()
    deadline = time.monotonic() + 3600
    with subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf8",
        errors="replace",
    ) as proc:
        try:
            while True:
                try:
                    out, err = proc.communicate(timeout=0.4 if check else 3600)
                    break
                except subprocess.TimeoutExpired:
                    if check:
                        check()
                    if time.monotonic() >= deadline:
                        raise
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        if proc.returncode:
            raise ValueError(err[-500:])
        return subprocess.CompletedProcess(args, proc.returncode, out, err)


def probe(path):
    data = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            path,
        ).stdout
    )
    streams = data["streams"]
    v = next(
        (
            s
            for s in streams
            if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]
        ),
        None,
    )
    a = any(s["codec_type"] == "audio" for s in streams)
    duration = round(float(data["format"].get("duration", 0)) * 1000)
    if duration < 1 or not (v or a):
        raise ValueError("Média sans durée exploitable")
    return dict(
        duration=duration,
        video=f"{v['width']} × {v['height']}" if v else "",
        audio=a,
        ranges=[[0, duration]],
        words=[],
    )


def sounds(path, duration, threshold=-35, minimum=0.4):
    if not -80 <= threshold <= -10 or not 0.1 <= minimum <= 5:
        raise ValueError("Paramètres de silence invalides")
    log = run(
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-protocol_whitelist",
        "file",
        "-i",
        path,
        "-map",
        "0:a:0",
        "-af",
        f"silencedetect=n={threshold}dB:d={minimum}",
        "-f",
        "null",
        "-",
    ).stderr
    result = []
    start = 0
    for kind, val in re.findall(r"silence_(start|end): ([-+\d.eE]+)", log):
        t = min(duration, max(0, round(float(val) * 1000)))
        if kind == "start":
            if t > start:
                result.append([start, t])
            start = duration
        else:
            start = t
    if start < duration:
        result.append([start, duration])
    return result


def scenes(path, duration, sensitivity=0.35):
    if not 0.05 <= sensitivity <= 0.95:
        raise ValueError("Sensibilité invalide")
    log = run(
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-protocol_whitelist",
        "file",
        "-i",
        path,
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        f"select=gt(scene\\,{sensitivity}),showinfo",
        "-f",
        "null",
        "-",
    ).stderr
    return sorted(
        {
            round(float(t) * 1000)
            for t in re.findall(r"pts_time:([-+\d.eE]+)", log)
            if 0 < float(t) * 1000 < duration
        }
    )


def devices():
    mode = os.getenv("CADOVA_DEVICE", "auto")
    if mode == "auto":
        try:
            import ctranslate2

            if ctranslate2.get_cuda_device_count():
                yield "cuda"
        except (ImportError, RuntimeError, OSError):
            pass
        yield "cpu"
    elif mode in ("cuda", "cpu"):
        yield mode
    else:
        raise ValueError("CADOVA_DEVICE invalide")


def transcribe(path, report, model_name=None):
    if model_name is not None and model_name not in NAMES:
        raise ValueError("Modèle Whisper invalide")
    from faster_whisper import WhisperModel

    for device in devices():
        report("Transcription · " + device.upper())
        try:
            model = WhisperModel(
                model_name or os.getenv("CADOVA_MODEL", "tiny"),
                device=device,
                compute_type="float16" if device == "cuda" else "int8",
                local_files_only=True,
            )
            segments, info = model.transcribe(
                str(path), vad_filter=True, word_timestamps=True
            )
            words = []
            percent = -1
            for segment in segments:
                words.extend(
                    [round(w.start * 1000), round(w.end * 1000), w.word]
                    for w in segment.words or []
                )
                progress = min(99, int(100 * segment.end / max(0.01, info.duration)))
                if progress != percent:
                    percent = progress
                    report(
                        f"Transcription · {device.upper()} · {percent} % · {len(words)} mots"
                    )
            return words, device
        except (RuntimeError, OSError) as exc:
            if device == "cpu" or os.getenv("CADOVA_DEVICE", "auto") != "auto":
                raise RuntimeError(
                    "Vérifiez le modèle local et le moteur. " + str(exc)
                ) from exc


def stamp(t):
    return f"{t // 3600000:02}:{t // 60000 % 60:02}:{t // 1000 % 60:02},{t % 1000:03}"


def export(project, root):
    S = otio.schema
    R = otio.opentime.RationalTime

    def span(start, end):
        return otio.opentime.TimeRange(R(start, 1000), R(end - start, 1000))

    timeline = S.Timeline(name=project["name"])
    cues = []
    offset = 0
    for kind in ("Video", "Audio"):
        track = S.Track(name=kind, kind=kind)
        timeline.tracks.append(track)
        for m in project["media"]:
            path = root / m["file"]
            for a, b in m["ranges"]:
                if m[kind.lower()]:
                    ref = S.ExternalReference(
                        target_url=path.as_uri(), available_range=span(0, m["duration"])
                    )
                    track.append(
                        S.Clip(
                            name=m["name"], media_reference=ref, source_range=span(a, b)
                        )
                    )
                else:
                    track.append(S.Gap(duration=R(b - a, 1000)))
                if kind == "Audio":
                    line = ""
                    start = end = a
                    for x, y, w in m["words"]:
                        if a <= (x + y) / 2 < b and y > x:
                            if line and (
                                len(line + w) > 52 or x - end > 650 or y - start > 4500
                            ):
                                cues.append(
                                    (offset + start - a, offset + end - a, line)
                                )
                                line = ""
                            if not line:
                                start = max(x, a)
                            end = min(y, b)
                            line += w
                    if line:
                        cues.append((offset + start - a, offset + end - a, line))
                    offset += b - a
    if not offset:
        raise ValueError("Montage vide")
    return otio.adapters.write_to_string(timeline, adapter_name="otio_json"), "".join(
        f"{i}\n{stamp(x)} --> {stamp(y)}\n{s.strip()}\n\n"
        for i, (x, y, s) in enumerate(cues, 1)
    )


def render(project, root, report):
    """Bound memory by normalizing one clip at a time. Encode AAC only once."""
    from pathlib import Path
    from tempfile import TemporaryDirectory

    clips = [(m, a, b) for m in project["media"] for a, b in m["ranges"]]
    if not clips:
        raise ValueError("Montage vide")
    base = ["ffmpeg", "-nostdin", "-v", "error"]
    with TemporaryDirectory(dir=root) as folder:
        work = Path(folder)
        elapsed = 0
        lines = []
        for i, (m, a, b) in enumerate(clips):
            report(f"Rendu MP4 · extrait {i + 1}/{len(clips)}")
            # Quantize cumulative boundaries to avoid drift across successive edits.
            frames = round((elapsed + b - a) / 40) - round(elapsed / 40)
            elapsed += b - a
            if frames < 1:
                raise ValueError(
                    "Extrait trop court pour 25 i/s. Conserver au moins 40 ms."
                )
            duration = f"{frames / 25:.3f}"
            args = [
                *base,
                "-protocol_whitelist",
                "file",
                "-ss",
                str(a / 1000),
                "-t",
                str((b - a) / 1000),
                "-i",
                root / m["file"],
            ]
            if not m["video"]:
                args.extend(["-f", "lavfi", "-i", "color=black:s=1280x720:r=25"])
            if not m["audio"]:
                args.extend(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"])
            name = f"clip{i}.mkv"
            run(
                *args,
                "-map",
                "0:V:0" if m["video"] else "1:v",
                "-map",
                "0:a:0" if m["audio"] else "1:a",
                "-vf",
                "fps=25,scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop_mode=clone:stop_duration=1",
                "-af",
                (VOICE_FILTER + "," if m.get("enhanced") else "")
                + "aresample=48000:async=1:first_pts=0,apad",
                "-ac",
                "2",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "pcm_s16le",
                "-t",
                duration,
                work / name,
            )
            lines.extend([f"file {name}", f"duration {duration}"])
        report("Assemblage du MP4")
        manifest = work / "clips.txt"
        manifest.write_text("\n".join(lines) + "\n", encoding="ascii")
        output = work / "final.mp4"
        run(
            *base,
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            manifest,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            output,
        )
        if cancellation.get():
            cancellation.get()()
        output.replace(root / (project["id"] + ".mp4"))


VOICE_FILTER = "highpass=f=70,afftdn=nr=10:nf=-40,acompressor=threshold=0.1:ratio=3:attack=15:release=200,loudnorm=I=-16:LRA=9:TP=-1.5"


def audio_preview(path, start, enhanced):
    opts = ["-af", VOICE_FILTER] if enhanced else []
    return subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-protocol_whitelist",
            "file",
            "-ss",
            str(start / 1000),
            "-t",
            "12",
            "-i",
            path,
            "-map",
            "0:a:0",
            *opts,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-f",
            "wav",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout


def room_threshold(path):
    """Estimate the quietest fifth of 100 ms peak levels over up to one minute."""
    import numpy as np

    raw = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-protocol_whitelist",
            "file",
            "-t",
            "60",
            "-i",
            path,
            "-map",
            "0:a:0",
            "-ar",
            "8000",
            "-ac",
            "1",
            "-f",
            "f32le",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
        timeout=90,
    ).stdout
    data = np.frombuffer(raw, dtype="<f4")
    if len(data) < 800:
        return -35
    peaks = np.abs(data[: len(data) // 800 * 800].reshape(-1, 800)).max(axis=1)
    floor = 20 * np.log10(max(1e-6, float(np.percentile(peaks, 20))))
    return round(max(-55, min(-30, floor + 7)))


def preserve_pauses(ranges, duration, margin):
    kept = []
    for a, b in ranges:
        start = max(0, a - margin)
        end = min(duration, b + margin)
        if kept and start <= kept[-1][1]:
            kept[-1][1] = end
        else:
            kept.append([start, end])
    return kept
