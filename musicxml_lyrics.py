"""Read the original MusicXML lyric markup without flattening elisions."""
from __future__ import annotations

import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

from music21 import pitch as m21pitch

def _xml_bytes(path: Path) -> bytes:
    raw = path.read_bytes()
    if not zipfile.is_zipfile(path):
        return raw
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        container = ET.fromstring(archive.read("META-INF/container.xml"))
        rootfile = next((node.attrib.get("full-path") for node in container.iter()
                         if node.tag.rsplit("}", 1)[-1] == "rootfile"), None)
        if not rootfile or rootfile not in names:
            raise ValueError("MXL container.xml does not identify an existing rootfile.")
        return archive.read(rootfile)

def _tag(node: ET.Element) -> str:
    return node.tag.rsplit("}", 1)[-1]

def _midi(note_node: ET.Element) -> int | None:
    pitch_node = next((n for n in note_node if _tag(n) == "pitch"), None)
    if pitch_node is None:
        return None
    values = {_tag(n): (n.text or "").strip() for n in pitch_node}
    step = values.get("step")
    if step not in ("C", "D", "E", "F", "G", "A", "B"):
        return None
    alter = float(values.get("alter") or 0)
    octave = int(values["octave"])
    return int(m21pitch.Pitch(f"{step}{'+' if alter > 0 else ''}{alter if alter else ''}{octave}").midi)

def _lyric_payload(note_node: ET.Element, lyric_number: int) -> dict[str, Any] | None:
    lyric = next((n for n in note_node if _tag(n) == "lyric"
                  and str(n.attrib.get("number") or n.attrib.get("name") or "1")
                  == str(lyric_number)), None)
    if lyric is None:
        return None
    fragments = []
    pending_elision = False
    for child in lyric:
        name = _tag(child)
        if name == "elision":
            pending_elision = True
        elif name == "text":
            fragments.append({
                "text": child.text or "",
                "syllabic": next(((_n.text or "").strip() for _n in lyric
                                  if _tag(_n) == "syllabic"), None)
                              if not fragments else None,
                "separator_before": "elision" if pending_elision else
                                    ("space" if fragments else None),
            })
            pending_elision = False
        elif name == "syllabic" and fragments:
            # Syllabic applies to the next text fragment in MusicXML.
            continue
    # Re-read in order so every text fragment gets its own preceding syllabic.
    fragments = []
    pending_elision = False
    pending_syllabic = None
    for child in lyric:
        name = _tag(child)
        if name == "syllabic":
            pending_syllabic = (child.text or "").strip() or None
        elif name == "elision":
            pending_elision = True
        elif name == "text":
            fragments.append({"text": child.text or "", "syllabic": pending_syllabic,
                              "separator_before": "elision" if pending_elision else
                                                  ("space" if fragments else None)})
            pending_elision = False
            pending_syllabic = None
    if not fragments:
        return None
    is_elision = any(item["separator_before"] == "elision" for item in fragments)
    text = "".join(("‿" if item["separator_before"] == "elision" else
                    " " if item["separator_before"] == "space" else "") + item["text"]
                   for item in fragments)
    syllabic_values = {item["syllabic"] for item in fragments}
    return {
        "text": text,
        "syllabic": fragments[0]["syllabic"] if len(syllabic_values) == 1
                    else fragments[0]["syllabic"],
        "lyric_fragments": fragments,
        "is_elision": is_elision,
        "has_extend": any(_tag(child) == "extend" for child in lyric),
        "lyric_children": [_tag(child) for child in lyric],
    }

def read_part_lyrics(path: Path, part_index: int, lyric_number: int) -> dict[tuple[int, float, float, int | None], list[dict[str, Any]]]:
    """Map (measure, onset, duration, MIDI) to original lyric payloads.

    MusicXML cursor movement honours backup/forward and chord notes. Ambiguous
    duplicate keys are retained as queues; the extractor consumes them in order.
    """
    root = ET.fromstring(_xml_bytes(path))
    parts = [node for node in root if _tag(node) == "part"]
    if not 1 <= part_index <= len(parts):
        raise ValueError(f"MusicXML part index {part_index} is not present in the source XML.")
    part = parts[part_index - 1]
    result: dict[tuple[int, float, float, int | None], list[dict[str, Any]]] = defaultdict(list)
    divisions = 1.0
    for measure in (node for node in part if _tag(node) == "measure"):
        try:
            measure_no = int(measure.attrib.get("number", ""))
        except ValueError:
            continue
        cursor = 0.0
        for child in measure:
            name = _tag(child)
            if name == "attributes":
                div_node = next((n for n in child if _tag(n) == "divisions"), None)
                if div_node is not None and div_node.text:
                    divisions = float(div_node.text)
            elif name == "backup":
                dur = next((n for n in child if _tag(n) == "duration"), None)
                if dur is not None and dur.text:
                    cursor -= float(dur.text) / divisions
            elif name == "forward":
                dur = next((n for n in child if _tag(n) == "duration"), None)
                if dur is not None and dur.text:
                    cursor += float(dur.text) / divisions
            elif name == "note":
                duration_node = next((n for n in child if _tag(n) == "duration"), None)
                if duration_node is None or not duration_node.text:
                    continue
                duration = float(duration_node.text) / divisions
                is_chord_tone = any(_tag(n) == "chord" for n in child)
                midi = _midi(child)
                if not is_chord_tone:
                    payload = _lyric_payload(child, lyric_number)
                    if payload is not None:
                        result[(measure_no, round(cursor, 6), round(duration, 6), midi)].append(payload)
                    cursor += duration
    return dict(result)
