# MySchool Headway API — v1

API for the MySchool teachers' site. Teachers use it in class (mostly on an
e-board) to play listenings, show videos, and see exercise answers for the
**Headway 5th edition** books.

- Only teachers use the site. There are no student accounts.
- Content is static: it is imported once on the server. The API is read-only
  for content. Only the admin endpoints change data (teacher accounts).
- Exams are **not** part of v1. They will be added later.

---

## 1. Basics

| Item | Value |
|---|---|
| Base URL | `https://<server>/api/v1` |
| Interactive docs | `https://<server>/docs` (Swagger; can be turned off on the server) |
| CORS | The frontend's address must be listed in the server's `CORS_ORIGINS` |
| Caching | Content `GET` answers have an `ETag` and `Cache-Control: private, max-age=300`; send `If-None-Match` to get `304` when nothing changed |
| Format | JSON, UTF-8 |
| Auth | JWT in header: `Authorization: Bearer <access_token>` |
| Dates | ISO 8601, UTC (`2026-12-17T10:00:00Z`) |

Every endpoint except `POST /auth/login`, `POST /auth/refresh` and
`GET /health` needs a valid access token.

### Error format

All errors use the same shape:

```json
{
  "error": {
    "code": "not_found",
    "message": "Unit 15 does not exist in book elementary-sb"
  }
}
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `bad_request` | Wrong parameters |
| 401 | `unauthorized` | No token, bad token, or expired token |
| 403 | `forbidden` | Teacher calls an admin endpoint, or account is blocked |
| 404 | `not_found` | Book, unit, exercise, track or lesson does not exist |
| 422 | `validation_error` | Request body is invalid |
| 429 | `too_many_requests` | Too many login attempts |
| 500 | `server_error` | Bug on our side |

---

## 2. Identifiers

### Levels

`beginner`, `elementary`, `pre-intermediate`, `intermediate`,
`upper-intermediate`, `advanced`

### Books

A book id is `<level>-<part>`, where part is `sb` (Student's Book), `wb`
(Workbook) or `rb` (MySchool's own "My Reading Book").

Examples: `elementary-sb`, `pre-intermediate-wb`, `advanced-sb`, `elementary-rb`.

The reading books are `beginner-rb`, `beginner-plus-rb` (level `beginner-plus`),
`elementary-rb` and `pre-intermediate-rb`. They have no units (`units_count: 0`),
videos or exercises, and no printed page numbers (every `page` is `null`; use
`index`). Their `edition` is `1`.

The stories of the first three reading books have audio: 72, 38 and 40 tracks. A track id
is the number of the story in the book (`1` … `72`), `title` is the title of the story and
`unit` is `null`. `pre-intermediate-rb` has no audio yet, and neither has story 19 of
`beginner-plus-rb` ("Sammy Seal").

Kids books: Oxford "Family and Friends" 2nd edition (British), levels `kids-starter`,
`kids-1` … `kids-6`, parts `cb` (Class Book) and `wb` (Workbook): `kids-starter-cb`,
`kids-starter-wb`, `kids-1-cb`, … `kids-6-wb` (14 books). What is different from Headway:

- Units start at **0**: unit 0 is the "Starter" unit at the front of the book. The last
  Class Book unit is called "Culture" (the extra pages at the back). Use the `number`
  values from `GET /books/{id}/units`, do not count from 1.
- All pages, class audio and videos are there; there are no exercises or answers
  (`sections` is `[]`). Workbooks have pages and units only.
- A track id is a plain number without a dot: `57` (it goes on through the whole book).
- Video `kind` is `story`, `skills` or `fluency`. A unit can have 0-3 videos. Starter has
  stories only, levels 5 and 6 have fluency films only.
- Class Books also have printable PDF worksheets (section 8b).

### Tracks (listenings)

A track id is the number printed next to the 🔊 icon in the book:
`<unit>.<number>`, for example `1.13` = unit 1, track 13. Kids books: a plain number, `57`.
Reading books: the number of the story, `3`.
The teacher sees the same number in the book and on the site.

### Exercises

Exercise numbers in Headway restart inside each section of a unit
(Grammar, Listening, Vocabulary, ...), so "unit 1, exercise 6" can exist more
than once. Because of this every exercise has its own numeric `id` from the
server. Use the `id` to fetch one exercise. The `number` and `section` fields
are for display.

---

## 3. Auth

### `POST /auth/login`

Request:

```json
{ "username": "dilnoza", "password": "secret" }
```

Response `200`:

```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

- Access token lives **60 minutes**, refresh token **7 days**.
- After 5 failed attempts in 15 minutes for the same username, the API returns
  `429` until the window ends.

### `POST /auth/refresh`

Request: `{ "refresh_token": "eyJ..." }`

Response `200`: same shape as login. The old refresh token stops working
(rotation). If the same old token comes again within **30 seconds** (for example the
page reloaded while the answer was on its way), the API returns the same new pair
instead of `401`, as long as that pair has not been used or logged out.

### `POST /auth/logout`

Request: `{ "refresh_token": "eyJ..." }` → `204`. The refresh token is revoked.

### `GET /auth/me`

```json
{
  "id": 7,
  "username": "dilnoza",
  "full_name": "Dilnoza Karimova",
  "role": "teacher",
  "created_at": "2026-12-17T10:00:00Z"
}
```

`role` is `superadmin`, `admin` or `teacher`.

### `PATCH /auth/me`

The profile page: `{ "full_name": "Dilnoza Karimova" }` → the same object as `GET /auth/me`.

### `POST /auth/me/password`

```json
{ "current_password": "old-secret", "new_password": "new-secret1" }
```

→ `200` with a new token pair (same shape as login): all other sessions end, so store
these tokens. `400` if the current password is wrong; wrong attempts count like failed
logins (`429` after too many). New password: at least 8 characters.

---

## 4. Books and units

### `GET /books`

```json
[
  {
    "id": "elementary-sb",
    "level": "elementary",
    "part": "sb",
    "title": "Headway Elementary Student's Book",
    "edition": 5,
    "units_count": 12,
    "answers_available": true,
    "transcripts_available": true,
    "pages_available": true,
    "resources_count": 0,
    "tracks_count": 169
  }
]
```

`answers_available: false` means the answers are not imported yet (for now:
Upper-Intermediate and Advanced). Show "Answers are not added yet" in the UI.
`pages_available: true` means the book's pages can be shown as images
(`GET /books/{book_id}/pages`). `resources_count` is the number of PDF worksheets
(`GET /books/{book_id}/resources`) and `tracks_count` the number of audio tracks
(`GET /books/{book_id}/tracks`); `0` = the book has none.

### `GET /books/{book_id}`

One book, same object as in the list above.

### `GET /books/{book_id}/units`

```json
[
  { "number": 1, "title": "Getting to know you", "pages": [10, 19], "answer_pages": null,
    "tracks_count": 16, "videos_count": 2 }
]
```

`pages` is `[first, last]`: the printed page numbers where the unit starts and ends
(the same numbers as `page` in `GET /books/{book_id}/pages`), read from the page
footers. It is `null` when not known. The unit page below has the same field.

`answer_pages` (Workbooks only, else `null`) is `[first, last]` printed page numbers
of the Answer key at the back of the Workbook that hold this unit's answers. The key
is shown as page images: OCR of the scanned key text is not reliable enough to turn
it into answer items. A page can also hold the end of the previous unit or the start
of the next one.

### `GET /books/{book_id}/units/{unit}`

Everything for one unit in one request: sections with their exercises, all
tracks and all videos. Answers are **not** included here (use the exercise
endpoint), so this response stays small.

```json
{
  "book_id": "pre-intermediate-sb",
  "number": 1,
  "title": "Getting to know you",
  "pages": [10, 19],
  "answer_pages": null,
  "sections": [
    {
      "title": "Listening and speaking",
      "exercises": [
        { "id": 412, "number": 6, "page": 13, "track_ids": ["1.11"], "has_answers": true, "has_note": false }
      ]
    }
  ],
  "tracks": [
    { "id": "1.11", "title": "What happened next?", "duration_sec": 94 }
  ],
  "videos": [
    { "id": 31, "unit": 1, "kind": "opener", "title": "Unit 1 opener", "duration_sec": 85 },
    { "id": 32, "unit": 1, "kind": "main", "title": "London", "duration_sec": 312 }
  ]
}
```

`page` can be `null` when the page number is unknown. It is the Student's Book
page where the exercise's section starts (taken from the Teacher's Book), so it
can be one page earlier than the exercise itself.

`has_note` is `true` when the exercise has a Teacher's Book `note` (see the next
section), e.g. "The answers are in the audioscript of track 1.3". Such exercises often
have `has_answers: false`, so show the answer button when either flag is `true`.

---

## 5. Exercises (answers)

### `GET /exercises/{exercise_id}`

```json
{
  "id": 412,
  "book_id": "pre-intermediate-sb",
  "unit": 1,
  "section": "Listening and speaking",
  "number": 6,
  "page": 13,
  "instruction": "Read the questions as a class...",
  "track_ids": ["1.11"],
  "answers": [
    { "item": null, "text": "Ross made Kitty a wardrobe. He went to Bristol to see her..." }
  ],
  "note": null
}
```

- `answers` is a list. For numbered items `item` is `"1"`, `"2"`, ...;
  for free text it is `null`.
- `note` holds extra text such as `"Students' own answers"`, or
  `"The answers are in the audioscript of track 1.3."` when the Teacher's Book gives the
  answers as a script; then `answers` can be `[]` and the script is the track's
  `transcript`.
- If the book has no answers yet, `answers` is `[]`.
- `page` is the Student's Book page where the exercise's section starts.
- A section's `title` is `"Page 15"` when the Teacher's Book has no heading for it.

### `GET /books/{book_id}/units/{unit}/answers`

All exercises of a unit **with** their answers (same objects as above, in a
list). Useful for a "show all answers" screen.

---

## 6. Listenings

### `GET /books/{book_id}/tracks`

Every track of a book in book order (by unit, then by number). This is the way to list
the stories of a reading book, which has no units: `GET /books/beginner-rb/tracks`

```json
[
  { "id": "1", "title": "My Friend Ben", "duration_sec": 9, "unit": null },
  { "id": "2", "title": "Mika and My Bag", "duration_sec": 16, "unit": null }
]
```

- `unit` is the number of the unit; `null` in the reading books.
- `title` is `""` when the book prints none (Kids books).
- A book without audio gives `[]`. There are no links here: get one track to play it.

### `GET /books/{book_id}/tracks/{track_id}`

Example: `GET /books/elementary-sb/tracks/1.13`

```json
{
  "id": "1.13",
  "book_id": "elementary-sb",
  "unit": 1,
  "title": "Where's Maria?",
  "duration_sec": 121,
  "exercise_ids": [87],
  "transcript": "1 A Hi Maria! ...",
  "stream_url": "/media/audio/elementary-sb/1.13.mp3?md5=Xy1...&expires=1766000000"
}
```

- `unit` is `null` in the reading books.
- `transcript` can be `null` if it is not available yet.
- `stream_url` is a signed link (see section 8). Put it directly into
  `<audio src="...">`. It starts with `/media/...`, or with the server address
  (`https://<server>/media/...`) when the server sets `MEDIA_BASE_URL`.

---

## 7. Videos

### `GET /books/{book_id}/units/{unit}/videos`

```json
[
  {
    "id": 32,
    "unit": 1,
    "kind": "main",
    "title": "London",
    "duration_sec": 312,
    "stream_url": "/media/video/elementary-sb/unit-01-main.mp4?md5=...&expires=..."
  }
]
```

`kind`: `opener` (short unit opener) or `main` (the "Watch a video" video). Kids books:
`story` (the unit's cartoon story), `skills` (Skills Time! film) or `fluency` (Everyday
English film, in every third unit).

### `GET /videos/{video_id}`

One video, same object as above.

---

## 8. Media streaming

`<audio>` and `<video>` tags cannot send the `Authorization` header, so media
files are protected with **signed links** instead of JWT.

- The API returns `stream_url` (`image_url` for book pages, `file_url` for PDF worksheets)
  with `md5` and `expires` parameters.
- A link stays **the same for the whole clock hour** and works for **at least
  2 hours** (up to 3). Same URL means the browser can use its cache. After it expires
  nginx returns `403`; fetch the track, video, pages or resources again to get a fresh link.
- nginx serves the file and supports HTTP `Range` requests (`206 Partial
  Content`), so seeking and partial loading work out of the box.
- Media files are cached by the browser (`Cache-Control: private, max-age=7200`).

---

## 8a. Book pages

### `GET /books/{book_id}/pages`

Every page of the book as a WebP image (about 1600 px wide), in PDF order.

```json
{
  "book_id": "elementary-sb",
  "pages": [
    { "index": 1, "page": null, "width": 1600, "height": 2017,
      "image_url": "https://<server>/media/pages/elementary-sb/0001.webp?md5=...&expires=..." },
    { "index": 16, "page": 15, "width": 1600, "height": 2017, "image_url": "...",
      "tracks": [ { "id": "1.13", "x": 9.0, "y": 53.3, "w": 3.8, "h": 1.4 } ],
      "exercises": [ { "id": 2374, "x": 7.4, "y": 54.0 } ] }
  ]
}
```

- `index`: order in the PDF, from 1.
- `page`: the number printed on the page; `null` for covers and pages without one.
  It is the same numbering as the exercises' `page`.
- `image_url` is a signed link like the audio and video links (section 8).
- `tracks`: track labels printed on the page; each is a box in % of the page width
  (`x`, `w`) and height (`y`, `h`) from the top-left corner. In the reading books the box
  is around the title of the story, so pressing the title can play it.
- `exercises`: the centre of each exercise number on the page, in %.
- Both come from OCR of the scanned pages, so some labels and numbers can be missing
  (not in the reading books). Exercise numbers exist only in books with exercises.
- Available for all Student's Books, Workbooks and reading books (`pages_available`).

---

## 8b. Resources (PDF worksheets)

### `GET /books/{book_id}/resources`

Printable PDF worksheets and teacher's notes that go with a book. For now only the seven
Kids Class Books have them (349 files); every other book returns `[]`. The order is:
teacher's notes, worksheets by unit, play scripts.

`?unit=N` returns only the worksheets for that unit, for example `?unit=3`:

```json
[
  { "id": 377, "kind": "writing_portfolio", "title": "Writing portfolio A", "units": [1, 3], "pages_count": 1,
    "file_url": "https://<server>/media/resources/kids-1-cb/writing_portfolio-01.pdf?md5=...&expires=..." },
  { "id": 384, "kind": "values", "title": "Take care in the sun", "units": [3, 3], "pages_count": 1,
    "file_url": "..." }
]
```

- `units` is `[first, last]`: the units the file is for. A file for units 1-3 is in the list
  of each of these units. `null` means the whole book; such files come only without `?unit`.
- Kids units start at 0, so `?unit=0` is a valid request. Only the Starter book has
  worksheets for unit 0; in levels 1-6 units "Starter" (0) and "Culture" return `[]`.
- `file_url` is a signed link like the audio and video links (section 8). It opens without
  the `Authorization` header and is served as `application/pdf`.
- `resources_count` in `GET /books` is the number of files of the book (`0` = none).
- Do not store the `id` or the link: ids change when the content is imported again.

| `kind` | What it is | Kids levels |
|---|---|---|
| `extra_writing` | Extra writing for one unit (Starter: handwriting practice) | Starter, 1-3 |
| `language_practice` | Grammar and vocabulary practice for one unit | 4-6 |
| `speaking_skills` | Speaking in pairs, for one unit | 5, 6 |
| `writing_skills` | Writing practice: for three units in levels 3-4, for one unit in 5-6 | 3-6 |
| `poster` | The texts of two class posters, for two units | 5, 6 |
| `writing_portfolio` | Writing after every three units, in two levels: A and B | 1-6 |
| `values` | Values (good behaviour): for one unit in Starter, 1-2, for three units in 3-6 | all |
| `values_project` | Values Time! project, for three units | Starter |
| `fluency_project` | Fluency Time! project, for three units | 1-6 |
| `cut_and_make` | Something to cut out and make, for one unit | Starter, 1-4 |
| `play_script` | A short play to act out; for the whole book | 1-6 |
| `teacher_notes` | For the teacher: how to use the worksheets; levels 3-6 also have the answer keys | 2-6 |

---

## 9. Lessons (lesson plans)

Built from MySchool's own lesson plans. Available for Beginner, Elementary,
Pre-Intermediate and Intermediate.

### `GET /courses/{level}/lessons`

```json
[
  { "number": 1, "unit": 1, "title": "Getting to know you", "sb_pages": "9-12" }
]
```

### `GET /courses/{level}/lessons/{number}`

```json
{
  "level": "pre-intermediate",
  "number": 1,
  "unit": 1,
  "title": "Getting to know you",
  "sb_pages": "9-12",
  "tb_pages": "17-22",
  "wb_homework_pages": "6-8",
  "extra": ["Frankenstein (reader)", "Tactics for Listening (Basic), unit 1"],
  "exercise_ids": [401, 402, 403],
  "track_ids": ["1.1", "1.2", "1.3"],
  "video_ids": [31]
}
```

`exercise_ids`, `track_ids` and `video_ids` are the content on the lesson's
Student's Book pages. They may be empty if page numbers are unknown.

---

## 10. Accounts (superadmin and admins)

Three roles:

| Role | Sees in `/admin/users` | Can create | Can change and delete |
|---|---|---|---|
| `superadmin` | every admin and teacher | admins and teachers | every admin and teacher, also their `role` |
| `admin` | only the teachers they created | teachers | only the teachers they created |
| `teacher` | — (`403`) | — | — |

An admin never sees other admins or their teachers: those ids answer `404`. Nobody
changes their own account here (`400`); use the profile (`/auth/me`). The superadmin
account is made only on the server with `python -m app.cli create-superadmin <username>`.

The same endpoints also answer at the old path `/admin/teachers` (deprecated).

### `GET /admin/users`

```json
[
  { "id": 7, "username": "dilnoza", "full_name": "Dilnoza Karimova", "role": "teacher",
    "is_active": true, "created_at": "2026-12-17T10:00:00Z",
    "created_by_id": 3, "created_by_username": "aziza" }
]
```

Superadmin filters: `?role=admin`, `?role=teacher`, `?created_by=3` (that admin's
teachers). `created_by_id` is `null` for accounts made on the command line or whose
creator was deleted.

### `POST /admin/users`

```json
{ "username": "dilnoza", "full_name": "Dilnoza Karimova", "password": "secret123", "role": "teacher" }
```

→ `201` with the account. `role` is `teacher` (default) or `admin`; only the superadmin
may create admins (`403` otherwise). `409 conflict` if the username is taken.
Username: 3–50 characters (letters, digits, `.`, `_`, `-`). Password: at least 8 characters.

### `PATCH /admin/users/{id}`

Any of: `full_name`, `password` (reset), `is_active` (block / unblock), `role`
(superadmin only: `teacher` or `admin`). Blocking or a password reset also revokes all
the account's refresh tokens.

### `DELETE /admin/users/{id}`

→ `204`. The teachers of a deleted admin stay (`created_by_id` becomes `null`); then
only the superadmin manages them.

---

## 11. Health

### `GET /health`

No auth. For monitoring. Checks the database and Redis:

```json
{ "status": "ok", "database": "ok", "redis": "ok" }
```

Returns `503` with `"status": "error"` when one of them does not answer.

---

## 12. Content coverage (v1)

| Level | Audio | Video | Answers (SB) | Transcripts | Lessons |
|---|---|---|---|---|---|
| Beginner | ✅ | ✅ | ✅ | ✅ | ✅ |
| Elementary | ✅ | ✅ | ✅ | ✅ | ✅ |
| Pre-Intermediate | ✅ | ✅ | ✅ | ✅ | ✅ |
| Intermediate | ✅ | ✅ | ✅ | ✅ | ✅ |
| Upper-Intermediate | ✅ | ✅ | ❌ | partly (26 of 156, OCR) | ❌ |
| Advanced | ✅ | ✅ | ❌ | most (116 of 142, OCR) | ❌ |

Upper-Intermediate and Advanced transcripts come from OCR of the Student's Book
Audioscript pages. The Upper-Intermediate book prints only some scripts, and in
both books some scripts are printed on the unit pages instead; those tracks have
`transcript: null`.

All six Workbooks have audio (Beginner, Pre-Intermediate and Intermediate since
2026-12-23). Workbooks have no exercise list; their answers are the Answer key pages
(`answer_pages` of each unit).

Reading books: audio of 150 stories (Beginner 72, Beginner+ 38, Elementary 40), no
transcripts because the text is on the page. Pre-Intermediate has no audio yet.

Answers and transcripts are parsed automatically from the Teacher's Books, so a
few exercises may be split or merged wrongly. Report such cases with the
exercise `id`.
