"""The Kids videos: which file belongs to which level and unit, and their titles.
Kinds: "story" (the unit story), "skills" (Skills Time! film), "fluency" (Fluency Time! film,
one after every three units)."""
import re
from pathlib import Path

# (level id, kind, file name pattern whose group 1 is the number, number of videos).
# The files come from a Telegram channel that gives a repeated name a number:
# "Skills1.DVD.mp4" is level 1 and "Skills1 (1).DVD.mp4" is level 2.
# The patterns are case-sensitive on purpose: ".DVD" and ".dvd" files are different levels.
VIDEO_FILES = [
    ("kids-1", "skills", r"Skills(\d+)\.DVD\.mp4", 16),
    ("kids-2", "skills", r"Skills(\d+) \(1\)\.DVD\.mp4", 16),
    ("kids-3", "skills", r"Skills(\d+) \(2\)\.DVD\.mp4", 15),
    ("kids-4", "skills", r"Skills(\d+)\.dvd\.mp4", 15),
    ("kids-1", "fluency", r"Fluency(\d+)\.DVD\.mp4", 5),
    ("kids-2", "fluency", r"Fluency(\d+) \(1\)\.DVD\.mp4", 5),
    ("kids-3", "fluency", r"Fluency(\d+)\.dvd\.mp4", 5),
    ("kids-4", "fluency", r"Fluency(\d+) \(1\)\.dvd\.mp4", 5),
    ("kids-5", "fluency", r"Fluency(\d+) \(2\)\.dvd\.mp4", 4),
    ("kids-6", "fluency", r"Fluency(\d+) \(3\)\.dvd\.mp4", 4),
]

# Story file names without ".mp4", in unit order. All levels use the same "<number> <title>"
# names, so only the title tells the level. Levels 3 and 4 have no story for unit 0.
STORY_FILES = {
    "kids-starter": (0, ["1_I'm Billy!", "2_What colour is it", "3_It's a Train", "4_It is a Robot",
                         "5_My Brother", "6_She's Hungry", "7_They're tigers", "8_Are they pupils",
                         "9_I've got a hat", "10_I Like cakes"]),
    "kids-1": (0, ["1_Hello", "2_What's this", "3_Playtime", "4_This is my nose", "5_He's a hero",
                   "6_Where's the ball", "7_Billy's teddy", "8_Are these his trousers", "9_Where's Grandma",
                   "10_Lunchtime", "11_A new friend", "12_I like monkeys", "13_Dinnertime", "14_Tidy up",
                   "15_Action boy can run", "16_Let's play ball"]),
    "kids-2": (0, ["1_Welcome back", "2_Our new things", "3_They're happy now", "4_I can ride a bike",
                   "5_Have you got a milkshake", "6_We've got English", "7_Let't play after school",
                   "8_Let's buy presents", "9_What's the time", "10_Where does she work", "11_It's hot today",
                   "12_What are you wearing", "13_You're sleeping", "14_Look at all the animals",
                   "15_Look at the photos", "16_Well done"]),
    "kids-3": (1, ["1_They're from Australia!", "2_My weekend", "3_My things", "4 We're having fun at the beach!",
                   "5 A naughty monkey!", "6 Jim's day", "7 Places to go!", "8 I'd like a melon!",
                   "9 What's the fastest animal in the world", "10 In the park!", "11 In the museum",
                   "12 A clever baby!", "13 The Ancient Egyptians", "14 Did you have a good day at school",
                   "15 Our holiday!"]),
    "kids-4": (1, ["1 The food here is great!", "2 We had a concert", "3 The dinosaur museum",
                   "4 Whose jacket is this", "5 Go back to the roundabout", "6 The best bed!",
                   "7 Will it really happen", "8 How much time have we got", "9 Something new to watch!",
                   "10 I've printed my homework", "11 Have you ever been …", "12 What's the matter",
                   "13 Can you help me", "14 We were fishing", "15 Good news, bad news"]),
}
# The Starter stories have their own titles (unit 0 first); in the other levels a story has
# the title of its unit.
STARTER_STORY_TITLES = ["I'm Billy!", "What colour is it?", "It's a train!", "It is a robot!", "My brother",
                        "She's hungry!", "They're tigers!", "Are they pupils?", "I've got a hat!", "I like cakes!"]

# Titles from the channel or the title bar shown in the film; (level, kind) -> titles from the first number on.
FILM_TITLES = {
    ("kids-1", "skills"): (0, [
        "What's your name?", "What's this?", "What's your favourite ...?", "It's brown ...", "Is he a doctor?",
        "Where's the kite?", "Who's this?", "What colour are these trousers?", "Where are the bedrooms?",
        "I've got an answer.", "Who is it?", "It's got 4 legs ...", "What do you like?", "Where are the shoes?",
        "It can run. It's brown ...", "Let's play bat and ball"]),
    ("kids-2", "skills"): (0, [
        "This is my friend", "How many girls are there?", "Is she cold?", "Where's the skateboard?",
        "Have you got apples?", "In the art room", "I read a book. I don't ride a bike.", "What does he like?",
        "He has breakfast", "What are Peter's favourite animals?", "Monday. What's the weather like?",
        "What's she wearing?", "What's he doing? Dancing", "Eat your lunch here.", "They were birds",
        "What's Suzie doing?"]),
    ("kids-3", "skills"): (1, [
        "How old are you?", "I want a penfriend", "John has got a collection",
        "What do you like doing at the beach?", "Is the monkey eating?", "What time do you get up?",
        "Do you like watching films?", "What would you like?", "What is the biggest lake in Spain?",
        "You mustn't eat in the library", "There were sheep ...", "He had blond hair",
        "The boy played basketball", "Did he visit the grandma?", "What are you going to do on Monday?"]),
    ("kids-4", "skills"): (1, [
        "What do you usually eat for breakfast?", "Can you play an instrument?", "Where did Jane go?",
        "What do you like doing?", "Where's your classroom?", "A girl was in the garden.",
        "I think ... I don't think ...", "Did you go on holiday last summer?",
        "Tell me about your favourite programme.", "How often do you do your homework on the computer?",
        "How many months were you on the island?", "What exercise do you do?", "Does he work with a computer?",
        "What is your happiest memory?", "My first wish ..."]),
    ("kids-1", "fluency"): (1, ["Introductions", "Playing outside", "Getting dressed", "At the dinner table",
                                "Finding things"]),
    ("kids-2", "fluency"): (1, ["Classroom language", "Shopping", "Making plans", "At a party", "Playing games"]),
    ("kids-3", "fluency"): (1, ["Things in common", "Abilities", "Giving directions", "Describing people",
                                "Talking about holidays"]),
    ("kids-4", "fluency"): (1, ["Eating out", "Making phone calls", "Choosing TV programmes",
                                "Describing accidents", "In the playground"]),
    ("kids-5", "fluency"): (1, ["Booking tickets", "Expressing opinions", "Passing on messages",
                                "Detailed descriptions"]),
    ("kids-6", "fluency"): (1, ["Discussing future plans", "Requesting favours", "Solving problems",
                                "Dream adventures"]),
}


def film_title(level: str, kind: str, number: int) -> str:
    """The title of a Skills or Fluency film."""
    first, titles = FILM_TITLES[level, kind]
    return titles[number - first]


def kids_videos(folder: Path, unit_titles: dict[str, list[str]]) -> list[tuple[str, int, str, str, Path]]:
    """Return every Kids video as (level id, unit number, kind, title, file). Raises an
    error if a video is missing, so a half-downloaded folder is not imported silently."""
    videos = []
    for level, (first_unit, names) in STORY_FILES.items():
        titles = STARTER_STORY_TITLES if level == "kids-starter" else unit_titles[level]
        for unit, name in enumerate(names, start=first_unit):
            videos.append((level, unit, "story", titles[unit], folder / f"{name}.mp4"))
    file_names = [path.name for path in folder.iterdir()]
    for level, kind, pattern, expected in VIDEO_FILES:
        numbers = {int(match.group(1)): match.group() for name in file_names
                   if (match := re.fullmatch(pattern, name))}
        if len(numbers) != expected:
            raise ValueError(f"{level} {kind}: {len(numbers)} files, expected {expected}")
        for number, name in sorted(numbers.items()):
            unit = number if kind == "skills" else number * 3  # Fluency Time! 1 closes units 1-3
            videos.append((level, unit, kind, film_title(level, kind, number), folder / name))
    missing = [str(path) for *_, path in videos if not path.is_file()]
    if missing:
        raise ValueError(f"missing videos: {missing}")
    return videos
