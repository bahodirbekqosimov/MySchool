"""OCR the Audioscript pages of the Upper-Intermediate and Advanced Student's Books and save
the text as track transcripts (these levels have no Teacher's Book).

Usage: python -m importers.ocr_transcripts <source folder with the PDFs>
Safe to run again: transcripts of the OCR'd tracks are overwritten.
"""
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sqlalchemy import select

from app.db import SessionLocal
from app.models.content import Book, Track
from importers.common import clear_content_cache, ensure_books
from importers.ocr_pages import Label, Line, ocr_page

# Book id -> (PDF file name pattern, first and last Audioscript page, labels have titles).
# In Upper-Intermediate the text beside a label is a title ("3.10 Interview with Kate
# Adie"); in Advanced it is already the first line of the script.
AUDIOSCRIPT_PAGES = {
    "upper-intermediate-sb": ("*Headway_Upper_Intermediate_Student*.pdf", 145, 151, True),
    "advanced-sb": ("*Headway_Advanced_Student*.pdf", 125, 148, False),
}
NOISE_LINE = re.compile(r"headwayonline|^(U?nit \d+|Audioscripts?|\d{1,3}|Audioscripts? \d{1,3}|\d{1,3} Audioscripts?)$",
                        re.IGNORECASE)
SPEAKER_UNDERSCORE = re.compile(r"\b([A-Z]{1,2})_(?=\s)")  # OCR reads a bold "B" as "B_"
PARALLEL_PAGES = 6
# Real speech is about 2 words per second. A "script" with far fewer words than the audio
# is long is not a script: it is a page reference ("p107": the text is printed in the unit).
MIN_WORDS_PER_SECOND = 0.3


def clean_line(text: str) -> str:
    """Fix common OCR mistakes in one line of transcript text."""
    text = text.replace("|", "I")  # a capital I is often read as a pipe
    text = SPEAKER_UNDERSCORE.sub(r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def is_noise(text: str) -> bool:
    """True for headings, footers, page numbers and lines without any letters."""
    return bool(NOISE_LINE.search(text)) or not re.search(r"[A-Za-z]", text)


def assemble_transcripts(pages: list[tuple[int, list[list[Label]], list[list[Line]]]],
                         labels_have_titles: bool = True) -> dict[str, tuple[str, str]]:
    """Join OCR'd pages into {track code: (title, text)}.

    Reading order is page -> column -> top to bottom. A label starts a new transcript;
    everything after it (also on the next columns and pages) belongs to it until the
    next label. If labels_have_titles, text on the label's own line is the title. A
    one-line script that sits beside its label is kept as the text, too.
    """
    transcripts: dict[str, tuple[str, list[str]]] = {}
    current: str | None = None
    for _, labels_by_column, lines_by_column in sorted(pages, key=lambda page: page[0]):
        for labels, lines in zip(labels_by_column, lines_by_column):
            # Labels sort just before the text line that sits next to them.
            events = [(label.y0 - 1, "label", label) for label in labels]
            events += [(line.y0, "line", line) for line in lines]
            open_label: Label | None = None
            for _, kind, item in sorted(events, key=lambda event: event[0]):
                if kind == "label":
                    current, open_label = item.code, item
                    if current not in transcripts:
                        transcripts[current] = ("", [])
                    continue
                text = clean_line(item.text)
                if current is None or is_noise(text):
                    continue
                title, body = transcripts[current]
                center = (item.y0 + item.y1) / 2
                if labels_have_titles and open_label and open_label.y0 - 5 <= center <= open_label.y1 + 5:
                    transcripts[current] = ((f"{title} {text}").strip(), body)  # text beside the label
                else:
                    open_label = None
                    body.append(text)
    return {code: (title, "\n".join(body) or title) for code, (title, body) in transcripts.items()}


def looks_like_script(text: str, duration_sec: int | None) -> bool:
    """False when the text is far too short for the audio (e.g. only "p107")."""
    words = len(re.findall(r"[A-Za-z]{2,}", text))
    if duration_sec:
        return words / duration_sec >= MIN_WORDS_PER_SECOND
    return words >= 4


def ocr_book(pdf_path: Path, first_page: int, last_page: int, labels_have_titles: bool
             ) -> dict[str, tuple[str, str]]:
    """OCR all Audioscript pages of one book in parallel and return its transcripts."""
    page_numbers = list(range(first_page, last_page + 1))
    with ProcessPoolExecutor(max_workers=PARALLEL_PAGES) as pool:
        pages = list(pool.map(ocr_page, [pdf_path] * len(page_numbers), page_numbers))
    return assemble_transcripts(pages, labels_have_titles)


def save_transcripts(book_id: str, transcripts: dict[str, tuple[str, str]]) -> None:
    """Store the transcripts on the book's tracks and report what is missing."""
    with SessionLocal() as db:
        ensure_books(db)
        tracks = {track.code: track for track in db.scalars(select(Track).where(Track.book_id == book_id))}
        unknown = [code for code in transcripts if code not in tracks]
        # These books get transcripts only from OCR, so clear old results first;
        # otherwise a wrong match from an earlier run would stay.
        for track in tracks.values():
            track.transcript, track.title = None, ""
        saved = elsewhere = 0
        for code, (title, text) in transcripts.items():
            track = tracks.get(code)
            if track is None or not text:
                continue
            if title:
                track.title = title[:200]
            if not looks_like_script(text, track.duration_sec):
                elsewhere += 1
                continue
            track.transcript = text
            saved += 1
        db.get(Book, book_id).transcripts_available = saved > 0
        db.commit()
    print(f"{book_id}: {saved} of {len(tracks)} tracks got a transcript; "
          f"{elsewhere} labels only point to a unit page")
    if unknown:
        print(f"  labels without an audio file (check OCR): {', '.join(sorted(unknown))}")


def main(source: Path) -> None:
    for book_id, (pattern, first_page, last_page, labels_have_titles) in AUDIOSCRIPT_PAGES.items():
        matches = sorted(source.glob(pattern))
        if not matches:
            print(f"{book_id}: PDF not found ({pattern})")
            continue
        save_transcripts(book_id, ocr_book(matches[0], first_page, last_page, labels_have_titles))
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())
