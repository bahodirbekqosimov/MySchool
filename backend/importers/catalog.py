"""The list of books and where their media zips are found in the source folder."""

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

# Kids class audio numbered through the whole book ("Track001.mp3"); the Kids books have no
# units, so all tracks go into one unit 1 with this title. book id -> (pattern, unit title).
# Kids 4 comes from CDs copied in two ways: "03 Track 3.mp3" (1-50) and "Family 4 - 117.mp3" (51-136).
KIDS_AUDIO = {
    "kids-2-cb": (r"^Track (\d{2})(?: \((\d)\))?\.mp3$", "Class audio"),
    "kids-4-cb": (r"^(?:\d{2} Track|Family 4 -) (\d{1,3})\.mp3$", "Class audio"),
    "kids-5-cb": (r"^Track(\d{3})\.mp3$", "Class audio"),
}

# Kids 2 came as three CDs, each numbered from 1 again: "Track 01.mp3" (CD 1), "Track 01 (1).mp3"
# (CD 2), "Track 01 (2).mp3" (CD 3). The book numbers them 1-168, so this many tracks come before
# each CD. book id -> {mark in brackets: tracks before this CD}
KIDS_CD_START = {
    "kids-2-cb": {None: 0, "1": 69, "2": 133},
}


# MySchool's own reading books (made in Canva): page images only, no units, audio or video.
# (book id, level, title); their PDFs are in PAGE_PDFS.
READING_BOOKS = [
    ("beginner-rb", "beginner", "My Reading Book Beginner"),
    ("beginner-plus-rb", "beginner-plus", "My Reading Book Beginner+"),
    ("elementary-rb", "elementary", "My Reading Book Elementary"),
    ("pre-intermediate-rb", "pre-intermediate", "My Reading Book Pre-Intermediate"),
]


# Kids: Oxford "Family and Friends" 2nd edition (levels 1-5). Page images only, no units.
# (book id, level, part, title); part: cb = Class Book, wb = Workbook, tb = Teacher's Book.
KIDS_BOOKS = [
    ("kids-1-cb", "kids-1", "cb", "Family and Friends 1 Class Book"),
    ("kids-1-wb", "kids-1", "wb", "Family and Friends 1 Workbook"),
    ("kids-2-cb", "kids-2", "cb", "Family and Friends 2 Class Book"),
    ("kids-2-wb", "kids-2", "wb", "Family and Friends 2 Workbook"),
    ("kids-3-cb", "kids-3", "cb", "Family and Friends 3 Class Book"),
    ("kids-3-wb", "kids-3", "wb", "Family and Friends 3 Workbook"),
    ("kids-3-tb", "kids-3", "tb", "Family and Friends 3 Teacher's Book"),
    ("kids-4-cb", "kids-4", "cb", "Family and Friends 4 Class Book"),
    ("kids-4-wb", "kids-4", "wb", "Family and Friends 4 Workbook"),
    ("kids-4-tb", "kids-4", "tb", "Family and Friends 4 Teacher's Book"),
    ("kids-5-cb", "kids-5", "cb", "Family and Friends 5 Class Book"),
    ("kids-5-wb", "kids-5", "wb", "Family and Friends 5 Workbook"),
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
    # Kids books are in the Telegram downloads folder (run importers.pages with that folder).
    "kids-1-cb": "ClassBook-1.pdf",
    "kids-1-wb": "Work book-1.pdf",
    "kids-2-cb": "Family And Friends Class Book 2*.pdf",
    "kids-2-wb": "Family+and+Friends+2+WB.pdf",
    "kids-3-cb": "Family-and-Friends-3-Class-Book.pdf",
    "kids-3-wb": "Family.and_.Friends_Level.3_WB*.pdf",
    "kids-3-tb": "Family and Friends 3 TB.pdf",
    "kids-4-cb": "Family and Friends 4 SB.pdf",
    "kids-4-wb": "Family and Friends 4 WB.pdf",
    "kids-4-tb": "Family and Friends 4 TB.pdf",
    "kids-5-cb": "Family_and_Friends_5_2nd_CB.pdf",
    "kids-5-wb": "Family_and_Friends_5_2nd_WB.pdf",
}
