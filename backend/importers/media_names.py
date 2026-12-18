"""Turn the messy media file names from the zips into (unit, track code) or (unit, kind, title)."""
import re
from pathlib import PurePosixPath

# Track code at the end of an audio name: "..._1.13.mp3", "..._1_13_mp3.mp3", "...Track1.13.mp3", "..._2.2..mp3"
TRACK_PATTERN = re.compile(r"(\d+)[._](\d+)$")
UNIT_PATTERN = re.compile(r"(?:unit[_ ]*|_U)(\d+)", re.IGNORECASE)
# Words in video names that are production notes, not part of the title.
TITLE_NOISE = re.compile(r"\b(mixed|fine cut|final|\d+p)\b", re.IGNORECASE)


def is_junk(name: str) -> bool:
    """True for folders and macOS metadata files inside the zips."""
    return name.endswith("/") or "__MACOSX" in name or PurePosixPath(name).name.startswith("._")


def parse_track(name: str) -> tuple[int, int] | None:
    """Return (unit, track) from an audio file name, or None if no code is found."""
    stem = PurePosixPath(name).name
    stem = re.sub(r"(?:[._]mp3)?\.+mp3$", "", stem, flags=re.IGNORECASE)
    match = TRACK_PATTERN.search(stem)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def parse_video(name: str) -> tuple[int, str, str] | None:
    """Return (unit, kind, title) from a video file name; kind is 'opener' or 'main'."""
    stem = PurePosixPath(name).stem
    match = UNIT_PATTERN.search(stem)
    if not match:
        return None
    unit = int(match.group(1))
    lower = stem.lower()
    # "Unit_3_FINAL.mp4" (Upper-Intermediate) files are the openers of units 1-5.
    if "opener" in lower or re.fullmatch(r"unit_\d+_final", lower):
        return unit, "opener", f"Unit {unit} opener"
    title = stem[match.end():].replace("_", " ").replace(" - ", " ")
    title = TITLE_NOISE.sub("", title)
    title = re.sub(r"\s+", " ", title).strip(" -")
    return unit, "main", title or f"Unit {unit} video"
