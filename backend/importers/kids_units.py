"""The units of the Kids books: title and first printed page, checked by eye on the page
images. Unit 0 is the "Starter" unit."""

_PAGES_1_2 = [4, 8, 14, 20, 30, 36, 42, 52, 58, 64, 74, 80, 86, 96, 102, 108]
_PAGES_3_4 = [4, 8, 14, 20, 32, 38, 44, 56, 62, 68, 80, 86, 92, 104, 110, 116]
_PAGES_5_6 = [4, 8, 16, 24, 38, 46, 54, 68, 76, 84, 98, 106, 114]
_PAGES_STARTER = [4, 10, 16, 22, 32, 38, 44, 54, 60, 66]
_WORKBOOK_5_6 = [2, 6, 14, 22, 32, 40, 48, 58, 66, 74, 84, 92, 100]

# level id -> first Class Book page of each unit, then [first, last] page of "Culture": the extra
# reading pages at the back, which are the last unit of the Class Book. The Workbooks have none.
CLASS_BOOK_PAGES = {
    "kids-starter": (_PAGES_STARTER, [76, 77]),
    "kids-1": (_PAGES_1_2, [118, 123]),
    "kids-2": (_PAGES_1_2, [118, 123]),
    "kids-3": (_PAGES_3_4, [130, 135]),
    "kids-4": (_PAGES_3_4, [130, 135]),
    "kids-5": (_PAGES_5_6, [128, 133]),
    "kids-6": (_PAGES_5_6, [128, 133]),
}
# level id -> first Workbook page of each unit, then the last page of the last unit
WORKBOOK_PAGES = {
    "kids-starter": (_PAGES_STARTER, 75),
    "kids-1": (_PAGES_1_2, 119),
    "kids-2": (_PAGES_1_2, 119),
    "kids-3": (_PAGES_1_2, 117),
    "kids-4": (_PAGES_1_2, 117),
    "kids-5": (_WORKBOOK_5_6, 111),
    "kids-6": (_WORKBOOK_5_6, 111),
}

# level id -> unit titles from unit 0 (the Class Book and the Workbook use the same ones)
UNIT_TITLES = {
    "kids-starter": ["Hello!", "What colour is it?", "What's this?", "Is it a plane?", "This is my mum!",
                     "He's happy!", "They're bears!", "Are they teachers?", "I've got a shirt!", "I like plums!"],
    "kids-1": ["Hello!", "What's this?", "Playtime!", "This is my nose!", "He's a hero!", "Where's the ball?",
               "Billy's teddy!", "Are these his trousers?", "Where's Grandma?", "Lunchtime!", "A new friend!",
               "I like monkeys!", "Dinnertime!", "Tidy up!", "Action Boy can run!", "Let's play ball!"],
    "kids-2": ["Welcome back!", "Our new things", "They're happy now!", "I can ride a bike!",
               "Have you got a milkshake?", "We've got English!", "Let's play after school!",
               "Let's buy presents!", "What's the time?", "Where does she work?", "It's hot today!",
               "What are you wearing?", "You're sleeping!", "Look at all the animals!", "Look at the photos!",
               "Well done!"],
    "kids-3": ["My family", "They're from Australia!", "My weekend", "My things", "We're having fun at the beach!",
               "A naughty monkey!", "Jim's day", "Places to go!", "I'd like a melon!",
               "The fastest animal in the world", "In the park!", "In the museum", "A clever baby!",
               "The Ancient Egyptians", "Did you have a good day?", "Our holiday!"],
    "kids-4": ["Back together!", "The food here is great!", "We had a concert", "The dinosaur museum",
               "Whose jacket is this?", "Go back to the roundabout", "The best bed!", "Will it really happen?",
               "How much time have we got?", "Something new to watch!", "I've printed my homework",
               "Have you ever been ...?", "What's the matter?", "Can you help me?", "We were fishing",
               "Good news, bad news"],
    "kids-5": ["Do something different!", "You can build it!", "It's show time!", "The best party ever!",
               "Our planet", "Reuse and recycle", "Crazy about wildlife!", "Call an ambulance!",
               "Let's eat healthily", "The big match", "Ancient buildings", "A message for the future",
               "Be a part of history!"],
    "kids-6": ["Welcome back!", "Art project!", "Sports adventures!", "It's festival time!",
               "Transport of the future!", "The greatest inventions!", "You've won a computer!",
               "Explorers for a day!", "It's a mystery!", "Survival!", "Around the world!", "Space travel!",
               "Holiday time!"],
}


def kids_units(book_id: str) -> list[tuple[int, str, int, int]]:
    """Return every unit of a Kids book as (number, title, first page, last page)."""
    level, part = book_id.rsplit("-", 1)
    titles = UNIT_TITLES[level]
    if part == "cb":
        starts, culture = CLASS_BOOK_PAGES[level]
        titles, starts, last_page = [*titles, "Culture"], [*starts, culture[0]], culture[1]
    else:
        starts, last_page = WORKBOOK_PAGES[level]
    # A unit runs until the page before the next one, so the Fluency Time! and Review pages
    # belong to the unit before them.
    ends = [start - 1 for start in starts[1:]] + [last_page]
    return [(number, title, first, last)
            for number, (title, first, last) in enumerate(zip(titles, starts, ends, strict=True))]
