"""Response models of the content and lesson endpoints. They check the answers and give
Swagger (/docs) the exact JSON shapes for the frontend."""
from pydantic import BaseModel


class BookOut(BaseModel):
    """A book. id is "<level>-<part>", e.g. "elementary-sb"."""

    id: str
    level: str
    part: str
    title: str
    edition: int
    units_count: int
    answers_available: bool
    transcripts_available: bool
    pages_available: bool
    resources_count: int = 0  # the defaults keep books cached before these fields valid
    tracks_count: int = 0


class UnitSummaryOut(BaseModel):
    """A unit in the book's unit list. pages = [first, last] printed page (None if unknown);
    answer_pages = the same for the Workbook Answer key pages with the unit's answers."""

    number: int
    title: str
    pages: list[int] | None = None  # the defaults keep unit lists cached before these fields valid
    answer_pages: list[int] | None = None
    tracks_count: int
    videos_count: int


class ExerciseSummaryOut(BaseModel):
    """An exercise on the unit page (without answers). has_note: the Teacher's Book note says
    where the answers are (e.g. in a track's audioscript), even when has_answers is false."""

    id: int
    number: int
    page: int | None
    track_ids: list[str]
    has_answers: bool
    has_note: bool = False  # the default keeps unit pages cached before this field valid


class SectionOut(BaseModel):
    title: str
    exercises: list[ExerciseSummaryOut]


class TrackSummaryOut(BaseModel):
    id: str
    title: str
    duration_sec: int | None


class VideoSummaryOut(BaseModel):
    id: int
    unit: int
    kind: str  # "opener" or "main"; Kids books: "story", "skills" or "fluency"
    title: str
    duration_sec: int | None


class UnitOut(BaseModel):
    """Everything on one unit page. pages = [first, last] printed page (None if unknown);
    answer_pages = the Workbook Answer key pages with the unit's answers (None if none)."""

    book_id: str
    number: int
    title: str
    pages: list[int] | None = None
    answer_pages: list[int] | None = None
    sections: list[SectionOut]
    tracks: list[TrackSummaryOut]
    videos: list[VideoSummaryOut]


class AnswerOut(BaseModel):
    item: str | None  # "1", "2", ... or None for free text
    text: str


class ExerciseOut(BaseModel):
    """One exercise with its answers and the Teacher's Book note."""

    id: int
    number: int
    page: int | None
    track_ids: list[str]
    book_id: str
    unit: int
    section: str
    instruction: str
    answers: list[AnswerOut]
    note: str | None


class BookTrackOut(TrackSummaryOut):
    """A listening in the list of all tracks of a book. unit is None in the reading books,
    which have no units."""

    unit: int | None


class TrackOut(BookTrackOut):
    """A listening with its signed stream_url (valid at least 2 hours)."""

    book_id: str
    exercise_ids: list[int]
    transcript: str | None
    stream_url: str


class VideoOut(VideoSummaryOut):
    stream_url: str


class LessonSummaryOut(BaseModel):
    number: int
    unit: int | None
    title: str
    sb_pages: str | None


class LessonOut(BaseModel):
    """One lesson of a MySchool lesson plan with the ids of its content."""

    level: str
    number: int
    unit: int | None
    title: str
    sb_pages: str | None
    tb_pages: str | None
    wb_homework_pages: str | None
    extra: list[str]
    exercise_ids: list[int]
    track_ids: list[str]
    video_ids: list[int]


class PageTrackOut(BaseModel):
    """A track label on the page image: its box in % of the page width (x, w) and height
    (y, h), measured from the top-left corner."""

    id: str
    x: float
    y: float
    w: float
    h: float


class PageExerciseOut(BaseModel):
    """The centre of an exercise number on the page image, in % from the top-left corner."""

    id: int
    x: float
    y: float


class PageOut(BaseModel):
    """One book page image. index = order in the PDF; page = number printed on it (None for
    covers). The page of an exercise is the page where its section starts. tracks and
    exercises say where to put Play and answer buttons on the image."""

    index: int
    page: int | None
    width: int
    height: int
    image_url: str
    tracks: list[PageTrackOut] = []  # the defaults keep pages cached before these fields valid
    exercises: list[PageExerciseOut] = []


class BookPagesOut(BaseModel):
    book_id: str
    pages: list[PageOut]


class ResourceOut(BaseModel):
    """A PDF worksheet or teacher's note. units = [first, last] unit it is for (None = the
    whole book). file_url is a signed link (valid at least 2 hours)."""

    id: int
    kind: str
    title: str
    units: list[int] | None
    pages_count: int
    file_url: str
