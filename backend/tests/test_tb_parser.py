"""Tests for the Teacher's Book parser and answer splitting (small hand-made samples)."""
from importers.tb_parser import parse_teachers_book
from importers.teachers_book import split_answers

SAMPLE_PAGE = """STARTER
SB p10
Lead in to the topic.
1 Refer students to the Starter section.
2 e 1.1 Play the recording for students to check.
Answers and audioscript
e 1.1 Getting to know you
1 A Where were you born?
B In Hamburg.
My life up to now!
SB p11
1 e 1.2 Focus students' attention on the photo.
e 1.2 See SB p10.
Answers
2 'm living
9 has
3 'm studying
2 Focus attention on the text.
Rafieienglishclinic.com
Unit 1 • Getting to know you
18
\f
e 1.3 Conor and Karen
K I think we're typical.
Unit 1 • Getting to know you
"""


def test_parser_finds_sections_exercises_and_tracks():
    unit = parse_teachers_book(SAMPLE_PAGE)[0]
    assert (unit.number, unit.title) == (1, "Getting to know you")
    assert [(s.title, s.page) for s in unit.sections] == [("Starter", 10), ("My life up to now!", 11)]
    starter, story = unit.sections
    assert [e.number for e in starter.exercises] == [1, 2]
    assert starter.exercises[1].track_codes == ["1.1"]
    # "Answers and audioscript": the script stays with the track, the exercise points to it.
    assert starter.exercises[1].answer_lines == []
    assert starter.exercises[1].script_track == "1.1"
    assert "1 A Where were you born?" in unit.transcripts["1.1"][1]
    # "3 'm studying" is an answer item, "2 Focus attention" is the next exercise.
    assert [e.number for e in story.exercises] == [1, 2]
    assert story.exercises[0].answer_lines == ["2 'm living", "9 has", "3 'm studying"]
    assert unit.transcripts["1.1"][0] == "Getting to know you"
    assert "1.2" not in unit.transcripts  # printed in the Student's Book
    assert unit.transcripts["1.3"] == ("Conor and Karen", "K I think we're typical.")


def test_split_answers_sorts_items_and_keeps_free_text():
    lines = ["2 'm living", "9 has", "3 'm studying", "She's working as a busker because it's very expensive to live in",
             "London and she doesn't have a job."]
    result = split_answers(lines)
    assert result[:3] == [("2", "'m living"), ("3", "'m studying"), ("9", "has")]
    assert result[3] == (None, "She's working as a busker because it's very expensive to live in "
                               "London and she doesn't have a job.")


def test_split_answers_joins_wrapped_lines():
    lines = ["Suggested intro", "1 Probably not; it looks as if they have just met. They probably",
             "started talking about their phones.", "2 Yes."]
    assert split_answers(lines) == [
        (None, "Suggested intro"),
        ("1", "Probably not; it looks as if they have just met. They probably started talking about their phones."),
        ("2", "Yes."),
    ]


def test_exercise_number_on_its_own_line_is_kept():
    page = "STARTER\nSB p10\n1 Look at the photo.\n2\ne 1.4 Play the recording.\nUnit 1 • Hello\n"
    unit = parse_teachers_book(page)[0]
    assert [(e.number, e.track_codes) for e in unit.sections[0].exercises] == [(1, []), (2, ["1.4"])]


def test_track_line_with_an_instruction_is_not_a_script_title():
    page = ("STARTER\nSB p10\n1 Focus attention on the photo of Maria.\n"
            "e 1.11 Bring the focus back to Maria. Make it clear that\nthe audio is the same.\n"
            "Unit 1 • Hello\n")
    unit = parse_teachers_book(page)[0]
    assert "1.11" not in unit.transcripts
    exercise = unit.sections[0].exercises[0]
    assert exercise.track_codes == ["1.11"] and "Bring the focus back" in exercise.instruction


def test_missing_section_heading_uses_the_page():
    page = "e 1.5 At a cafe\nW Here you are.\nM Thank you.\nSB p15\n1 Focus on the chart.\nUnit 1 • Hello\n"
    unit = parse_teachers_book(page)[0]
    assert unit.sections[0].title == "Page 15"
