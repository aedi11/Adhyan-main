# Content pipeline: status and remaining work (handover)

Goal: make "start a new subject → bring in or generate questions → verify → check coverage → publish"
a repeatable, tool-driven pipeline, and document it for the professor.

Read `AGENTS.md` first (this Next.js version differs from older ones). Live site: adhyaan.ai,
deployed by Vercel from `main`. Real Razorpay payments are live, so test before pushing.
The operator guide is `content/README.md`.

## 1. Where things stand

### Done (in the working tree, not yet committed)

| Part | Files | State |
| --- | --- | --- |
| Subject pack | `content/subjects/intro-electrical-engineering/` | Manifest, generators, `imports/ell100-lecture-quiz-1.json` (the 66 Lecture Quiz-I questions, moved out of `ell100.ts` with their topics and figures) |
| Pipeline CLI | `scripts/qbank/pipeline.py` | `new`, `ingest`, `accept`, `discard`, `verify`, `build`, `status` |
| Readers | `scripts/qbank/sources.py` | Word (numbering, highlight, bold, Symbol font, sub/superscripts, equations, figures with `Fig. N` captions, answer-key tables), PDF, Excel, CSV, JSON, text. MCQ and typed numeric answers with tolerance / acceptable range |
| Analysis | `scripts/qbank/analyse.py` | Structure, answer sources, arithmetic, physical plausibility, topic placement with confidence, duplicates and question types, off-subject detection, kind and level; review sheet and report |
| Shared checks | `scripts/qbank/checks.py`, `plausibility.py`, `plausibility.json` | Used by both `ingest` and `verify` |
| App | `src/lib/data/ell1000.ts` | Reads the build output `src/lib/data/courses/intro-electrical-engineering.json`. `ell1000-bank.json`, `ell100.ts`, `extract-ell100.mjs` and `export_app.py` are deleted |
| Typed numeric answers | `src/lib/domain/{types,transform,grading}.ts`, `store.ts` | A question with no options and `answer: {value, unit, tolerance}` renders as a typed answer, is graded within ± tolerance (or the key's precision), and shows "2.876 V (±0.3 accepted)" |
| Tests | `scripts/qbank/tests/` | 26 unit and flow tests, including a planted-errors paper and a paper with every question type |
| Question types (3 December) | `sources.py`, `analyse.py`, `checks.py`; app `types/transform/grading.ts`, `exam-player.tsx` | Six types end to end: single choice, select all that apply, true/false, typed number, short answer with accepted wordings, and written answers marked by the tutor. Q&A sheets (question + written answer) are read as such |
| Tutor marking | `tests.ts` (`listPendingAnswers`, `markWrittenAnswer`), `repo.ts` (`listPendingReviews`), `/teacher/marking`, `teacher-actions.ts` | Written answers wait as "pending"; the tutor marks them with a comment and the score updates; results show "awaiting your tutor" |
| More than one course (3 December) | `src/lib/data/courses/index.ts`, `tests.ts`, `store.ts`, analytics, checkout, account, admin, teacher pages | Every built course is loaded from the registry; offers come from each manifest; topic titles are per course; drafts are visible only to teachers and admins |
| Syllabus import | `scripts/qbank/syllabus.py`, `pipeline.py syllabus` | A syllabus file becomes topics, syllabus items and draft keywords |
| Statistics & Data Analysis | `content/subjects/statistics-data-analysis/` | Draft: 11 topics from the syllabus, 1,100 generated questions (computed answers, worked solutions, 5 value sets each) and the 10 sample questions (9 written, 1 typed number). Every machine check passes; 206 questions await the tutor's sign-off |

Checks run on 30 November 2026:

- `verify intro-electrical-engineering`: PASS. 2,166 questions; arithmetic re-computed for 7,781 of 9,669
  numerical versions with 0 mismatches. The earlier 54 "mismatches" were equations (`7+5 = 11+x`), now skipped.
  Warnings: 95 questions use unrealistic values (2 to 18 F capacitors), 66 imported questions have no worked
  solution, 546 questions await expert sign-off.
- The served bank is unchanged: before/after snapshot of every topic, every question object and three rendered
  variants per question (6,498) are identical. Only the position of 50 legacy questions in the flat list moved,
  which nothing depends on for this course.
- `npx tsc --noEmit` passes; `scripts/check-variants.ts`: 25,992 variants, 0 bad.
- Topic placement, measured on the 66 Lecture Quiz-I questions (topics assigned by a person, bank without them):
  first guess right 72%; confidently wrong 6% (3 questions, all arguable); the rest flagged for a person.
  On an outside 50-question PDF: 44 of 50 placed inside the right section.

### Inbox (analysed, not accepted)

| Batch | Source | Result |
| --- | --- | --- |
| `lq3` | `LQ-3_R1.docx` | 100 questions (50 MCQ, 50 typed answers), 44 figures. 61 ready, 39 to fix: 31 topics to confirm, 6 options that are equation pictures, 2 answer-source clashes, a duplicated option, an answer outside its own range (Q54: 900 vs 597 to 603), a tolerance/range typo (Q78) |
| `lq2seta` | `SET-A.docx` | Blank paper: 89 of 100 without answers, 11 written-answer questions |

Re-ingesting `ELL100 LQ-1` (dry run) finds 65 of its 73 questions already in the bank, and 4 valid MCQs
(Q35, Q51, Q59, Q60) that the original extraction had left out.

## 2. Remaining work

### 2.1 Review the inbox (people, not code)

Fill in `inbox/lq3.csv` and `inbox/lq2seta.csv` (SET-A needs its answer key), then `accept`, `verify`, `build`.
Bump the subject's `version` when the questions change.

### 2.2 Publish Statistics & Data Analysis (people)

The tutor reviews and approves the 206 conceptual and imported questions in its `review.csv`, and the prices in its
`subject.json` are decided (they are the template's: ₹1,500 / ₹99 / ₹1,900 / ₹2,999, set for 21 topics, not 11).
Then set `"status": "published"`, `build`, commit and deploy.

### 2.2a Still single-course in places

- The dashboard and `next-path.ts` (the "Try for free" link) still open the Electrical Engineering course; with two
  published courses they need a course choice.
- Teacher Studio's "Upload questions" box is the old demo upload (Word only, single choice, kept in memory, never
  used in tests). Replace it with the pipeline (upload → analysis → review in the browser → accept), or remove it.

### 2.3 App-side content check (medium)

Generalise `scripts/check-variants.ts` into `scripts/verify-content.ts` for every course: variants grade correctly,
typed answers accept the key and reject key ± 2 × tolerance, and simulated Full/Part Test papers have the right size and
topic mix. Run it with `node` and `jiti` (already installed); no new dependency is needed.

### 2.4 Ship

Commit on a branch, open a pull request, merge. After Vercel deploys, check on adhyaan.ai: log in, start a Part Test,
submit, open Teacher Studio → a topic → Preview variants.

## 3. How the pipeline works

| Stage | Command | Output |
| --- | --- | --- |
| Create | `pipeline.py new <id> --title … --subject …` | `content/subjects/<id>/` as a draft |
| Bring in questions | `pipeline.py ingest <id> <file>` | `inbox/<batch>.csv` (review sheet), `reports/ingest-<batch>.md`, figures in `media/<batch>/` |
| Review | a person edits the sheet: status, topic, answers, fixes | |
| Accept | `pipeline.py accept <id> <batch>` | ready rows → `imports/<batch>.csv`; refuses if a ready row has an error |
| Author | `subject.json`, `generators.py` | topics, syllabus items, generated questions |
| Verify | `pipeline.py verify <id>` | `reports/verification.md`, `review.csv`, PASS/FAIL |
| Expert review | professor fills `status` in `review.csv` (approved / rejected) | sign-off kept only while the question is unchanged |
| Publish | `status: "published"`, `pipeline.py build <id>` | `src/lib/data/courses/<id>.json`, `public/content/<id>/`, `reports/changelog.md` |

The checks in `ingest` and `verify` are listed in `content/README.md`.

## 4. Professor-facing document

Doc: "Adhyan — Content & Feedback Pipeline", https://claude.ai/artifact/7FMEtk1tVkXrVLUAPDC1Ha

Written: Feedback given to students; How the system helps students improve; Collecting student
feedback and concerns; Using feedback for the next version.

Still to write (placeholders are in the doc): At a glance (pipeline diagram); Starting a new
subject; How questions and answers are generated; Verification pipeline; Topic coverage;
Status (live vs proposed). Sections 1 and 3 above and `content/README.md` are the source material.
Be explicit about what is live and what is proposed: the student-feedback channels and the
feedback-to-new-version process are proposals.

Facts for the "generated" section: numerical answers are computed in code from random values
(never typed in); conceptual questions are curated from the syllabus textbooks; each numerical
question carries 5 re-computed alternate versions; at test time each student gets a different
question set per topic, a random version, one of three formats (single choice, true/false,
numeric entry) and shuffled options; grading is on the server. AI does not decide any answer.
