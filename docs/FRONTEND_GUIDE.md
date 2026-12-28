# Frontend guide — MySchool Headway API

How to build the frontend on top of the MySchool Headway backend. The site is for
**teachers only** (no student accounts) and is used mostly on classroom **e-boards**.
The backend gives the books, unit contents, exercise answers, listenings (audio +
transcript), videos and MySchool's lesson plans.

## 1. Basics

| | |
|---|---|
| Base URL | `https://api.myschool.memortech.uz/api/v1` |
| Interactive docs (Swagger) | https://api.myschool.memortech.uz/docs |
| Format | JSON, UTF-8; dates in UTC |
| Accounts | No sign-up. The admin creates teacher accounts. Ask the backend developer for a test account. |
| CORS | Allowed now: `http://localhost:5173`. Send your production address to the backend developer so it gets added. |

To try the API in Swagger: run `POST /auth/login`, copy `access_token`, press
**Authorize** and paste it. Swagger shows exact schemas for auth and admin; for content
endpoints use the examples in this guide.

## 2. Login and tokens

```http
POST /auth/login
{ "username": "teacher1", "password": "secret123" }

200 → { "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "bearer", "expires_in": 3600 }
```

- Send `Authorization: Bearer <access_token>` with every request except login/refresh.
- The **access token lives 60 minutes**, the **refresh token 7 days**.
- **Refresh tokens work once.** `POST /auth/refresh` with `{ "refresh_token": "..." }`
  returns a new pair, and the old refresh token stops working. If several requests get
  401 at the same time, run **one** refresh and let all of them wait for it (see the code
  below); two parallel refreshes would log the teacher out. If the page reloads while a
  refresh is on its way, sending the same old refresh token again within 30 seconds
  returns the same new pair, so the teacher stays logged in.
- Logout: `POST /auth/logout` with `{ "refresh_token": "..." }` → `204`, then forget both tokens.
- `GET /auth/me` → `{ "id": 7, "username": "teacher1", "full_name": "...", "role": "teacher", "created_at": "..." }`;
  `role` is `superadmin`, `admin` or `teacher`.
  Show admin screens only when `role` is `"admin"`.
- Login errors: `401` wrong username or password, `403` account blocked, `429` five
  wrong passwords in 15 minutes (show "Try again later"; even the right password is
  refused until then).

**E-boards are shared computers.** Keep the access token in memory and the refresh
token in `sessionStorage` (gone when the browser closes), and make the **Log out**
button easy to find.

```ts
const API = "https://api.myschool.memortech.uz/api/v1";
let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

export async function login(username: string, password: string): Promise<void> {
  const res = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw await toError(res);
  saveTokens(await res.json());
}

function saveTokens(tokens: { access_token: string; refresh_token: string }) {
  accessToken = tokens.access_token;
  sessionStorage.setItem("refresh_token", tokens.refresh_token);
}

// Only one refresh at a time: refresh tokens can be used once.
function refreshOnce(): Promise<boolean> {
  refreshing ??= (async () => {
    const refresh_token = sessionStorage.getItem("refresh_token");
    if (!refresh_token) return false;
    const res = await fetch(`${API}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token }),
    });
    if (!res.ok) return false;
    saveTokens(await res.json());
    return true;
  })().finally(() => (refreshing = null));
  return refreshing;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const send = () =>
    fetch(`${API}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init.headers, Authorization: `Bearer ${accessToken}` },
    });
  let res = await send();
  if (res.status === 401 && (await refreshOnce())) res = await send();
  if (res.status === 401) {
    sessionStorage.removeItem("refresh_token");
    window.location.assign("/login");
  }
  if (!res.ok) throw await toError(res);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

async function toError(res: Response): Promise<Error> {
  const body = await res.json().catch(() => null);
  return new Error(body?.error?.message ?? `HTTP ${res.status}`);
}
```

## 3. Errors

Every error has the same shape:

```json
{ "error": { "code": "not_found", "message": "Unit 15 does not exist in book elementary-sb" } }
```

| HTTP | `code` | Meaning |
|---|---|---|
| 400 | `bad_request` | Wrong request (e.g. an admin tries to block themself) |
| 401 | `unauthorized` | No token, wrong token, expired token, wrong password |
| 403 | `forbidden` | Account blocked, or a teacher calls an admin endpoint |
| 404 | `not_found` | No such book, unit, exercise, track, video or lesson |
| 409 | `conflict` | Username already taken |
| 422 | `validation_error` | Request body is invalid (`message` names the field) |
| 429 | `too_many_requests` | Too many failed logins |

## 4. How the content is organised

- **12 books.** Book id = `<level>-<part>`. Levels: `beginner`, `elementary`,
  `pre-intermediate`, `intermediate`, `upper-intermediate`, `advanced`. Part: `sb`
  (Student's Book) or `wb` (Workbook). Example: `elementary-sb`.
- **Units:** Beginner has 14, every other level 12.
- **Track id** is the number printed next to the 🔊 icon in the book: `"1.13"` = unit 1,
  track 13. Teachers see the same number in the book and on the site.
- **Exercise numbers restart in every section** of a unit, so "exercise 2" can appear
  several times in one unit. Always use the exercise `id` from the API.
- **Not everything exists for every book.** Check the flags and handle empty values:

| Book | Audio | Video | Exercises + answers | Transcripts | Lesson plans |
|---|---|---|---|---|---|
| Beginner, Elementary, Pre-Intermediate, Intermediate SB | yes | yes | yes | most | yes |
| Upper-Intermediate SB | yes | yes | no | some | no |
| Advanced SB | yes | yes | no | most | no |
| Elementary, Upper-Intermediate, Advanced WB | yes | no | no | no | no |
| Beginner, Pre-Intermediate, Intermediate WB | no | no | no | no | no |

  - `answers_available: false` → show "Answers are not added yet".
  - `transcript: null` → hide the transcript button.
  - Unit `title` can be `""` (Upper-Intermediate, Advanced) → show "Unit 3".
  - `page` can be `null`. `answers` can be `[]` (e.g. speaking exercises).
  - `note: "The answers are in the audioscript of track 1.3."` → show that track's
    transcript as the answer.
  - Unit page: `has_note: true` (often with `has_answers: false`) means the exercise has
    such a note → show the answer button when `has_answers` or `has_note` is `true`.
  - A section called `"Page 15"` had no heading in the Teacher's Book.
  - Unit `pages: [10, 19]` = printed first and last page of the unit → open the book
    at the first one (`page` in `GET /books/{book_id}/pages`). `null` when not known.
  - `part: "rb"` → MySchool's "My Reading Book" (`beginner-rb`, `beginner-plus-rb`,
    `elementary-rb`, `pre-intermediate-rb`): no units, every `page` is `null` (use `index`).
    Level `beginner-plus` exists only for this book. The first three have audio: one track per
    story, the track id is the number of the story, its `unit` is `null`.
  - Workbook unit `answer_pages: [84, 85]` = printed pages of the Answer key with this unit's
    answers → an "Answers" button that opens the book at the first one. `null` in other books.
  - Kids: levels `kids-starter`, `kids-1` … `kids-6` (Family and Friends), parts `cb` (Class
    Book) and `wb` (Workbook). Units start at **0** ("Starter" unit; do not test the number
    with `if (unit)`), the last Class Book unit is "Culture". `sections` is always `[]`: show
    tracks, videos and the pages. Track ids have no dot (`57`).
  - `tracks_count` above 0 → the book has audio. For now `0` in the Kids Workbooks and in
    `pre-intermediate-rb`.
  - `resources_count` above 0 → the book has printable PDF worksheets (section 5). For now
    only the Kids Class Books have them.
  - `pages_available: true` → the book's pages can be shown (section 5).

## 5. Screens and the requests they need

| Screen | Request |
|---|---|
| Book list | `GET /books` |
| Units of a book | `GET /books/{book_id}/units` |
| Unit page | `GET /books/{book_id}/units/{unit}` (one request: sections, exercises, tracks, videos) |
| "Show answer" button | `GET /exercises/{exercise_id}` |
| All answers of a unit | `GET /books/{book_id}/units/{unit}/answers` |
| Listening player | `GET /books/{book_id}/tracks/{track_id}` |
| All audio of a book, stories of a reading book | `GET /books/{book_id}/tracks` |
| Unit videos | `GET /books/{book_id}/units/{unit}/videos` (one video: `GET /videos/{video_id}`) |
| Lesson plan | `GET /courses/{level}/lessons`, `GET /courses/{level}/lessons/{number}` |
| Book page viewer | `GET /books/{book_id}/pages` |
| PDF worksheets of a unit or a book | `GET /books/{book_id}/resources?unit={unit}`, `GET /books/{book_id}/resources` |
| Accounts (superadmin, admin) | `GET/POST /admin/users`, `PATCH/DELETE /admin/users/{id}` |
| Profile | `GET/PATCH /auth/me`, `POST /auth/me/password` |

Example responses (real data, shortened):

```jsonc
// GET /books → list of these
{ "id": "elementary-sb", "level": "elementary", "part": "sb",
  "title": "Headway Elementary Student's Book", "edition": 5, "units_count": 12,
  "answers_available": true, "transcripts_available": true, "resources_count": 0, "tracks_count": 169 }

// GET /books/elementary-sb/units → list of these
{ "number": 1, "title": "Nice to meet you!", "pages": [10, 19], "answer_pages": null,
  "tracks_count": 16, "videos_count": 2 }

// GET /books/elementary-sb/units/1  (no answers here, so it stays small)
{ "book_id": "elementary-sb", "number": 1, "title": "Nice to meet you!", "pages": [10, 19],
  "sections": [
    { "title": "Personal information",
      "exercises": [ { "id": 2374, "number": 2, "page": 11, "track_ids": ["1.4"], "has_answers": true,
                       "has_note": false } ] }
  ],
  "tracks": [ { "id": "1.13", "title": "Where's Maria?", "duration_sec": 66 } ],
  "videos": [ { "id": 42, "unit": 1, "kind": "opener", "title": "Unit 1 opener", "duration_sec": 103 },
              { "id": 35, "unit": 1, "kind": "main", "title": "London", "duration_sec": 528 } ] }

// GET /exercises/2374
{ "id": 2374, "number": 2, "page": 11, "track_ids": ["1.4"], "book_id": "elementary-sb",
  "unit": 1, "section": "Personal information",
  "instruction": "Focus attention on the gapped questions ...",   // Teacher's Book notes
  "answers": [ { "item": "1", "text": "..." }, { "item": null, "text": "free text answer" } ],
  "note": null }                                                  // or "Students' own answers"

// GET /books/elementary-sb/tracks/1.13
{ "id": "1.13", "title": "Where's Maria?", "duration_sec": 66, "book_id": "elementary-sb",
  "unit": 1, "exercise_ids": [], "transcript": "A = Andrew M = Maria ...",
  "stream_url": "https://api.myschool.memortech.uz/media/audio/elementary-sb/1.13.mp3?md5=...&expires=..." }

// GET /books/elementary-sb/units/1/videos → list of these
{ "id": 35, "unit": 1, "kind": "main", "title": "London", "duration_sec": 528,
  "stream_url": "https://api.myschool.memortech.uz/media/video/elementary-sb/unit-01-main.mp4?md5=...&expires=..." }

// GET /courses/elementary/lessons/1   (lessons exist for Beginner to Intermediate)
{ "level": "elementary", "number": 1, "unit": 1, "title": "Nice to meet you!",
  "sb_pages": "9-15", "tb_pages": "17-25", "wb_homework_pages": "6-8",
  "extra": ["Focus: reading and listening", "Presentation topic: London (TB p167-168)"],
  "exercise_ids": [2369, 2370, 2371], "track_ids": ["1.1", "1.2", "1.4"], "video_ids": [35, 42] }
```

Notes:
- `answers[].item` is `"1"`, `"2"`, ... for numbered items and `null` for free text.
- `instruction` is the Teacher's Book note for the exercise: useful as "Teacher's notes".
- Video `kind`: `"opener"` (short unit opener) or `"main"` (the "Watch a video" film); in
  Kids books `"story"`, `"skills"` or `"fluency"`.
- A lesson gives ids only; load the exercises, tracks and videos with the requests above.

**Book pages.** `GET /books/{book_id}/pages` returns every page as a WebP image (about
1600 px wide, 150–300 KB) in PDF order:

```jsonc
{ "book_id": "elementary-sb", "pages": [
  { "index": 1,  "page": null, "width": 1600, "height": 2017, "image_url": "https://api.myschool.memortech.uz/media/pages/elementary-sb/0001.webp?md5=...&expires=..." },
  { "index": 16, "page": 15,   "width": 1600, "height": 2017, "image_url": "...",
    "tracks":    [ { "id": "1.13", "x": 9.0, "y": 53.3, "w": 3.8, "h": 1.4 } ],   // track label box
    "exercises": [ { "id": 2374, "x": 7.4, "y": 54.0 } ] } ] }               // exercise number centre
```

- `index` is the order in the PDF; `page` is the number printed on the page (`null` for
  covers). `page` uses the same numbers as the exercises' `page`.
- An exercise's `page` is the page where its **section starts**; the exercise itself can be
  on the next page, so let the teacher turn the page.
- `image_url` is a signed link like `stream_url` (section 6).
- `tracks`: the track labels printed on the page, each a box in % of the page width
  (`x`, `w`) and height (`y`, `h`) from the top-left corner → put the Play button there.
  `exercises`: the centre of each exercise number in % → put the answer (✓) button there.
  Both are found by OCR in the scanned pages, so some can be missing: keep the list of
  tracks and exercises next to the page. Exercise numbers exist only in books with
  exercises (Beginner to Intermediate Student's Books).

**Resources (PDF worksheets).** `GET /books/{book_id}/resources` lists the printable
worksheets of a Kids Class Book; `?unit=3` gives only those for unit 3:

```jsonc
// GET /books/kids-1-cb/resources?unit=3 → list of these
{ "id": 377, "kind": "writing_portfolio", "title": "Writing portfolio A", "units": [1, 3], "pages_count": 1,
  "file_url": "https://api.myschool.memortech.uz/media/resources/kids-1-cb/writing_portfolio-01.pdf?md5=...&expires=..." }
```

- Ask only when the book's `resources_count` is above 0, and hide the section when the list
  is empty. Unit 0 is valid: send `?unit=0` for it.
- `units: [1, 3]` = for units 1 to 3. `units: null` = for the whole book (play scripts,
  teacher's notes): these come only without `?unit`, so show them on the book page.
- `kind` has 12 values; the table is in `docs/API.md`, section 8b. `teacher_notes` is for the
  teacher only (answer keys): mark it, so nobody opens it on the e-board by mistake.
- Open `file_url` in a new tab (`<a href={file_url} target="_blank" rel="noopener">`): the
  browser shows the PDF and prints it. It is a signed link too (section 6).

## 6. Audio and video

- `stream_url` (also a page's `image_url` and a worksheet's `file_url`) is a **signed https
  link**. It stays the same for the whole clock hour, so the browser can reuse its cached
  copy, and works for at least 2 hours. Put it straight into
  `<audio src>` or `<video src>`. It needs no `Authorization` header: the signature is the
  permission. Seeking works (the server supports HTTP Range requests).
- After 2 hours the link returns `403`. Listen for the media element's `error` event,
  fetch the track or video again for a fresh link, and continue from `currentTime`:

```ts
audio.addEventListener("error", async () => {
  const position = audio.currentTime;
  const track = await api<{ stream_url: string }>(`/books/${bookId}/tracks/${trackId}`);
  audio.src = track.stream_url;
  audio.currentTime = position;
  await audio.play();
}, { once: true });
```

- **E-board performance** (the old demo was slow there): use `preload="none"` for audio
  in lists and `preload="metadata"` for video, and do not create a player for every track
  of a unit at once.

## 7. Account screens (superadmin and admins) and the profile

| Role | Sees | Can create | Can change and delete |
|---|---|---|---|
| `superadmin` | every admin and teacher | admins and teachers | every admin and teacher, also their `role` |
| `admin` | only the teachers they created | teachers | only the teachers they created |

| Request | Body | Result |
|---|---|---|
| `GET /admin/users` | | list of `{ id, username, full_name, role, is_active, created_at, created_by_id, created_by_username }`; superadmin filters `?role=admin`, `?role=teacher`, `?created_by=<admin id>` |
| `POST /admin/users` | `{ "username", "full_name", "password", "role" }` (`role`: `teacher` default, `admin` superadmin only) | `201` + account; `409` if the username is taken; `403` if an admin sends `role: "admin"` |
| `PATCH /admin/users/{id}` | any of `full_name`, `password`, `is_active`, `role` (superadmin only) | changed account |
| `DELETE /admin/users/{id}` | | `204` |
| `PATCH /auth/me` | `{ "full_name" }` | own profile |
| `POST /auth/me/password` | `{ "current_password", "new_password" }` | new token pair (store it); `400` wrong current password |

- An admin gets `404` for accounts they do not manage; nobody edits themselves in
  `/admin/users` (`400`): that is the profile page. `/admin/teachers` still works (old path).

- Username: 3–50 characters, letters, digits, `.`, `_`, `-`. Password: at least 8 characters.
- Blocking (`is_active: false`) logs the teacher out at once. After a password reset their
  current session ends within an hour (the refresh token stops working).
- An admin cannot block or delete their own account (`400`).

## 8. Performance tips

- Content never changes during the day, so cache GET responses on the client (for example
  TanStack Query with a long `staleTime`). Do not keep a `stream_url` longer than about
  1.5 hours.
- Content answers carry `ETag` and `Cache-Control: private, max-age=300`; the browser
  revalidates them by itself and gets a small `304` when nothing changed.
- The unit page needs one request; load answers only when the teacher asks for them.

## 9. Tell the backend developer

- Your frontend's address (local and production) for CORS.
- A wrong or missing answer: send the exercise `id` and what is wrong.
- Any field or endpoint you need changed or added.
