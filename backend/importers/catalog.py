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


def all_books() -> list[dict]:
    """Return every book (SB and WB for each level) with id, level, part, title, units and position."""
    books = []
    for index, level in enumerate(LEVELS):
        for part_index, (part, part_title) in enumerate((("sb", "Student's Book"), ("wb", "Workbook"))):
            books.append({
                "id": f"{level}-{part}",
                "level": level,
                "part": part,
                "title": f"Headway {LEVEL_TITLES[level]} {part_title}",
                "units": UNITS_PER_LEVEL.get(level, DEFAULT_UNITS),
                "position": index * 2 + part_index,
            })
    return books
