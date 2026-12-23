"""Half-open source ranges and synchronized subtitle events in integer milliseconds."""

import html


def clips(project):
    offset = 0
    for m in project["media"]:
        index = 0
        words = m["words"]
        for a, b in m["ranges"]:
            selected = []
            while index < len(words):
                x, y, text = words[index]
                middle = (x + y) / 2
                if middle >= b:
                    break
                if middle >= a and y > x:
                    selected.append(
                        (offset + max(a, x) - a, offset + min(b, y) - a, text)
                    )
                index += 1
            yield offset, b - a, selected
            offset += b - a


def events(project):
    cuts = []
    words = []
    duration = 0
    for offset, length, selected in clips(project):
        if offset:
            cuts.append(offset)
        words.extend([x, y, w.strip()] for x, y, w in selected)
        duration = offset + length
    return dict(words=words, cuts=cuts, duration=duration)


def cues(project):
    for _, _, words in clips(project):
        line = ""
        start = end = 0
        for x, y, w in words:
            if line and (len(line + w) > 52 or x - end > 650 or y - start > 4500):
                yield start, end, line.strip()
                line = ""
            if not line:
                start = x
            end = y
            line += w
        if line:
            yield start, end, line.strip()


def stamp(t):
    return f"{t // 3600000:02}:{t // 60000 % 60:02}:{t // 1000 % 60:02},{t % 1000:03}"


def subtitles(project, vtt=False):
    output = ["WEBVTT\n\n"] if vtt else []
    for i, (x, y, text) in enumerate(cues(project), 1):
        times = f"{stamp(x)} --> {stamp(y)}"
        if vtt:
            times = times.replace(",", ".")
            text = html.escape(text)
        output.append(f"{i}\n{times}\n{text}\n\n")
    return "".join(output)
