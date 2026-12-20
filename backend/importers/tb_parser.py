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
    r"This|Now|Before|If|With|Here|Find|Match|Complete|Choose|Deal|Do|Have|Copy|Go over|Review|"
    r"Bring|Pause|Repeat|Stop|Use|Listen|Agree|Practise|Practice)\b")
BARE_NUMBER = re.compile(r"^\d{1,2}$")
SENTENCE_BREAK = re.compile(r"[a-z)]\.\s+[A-Z]")  # "... Maria. Make it clear"
SPEAKER_LINE = re.compile(r"^[A-Z]{1,2} [A-Z]")  # a transcript line: "M Thank you."


@dataclass
class ParsedExercise:
    number: int
    instruction: str = ""
    track_codes: list[str] = field(default_factory=list)
    answer_lines: list[str] = field(default_factory=list)
    script_track: str | None = None  # "Answers and audioscript": the answers are in this script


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
    """Return the page's lines without blank lines, page numbers, footers and copyright noise.

    An exercise number printed on its own line just before "e 1.11 ..." is joined to that
    line; otherwise it would be thrown away as a page number.
    """
    raw_lines = [raw.replace("\t", " ").strip() for raw in page.splitlines()]
    raw_lines = [line for line in raw_lines if line]
    lines = []
    index = 0
    while index < len(raw_lines):
        line = raw_lines[index]
        next_line = raw_lines[index + 1] if index + 1 < len(raw_lines) else ""
        if BARE_NUMBER.match(line) and int(line) <= 30 and TRACK_HEADING.match(next_line):
            lines.append(f"{line} {next_line}")
            index += 2
            continue
        if not NOISE.search(line):
            lines.append(line)
        index += 1
    return lines


def looks_like_instruction(text: str) -> bool:
    """True for a teacher instruction ("Play the recording ...") rather than a script title.

    Instructions are long, wrapped sentences; titles are short ("Listen and check") or
    questions ("Have you ever...?"), so a title-like start alone is not enough.
    """
    starts_like_instruction = bool(INSTRUCTION_WORDS.match(text)) and len(text) >= 30 and not text.endswith("?")
    return starts_like_instruction or bool(SENTENCE_BREAK.search(text))


def section_title(candidate: str, page: int) -> str:
    """The section title is the line before "SB p10" when it looks like a heading.

    Sometimes the heading is missing from the PDF text and that line is the end of a
    transcript ("M Thank you.") or of a sentence; then the section is named after its page.
    """
    transcript_line = bool(SPEAKER_LINE.match(candidate)) and candidate[-1:] in ".!?"
    if (len(candidate) > 60 or candidate[:1].islower() or candidate.endswith(".")
            or EXERCISE_START.match(candidate) or transcript_line):
        return f"Page {page}"
    return candidate.title() if candidate.isupper() else candidate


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
            if looks_like_instruction(heading.group(2)):
                self.continue_instruction(line)
            else:
                self.start_transcript(heading.group(1), heading.group(2))
        elif NOTE_HEADING.match(line):
            self.mode = "note"
        else:
            self.add_text(line)

    def start_section(self, title: str, page: int) -> None:
        self.section = ParsedSection(title=section_title(title, page), page=page)
        self.unit.sections.append(self.section)
        self.exercise, self.mode = None, "none"

    def is_exercise_start(self, line: str) -> bool:
        """True if the line starts the next exercise of the current section."""
        match = EXERCISE_START.match(line)
        if not match or self.section is None:
            return False
        number, text = int(match.group(1)), match.group(3)
        last = self.exercise.number if self.exercise else 0
        if match.group(2) and number <= 30 and looks_like_instruction(text):
            return True  # "4 e 3.6 Play the recording ..." is always an exercise
        if not last < number <= last + 3:
            # Numbers restart at 1 when a sub-heading without "SB p" begins: accept "1 Put
            # students in pairs ..." (a clear teacher instruction) as the start of a new block.
            return (number == 1 < last and self.mode != "note"
                    and bool(INSTRUCTION_WORDS.match(text)) and len(text) >= 30)
        if match.group(2):
            return True  # "3 e 1.4 ..." is always an exercise
        if self.mode in ("answers", "transcript", "note"):
            # Inside answers, "3 has" is an answer item; a real exercise starts with an instruction.
            return bool(INSTRUCTION_WORDS.match(match.group(3)))
        return True

    def start_exercise(self, line: str) -> None:
        match = EXERCISE_START.match(line)
        number = int(match.group(1))
        if self.exercise and number <= self.exercise.number:
            # Numbering restarted: a sub-heading without its own page marker. Keep the
            # numbers unique inside a section by opening a new one with the same title.
            self.section = ParsedSection(title=self.section.title, page=self.section.page)
            self.unit.sections.append(self.section)
        self.exercise = ParsedExercise(number=number, instruction=match.group(3))
        if match.group(2):
            self.exercise.track_codes.append(match.group(2))
        self.section.exercises.append(self.exercise)
        self.mode = "instruction"
        self.add_track_mentions(match.group(3))

    def continue_instruction(self, line: str) -> None:
        """A teacher step that starts with a track ("e 1.3 Play the recording ...") but has no
        exercise number: it belongs to the current exercise, it is not a script heading."""
        if self.exercise is None:
            return
        self.mode = "instruction"
        self.exercise.instruction += " " + line
        self.add_track_mentions(line)

    def start_transcript(self, code: str, title: str) -> None:
        if title.lower().startswith("see sb"):
            self.mode = "note"  # the script is printed in the Student's Book, not here
            return
        if self.mode == "answers" and self.answers_include_script and self.exercise:
            # "Answers and audioscript": the answers are inside the script. Keep the script
            # with the track only and point the exercise to it.
            self.exercise.script_track = code
            if code not in self.exercise.track_codes:
                self.exercise.track_codes.append(code)
        self.unit.transcripts[code] = (title, "")
        self.transcript_code = code
        self.mode = "transcript"

    def add_track_mentions(self, text: str) -> None:
        for code in TRACK_MENTION.findall(text):
            if code not in self.exercise.track_codes:
                self.exercise.track_codes.append(code)

    def add_text(self, line: str) -> None:
        """Append an ordinary line to whatever block is open."""
        if self.mode == "instruction" and self.exercise:
            self.exercise.instruction += " " + line
            self.add_track_mentions(line)
        elif self.mode == "answers" and self.exercise:
            self.exercise.answer_lines.append(line)
        elif self.mode == "transcript" and self.transcript_code:
            title, text = self.unit.transcripts[self.transcript_code]
            self.unit.transcripts[self.transcript_code] = (title, f"{text}\n{line}".strip())


def parse_teachers_book(text: str) -> list[ParsedUnit]:
    """Parse the full text of a Teacher's Book and return its units."""
    return TeachersBookParser().parse(text)
