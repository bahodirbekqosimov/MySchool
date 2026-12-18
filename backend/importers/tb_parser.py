"""Parse a Headway Teacher's Book (text from pdftotext) into units, sections, exercises,
answers and audioscripts.

The PDF text is not perfectly structured, so this parser uses rules that match how the
Teacher's Books are laid out:
- every page ends with a footer "Unit N • Title", which tells the unit of that page;
- a section title is the line just before "SB p10" (the Student's Book page);
- an exercise starts with its number, optionally followed by a track: "2 e 1.1 Play the...";
- answers follow a line "Answers" / "Answers and audioscript" / "Suggested answers";
- an audioscript starts with "e 1.3 Title" and runs until the next heading.
"""
import re
from dataclasses import dataclass, field

UNIT_FOOTER = re.compile(r"^Unit (\d+) [•·] (.+?)(?: – Overview)?$")
SB_PAGE = re.compile(r"^SB pp?(\d+)")
EXERCISE_START = re.compile(r"^(\d{1,2})\s+(?:e\s?(\d+\.\d+)\s+)?(\S.*)$")
TRACK_HEADING = re.compile(r"^e\s?(\d+\.\d+)\s*(.*)$")
TRACK_MENTION = re.compile(r"\be\s?(\d+\.\d+)")
ANSWERS_HEADING = re.compile(r"^(Answers?( and audioscripts?)?|(Suggested|Possible|Sample) answers?)$", re.I)
NOTE_HEADING = re.compile(r"^([A-Z][A-Z’' ]{4,}\b|Possible problems|About the text|Notes for activity)")
NOISE = re.compile(r"(Rafieienglishclinic|©|\.indb|^\d+/\d+/\d{4} \d+:\d+$|^\d{1,3}$|^[*\s]*$|^[A-Z]$)")
# First words of a teacher instruction; used to tell a new exercise from a numbered answer.
INSTRUCTION_WORDS = re.compile(
    r"^(Focus|Refer|Put|Ask|Elicit|Play|Read|Tell|Give|Pre-teach|Explain|Check|Students?|Get|Let|"
    r"Point|Write|Draw|Go|Look|Say|Model|Divide|Set|Demonstrate|Remind|Direct|Introduce|Lead|"
    r"Highlight|Allow|Brainstorm|Encourage|Drill|Monitor|Show|Discuss|Make|Start|Pairwork|Books|"
    r"This|Now|Before|If|With|Here|Find|Match|Complete|Choose|Deal|Do|Have|Copy|Go over|Review)\b")


@dataclass
class ParsedExercise:
    number: int
    instruction: str = ""
    track_codes: list[str] = field(default_factory=list)
    answer_lines: list[str] = field(default_factory=list)


@dataclass
class ParsedSection:
    title: str
    page: int | None
    exercises: list[ParsedExercise] = field(default_factory=list)


@dataclass
class ParsedUnit:
    number: int
    title: str = ""
    sections: list[ParsedSection] = field(default_factory=list)
    transcripts: dict[str, tuple[str, str]] = field(default_factory=dict)  # code -> (title, text)


def clean_lines(page: str) -> list[str]:
    """Return the page's lines without blank lines, page numbers, footers and copyright noise."""
    lines = []
    for raw in page.splitlines():
        line = raw.replace("\t", " ").strip()
        if line and not NOISE.search(line):
            lines.append(line)
    return lines


def page_unit(lines: list[str]) -> tuple[int, str] | None:
    """Return (unit number, unit title) from the page footer, or None for non-unit pages."""
    for line in lines:
        match = UNIT_FOOTER.match(line)
        if match:
            return int(match.group(1)), match.group(2).strip()
    return None


class TeachersBookParser:
    """Walks through the pages line by line and builds ParsedUnit objects."""

    def __init__(self) -> None:
        self.units: dict[int, ParsedUnit] = {}
        self.unit: ParsedUnit | None = None
        self.section: ParsedSection | None = None
        self.exercise: ParsedExercise | None = None
        self.mode = "none"  # none | instruction | answers | transcript | note
        self.transcript_code: str | None = None
        self.answers_include_script = False

    def parse(self, text: str) -> list[ParsedUnit]:
        """Parse the whole book text (pages separated by form feeds)."""
        for page in text.split("\f"):
            lines = clean_lines(page)
            found = page_unit(lines)
            if found is None:
                continue  # intro, photocopiables, tests: not unit notes
            number, title = found
            if self.unit is None or self.unit.number != number:
                self.unit = self.units.setdefault(number, ParsedUnit(number, title))
                self.section, self.exercise, self.mode = None, None, "none"
            body = [line for line in lines if not UNIT_FOOTER.match(line)]
            for index, line in enumerate(body):
                next_line = body[index + 1] if index + 1 < len(body) else ""
                self.handle_line(line, next_line)
        return [self.units[number] for number in sorted(self.units)]

    def handle_line(self, line: str, next_line: str) -> None:
        """Decide what one line is and update the current state."""
        if SB_PAGE.match(line):
            return  # already used as look-ahead for the section title
        page_match = SB_PAGE.match(next_line)
        if page_match:
            self.start_section(line, int(page_match.group(1)))
        elif ANSWERS_HEADING.match(line) and self.exercise:
            self.mode = "answers"
            self.answers_include_script = "audioscript" in line.lower()
        elif self.is_exercise_start(line):
            self.start_exercise(line)
        elif (heading := TRACK_HEADING.match(line)) and not EXERCISE_START.match(line):
            self.start_transcript(heading.group(1), heading.group(2))
        elif NOTE_HEADING.match(line):
            self.mode = "note"
        else:
            self.add_text(line)

    def start_section(self, title: str, page: int) -> None:
        self.section = ParsedSection(title=title.title() if title.isupper() else title, page=page)
        self.unit.sections.append(self.section)
        self.exercise, self.mode = None, "none"

    def is_exercise_start(self, line: str) -> bool:
        """True if the line starts the next exercise of the current section."""
        match = EXERCISE_START.match(line)
        if not match or self.section is None:
            return False
        last = self.exercise.number if self.exercise else 0
        if not last < int(match.group(1)) <= last + 3:
            return False
        if match.group(2):
            return True  # "3 e 1.4 ..." is always an exercise
        if self.mode in ("answers", "transcript", "answers_transcript", "note"):
            # Inside answers, "3 has" is an answer item; a real exercise starts with an instruction.
            return bool(INSTRUCTION_WORDS.match(match.group(3)))
        return True

    def start_exercise(self, line: str) -> None:
        match = EXERCISE_START.match(line)
        self.exercise = ParsedExercise(number=int(match.group(1)), instruction=match.group(3))
        if match.group(2):
            self.exercise.track_codes.append(match.group(2))
        self.section.exercises.append(self.exercise)
        self.mode = "instruction"
        self.add_track_mentions(match.group(3))

    def start_transcript(self, code: str, title: str) -> None:
        if title.lower().startswith("see sb"):
            self.mode = "note"  # the script is printed in the Student's Book, not here
            return
        combined = self.mode == "answers" and self.answers_include_script and self.exercise
        if combined:
            # "Answers and audioscript": the script is the answer as well.
            self.exercise.answer_lines.append(f"e {code} {title}".strip())
        self.unit.transcripts[code] = (title, "")
        self.transcript_code = code
        self.mode = "answers_transcript" if combined else "transcript"

    def add_track_mentions(self, text: str) -> None:
        for code in TRACK_MENTION.findall(text):
            if code not in self.exercise.track_codes:
                self.exercise.track_codes.append(code)

    def add_text(self, line: str) -> None:
        """Append an ordinary line to whatever block is open."""
        if self.mode == "instruction" and self.exercise:
            self.exercise.instruction += " " + line
            self.add_track_mentions(line)
        elif self.mode in ("answers", "answers_transcript") and self.exercise:
            self.exercise.answer_lines.append(line)
        if self.mode in ("transcript", "answers_transcript") and self.transcript_code:
            title, text = self.unit.transcripts[self.transcript_code]
            self.unit.transcripts[self.transcript_code] = (title, f"{text}\n{line}".strip())


def parse_teachers_book(text: str) -> list[ParsedUnit]:
    """Parse the full text of a Teacher's Book and return its units."""
    return TeachersBookParser().parse(text)
