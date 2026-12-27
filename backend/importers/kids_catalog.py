"""What the Kids importers know about the Oxford "Family and Friends" 2nd edition (British):
the books, their PDF files, and the units with their first printed pages."""

# (level id, name in titles, Class Book PDF, Workbook PDF), in book order.
KIDS_LEVELS = [
    ("kids-starter", "Starter", "Family_and_Friends_Starter_2nd_CB.pdf", "Workbook 0.pdf"),
    ("kids-1", "1", "ClassBook-1.pdf", "Work book-1.pdf"),
    ("kids-2", "2", "Family_and_Friends_2_2nd_CB.pdf", "Family_and_Friends_2_2nd_WB.pdf"),
    ("kids-3", "3", "Family_and_Friends_3_2nd_CB.pdf", "Family_and_Friends_3_2nd_WB.pdf"),
    ("kids-4", "4", "Family_and_Friends_4_2nd_CB.pdf", "Family_and_Friends_4_2nd_WB.pdf"),
    ("kids-5", "5", "Family_and_Friends_5_2nd_CB.pdf", "Family_and_Friends_5_2nd_WB.pdf"),
    ("kids-6", "6", "Class book 6.pdf", "Work book 6.pdf"),
]

# (book id, level, part, title); part: cb = Class Book, wb = Workbook.
KIDS_BOOKS = [
    (f"{level}-{part}", level, part, f"Family and Friends {name} {part_title}")
    for level, name, _, _ in KIDS_LEVELS
    for part, part_title in (("cb", "Class Book"), ("wb", "Workbook"))
]

# book id -> PDF file name
KIDS_PDFS = {}
for _level, _name, _class_book, _workbook in KIDS_LEVELS:
    KIDS_PDFS[f"{_level}-cb"] = _class_book
    KIDS_PDFS[f"{_level}-wb"] = _workbook

# level id -> number of class audio tracks (tracks 1, 2, 3 ... go on through the whole book)
KIDS_TRACK_COUNTS = {"kids-starter": 125, "kids-1": 164, "kids-2": 168, "kids-3": 152,
                     "kids-4": 133, "kids-5": 117, "kids-6": 118}

# level id -> first track of each unit from unit 0 (the last one is "Culture"), read from the
# track labels on the page images and checked with the Teacher's Books
KIDS_FIRST_TRACKS = {
    "kids-starter": [1, 14, 25, 36, 52, 63, 74, 89, 99, 109, 123],
    "kids-1": [1, 10, 20, 30, 42, 52, 62, 74, 82, 91, 102, 111, 120, 131, 141, 150, 162],
    "kids-2": [1, 6, 16, 26, 38, 48, 58, 70, 80, 90, 102, 112, 122, 134, 144, 154, 166],
    "kids-3": [1, 6, 15, 24, 36, 44, 52, 64, 72, 80, 92, 100, 108, 120, 128, 136, 150],
    "kids-4": [1, 4, 11, 18, 29, 36, 43, 54, 61, 69, 80, 87, 94, 105, 112, 119, 131],
    "kids-5": [1, 4, 11, 19, 31, 39, 47, 59, 67, 75, 87, 95, 103, 115],
    "kids-6": [1, 4, 12, 20, 32, 40, 48, 60, 68, 76, 88, 96, 104, 116],
}
