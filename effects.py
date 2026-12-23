"""One cut-aware event list for Remotion preview and FFmpeg/libass export."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import BaseModel, Field


class Style(BaseModel):
    title: str = Field(default="", max_length=60)
    captions: bool = True
    transitions: bool = True


def events(p):
    t = 0
    cuts = []
    words = []
    for m in p["media"]:
        index = 0
        for a, b in m["ranges"]:
            while index < len(m["words"]):
                x, y, text = m["words"][index]
                middle = (x + y) / 2
                if middle >= b:
                    break
                if middle >= a and y > x:
                    words.append([t + max(x, a) - a, t + min(b, y) - a, text.strip()])
                index += 1
            if t:
                cuts.append(t)
            t += b - a
    return dict(words=words, cuts=cuts, duration=t)


def ts(ms):
    return f"{ms // 3600000}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000 // 10:02}"


def script(p):
    data = events(p)
    style = Style(**p["style"])
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1280",
        "PlayResY: 720",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Base,Arial,62,&H00FFFFFF,&H00FFFFFF,&H00100B0B,&H60000000,-1,0,0,0,100,100,0,0,1,3,1,2,60,60,72,1",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    def add(layer, a, b, tags, text):
        lines.append(f"Dialogue: {layer},{ts(a)},{ts(b)},Base,,0,0,0,,{{{tags}}}{text}")

    def clean(text):
        return " ".join(
            text.translate(str.maketrans({"\\": "／", "{": "(", "}": ")"})).split()
        )

    if style.title:
        add(
            1,
            0,
            min(3000, data["duration"]),
            r"\an5\move(640,390,640,340,0,400)\fad(250,300)\fs76",
            clean(style.title),
        )
    if style.captions:
        for a, b, w in data["words"]:
            add(2, a, b, r"\fad(40,40)\c&HFFD3C0&", clean(w))
    if style.transitions:
        for t in data["cuts"]:
            add(
                0,
                max(0, t - 120),
                t + 120,
                r"\an7\pos(0,0)\bord0\shad0\c&H000000&\fad(120,120)\p1",
                "m 0 0 l 1280 0 1280 720 0 720",
            )
    return "\n".join(lines) + "\n"


def animate(p, root, check):
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        (folder / "overlay.ass").write_text(script(p), encoding="utf-8-sig")
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-i",
            root / (p["id"] + ".mp4"),
            "-vf",
            "ass=overlay.ass",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            "styled.mp4",
        ]
        with subprocess.Popen(args, cwd=folder, stderr=subprocess.DEVNULL) as proc:
            try:
                while proc.poll() is None:
                    check()
                    try:
                        proc.wait(timeout=0.3)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if proc.poll() is None:
                    proc.kill()
            if proc.returncode:
                raise ValueError("Échec du rendu animé. Vérifier FFmpeg avec libass.")
        check()
        (folder / "styled.mp4").replace(root / (p["id"] + "-styled.mp4"))
