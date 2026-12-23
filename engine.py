import json
import os
import re
import subprocess

import opentimelineio as otio


def run(*args):
    p = subprocess.run(
        args, capture_output=True, encoding="utf8", errors="replace", timeout=3600
    )
    if p.returncode:
        raise ValueError(p.stderr[-500:])
    return p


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
    log = run("ffmpeg", "-nostdin", "-hide_banner", "-protocol_whitelist",
              "file", "-i", path, "-map", "0:v:0", "-an",
              "-vf", f"select=gt(scene\\,{sensitivity}),showinfo",
              "-f", "null", "-").stderr
    return sorted({round(float(t) * 1000) for t in
                   re.findall(r"pts_time:([-+\\d.eE]+)", log)
                   if 0 < float(t) * 1000 < duration})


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
    if model_name is not None and model_name not in ("tiny", "base", "small", "medium", "large-v3", "turbo"):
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
            segments, _ = model.transcribe(
                str(path), vad_filter=True, word_timestamps=True
            )
            return [
                [round(w.start * 1000), round(w.end * 1000), w.word]
                for s in segments
                for w in s.words or []
            ], device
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
