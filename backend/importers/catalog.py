"""The list of books and where their media zips are found in the source folder."""
from importers.kids_catalog import KIDS_BOOKS, KIDS_PDFS

LEVELS = ["beginner", "elementary", "pre-intermediate", "intermediate", "upper-intermediate", "advanced"]

LEVEL_TITLES = {
    "beginner": "Beginner", "elementary": "Elementary", "pre-intermediate": "Pre-Intermediate",
    "intermediate": "Intermediate", "upper-intermediate": "Upper-Intermediate", "advanced": "Advanced",
}

UNITS_PER_LEVEL = {"beginner": 14}  # every other level has 12 units
DEFAULT_UNITS = 12

# Glob patterns of the media zips for each book (matched inside the source folder).
MEDIA_ZIPS = {
    "beginner-sb": {"audio": "Headway_Beginner_Student*Audio*.zip", "video": "Headway_Beginner_Student*Video*.zip"},
    "elementary-sb": {"audio": "Headway_Elementary_Student*Audio*.zip", "video": "Headway_Elementary_Student*Video*.zip"},
    "pre-intermediate-sb": {"audio": "Headway_Pre_Intermediate_Student*Audio*.zip",
                            "video": "Headway_Pre_Intermediate_Student*Video*.zip"},
    "intermediate-sb": {"audio": "Headway_Intermediate_Student*Audio*.zip",
                        "video": "Headway_Intermediate_Student*Video*.zip"},
    "upper-intermediate-sb": {"audio": "Headway_Upper_Intermediate_Student*Audio*.zip",
                              "video": "Headway_Upper_Intermediate_Student*Video*.zip"},
    "advanced-sb": {"audio": "Headway_Advanced_Student*Audio*.zip", "video": "Headway_Advanced_Student*Video*.zip"},
    "elementary-wb": {"audio": "Headway_Elementary_Workbook*Audio*.zip"},
    "upper-intermediate-wb": {"audio": "Headway. Upper-Intermediate. Workbook*Audio*.zip"},
    "advanced-wb": {"audio": "Headway. Advanced. Workbook*Audio*.zip"},
}

# Workbook audio that came as single mp3 files ("Beginner_WB_7.1.mp3"), not as a zip:
# book id -> file name pattern with the unit and track numbers (importers/loose_audio.py).
LOOSE_AUDIO = {
    "beginner-wb": r"^Beginner_WB_(\d{1,2})\.(\d{1,2})\.mp3$",
    "pre-intermediate-wb": r"^PreInter_WB_(\d{1,2})\.(\d{1,2})\.mp3$",
    "intermediate-wb": r"^Intermediate WB_(\d{1,2})\.(\d{1,2})\.mp3$",
}

# MySchool's own reading books (made in Canva): page images and story audio
# (importers/reading_audio.py), no units or videos.
# (book id, level, title); their PDFs are in PAGE_PDFS.
READING_BOOKS = [
    ("beginner-rb", "beginner", "My Reading Book Beginner"),
    ("beginner-plus-rb", "beginner-plus", "My Reading Book Beginner+"),
    ("elementary-rb", "elementary", "My Reading Book Elementary"),
    ("pre-intermediate-rb", "pre-intermediate", "My Reading Book Pre-Intermediate"),
]


def all_books() -> list[dict]:
    """Return every book (SB and WB for each level, then the reading books) with id, level,
    part (sb, wb or rb), title, edition, units and position."""
    books = []
    for index, level in enumerate(LEVELS):
        for part_index, (part, part_title) in enumerate((("sb", "Student's Book"), ("wb", "Workbook"))):
            books.append({
                "id": f"{level}-{part}",
                "level": level,
                "part": part,
                "title": f"Headway {LEVEL_TITLES[level]} {part_title}",
                "edition": 5,
                "units": UNITS_PER_LEVEL.get(level, DEFAULT_UNITS),
                "position": index * 2 + part_index,
            })
    for index, (book_id, level, title) in enumerate(READING_BOOKS):
        books.append({"id": book_id, "level": level, "part": "rb", "title": title, "edition": 1,
                      "units": 0, "position": len(LEVELS) * 2 + index})
    for index, (book_id, level, part, title) in enumerate(KIDS_BOOKS):
        books.append({"id": book_id, "level": level, "part": part, "title": title, "edition": 2,
                      "units": 0, "position": len(LEVELS) * 2 + len(READING_BOOKS) + index})
    return books

# Beginner Student's Book audio files are numbered by CD ("2.04" = CD 2, track 4), not by
# unit. The files are in book order, so we map them to book codes using the number of
# tracks in each unit (taken from the Beginner Teacher's Book; the total is 192 = file count).
CD_NUMBERED_TRACKS = {
    "beginner-sb": [12, 15, 12, 20, 17, 16, 11, 13, 20, 11, 11, 10, 12, 12],
}


def book_track_codes(tracks_per_unit: list[int]) -> list[tuple[int, int]]:
    """Return every (unit, track) in book order, e.g. [(1, 1), ..., (1, 12), (2, 1), ...]."""
    return [(unit, track) for unit, count in enumerate(tracks_per_unit, start=1)
            for track in range(1, count + 1)]

# PDF file name pattern of each book whose pages are shown as images (importers/pages.py).
PAGE_PDFS = {
    "beginner-sb": "*Headway_Beginner_Student*.pdf",
    "elementary-sb": "*Headway_Elementary_Student*.pdf",
    "pre-intermediate-sb": "Headway Pre-Intermediate Student's Book*.pdf",
    "intermediate-sb": "*Headway_Intermediate_Student*.pdf",
    "upper-intermediate-sb": "*Headway_Upper_Intermediate_Student*.pdf",
    "advanced-sb": "*Headway_Advanced_Student*.pdf",
    "beginner-wb": "Headway Beginner Workbook*.pdf",
    "elementary-wb": "Headway Elementary Workbook*.pdf",
    "pre-intermediate-wb": "Headway Pre-Intermediate WorkBook*.pdf",
    "intermediate-wb": "Headway Intermediate. Workbook*.pdf",
    "upper-intermediate-wb": "Headway. Upper-Intermediate. Workbook*.pdf",
    "advanced-wb": "Headway. Advanced. Workbook*.pdf",
    "beginner-rb": "BEGINNER READING.pdf",
    "beginner-plus-rb": "BEGINNER + READING*.pdf",
    "elementary-rb": "ELEMENTARY READING.pdf",
    "pre-intermediate-rb": "PRE-INTERMEDIATE (*.pdf",
    # The Kids PDFs are in another folder (Kids/files): give that folder to importers.pages.
    **KIDS_PDFS,
}
