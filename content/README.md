# Question content: operator guide

Every subject lives in `content/subjects/<id>/`, and the commands below take it from raw material to the app.
The commands run from the repository root.

```text
content/subjects/<id>/
  subject.json     titles, topics + syllabus items and keywords, test sizes, prices, verification thresholds
  generators.py    optional: code that generates numerical questions with computed answers
  inbox/           review sheets from `ingest`, waiting for a person
  imports/         accepted question sets (review sheets *.csv, curated *.json)
  media/           figures for imported questions (one PNG per question)
  review.csv       expert sign-off for questions a machine cannot prove (written by `verify`)
  reports/         verification.md, ingest-<batch>.md, changelog.md
```

Setup, once: `pip install -r scripts/qbank/requirements.txt`. For figures stored as EMF/WMF in Word files, install
LibreOffice; the pipeline finds it on its own.

## Question types

| Type | In a paper | In a spreadsheet (`format` column) | How it is marked |
| --- | --- | --- | --- |
| Single choice | options, `Answer: B` | `single` (or leave empty) | automatically |
| Select all that apply | options, `Answer: A, C` (or several highlighted options and "select all" in the question) | `multiple`, answer `A, C` | automatically; right only when exactly the right options are chosen |
| True / false | `True or false: ...` with `Answer: False`, or options True / False | `true_false` | automatically |
| Typed number | no options, `Answer: 12.67`, optional `Tolerance: ±0.01` | `numeric` with `unit`, `tolerance` | automatically, within the tolerance (or the precision of the answer) |
| Short answer / fill in the blank | `The middle value is the ____.` with `Answer: median / the median` | `short`; other accepted wordings in `accepted`, separated by `|` | automatically; case, spacing, punctuation and a leading "the" are ignored |
| Written answer | a question followed by its model answer (as in a Q&A sheet) | `written`; the model answer in `explanation` | by the tutor in Teacher Studio → Written answers to mark; the student's score updates when it is marked |

The analysis report counts each type, so you can see at once what a file contains.

## Adding a question set you already have

A professor's paper, a question bank, a spreadsheet: bring it in with `ingest`. It reads the file, analyses every
question, and writes a review sheet. Nothing enters the bank until you accept the sheet.

```bash
python scripts/qbank/pipeline.py ingest intro-electrical-engineering "LQ-3.docx" --batch lq3
```

| Option | Use |
| --- | --- |
| `--batch NAME` | Name for this set (default: from the file name). Question ids become `<prefix>-<batch>-001`, ... |
| `--topic t6` | Put every question in one topic (an id or a title) |
| `--create-topics` | Make new topics from the file's headings (for a new subject) |
| `--dry-run` | Analyse and print the summary; change nothing. Add `--out DIR` to write the sheet and report there |
| `--replace` | Analyse a batch that is still in the inbox again |

### What the reader understands

| | |
| --- | --- |
| Files | Word (.docx), PDF, Excel (.xlsx), CSV, JSON, plain text / Markdown. Save a .doc as .docx first |
| Numbering | `1.`, `Q1.`, `Question 1:`, and Word's automatic numbering (numbers = questions, letters = options) |
| Options | `(A)`, `[A]`, `A.`, `a)`, one per line or several on one line |
| Answers | an `Answer: B` line, an answer key at the end (`1. B  2. D`), an answer-key table, a highlighted, starred or bold option, an answer column |
| Typed numeric answers | a question without options and `Answer: 2.876 V`, with `Tolerance: ±0.3` and/or `Acceptable answer: 2.576 to 3.176` |
| Solutions | `Solution:` / `Explanation:`, or text after the answer on the `Answer:` line |
| Q&A sheets | a question followed by its written answer, with or without an `Answer` line; a worked calculation under a "find ..." question is its solution, and its final value the answer |
| Topics | headings such as `Unit 3: AC Circuits` or `Section B - Machines`, or a topic column |
| Figures | pictures in Word files, matched by `Fig. N` captions; equations stored as pictures are kept as a picture and flagged |

Spreadsheets need a header row: `question`, option columns (`A`, `B`, ... or `option a`, ...), and optionally
`answer` (a letter, the option's text, or a number), `explanation`, `topic`, `media`, `tolerance`.

### What the analysis checks

| Check | Result |
| --- | --- |
| Structure | 2 to 6 distinct, non-empty options; exactly one answer; question text present |
| Answer | where it came from; **sources that disagree** (e.g. the highlight says A, the answer line says B) |
| Arithmetic | the numbers in a worked solution are re-computed; the marked answer must appear in it |
| Typed answers | value present; tolerance and acceptable range agree; tolerance not wider than 20% of the answer |
| Physical laws | efficiency above 100%, power factor outside 0 to 1, negative capacitance, ... (an error) |
| Realistic values | values outside a realistic range for what they describe: a 2,300 V household supply, a 4 F capacitor (a warning) |
| Topic | the best topic, with a confidence, from similar questions in the bank (60%), the topic's syllabus (30%) and the file's headings (10%). Below 0.50, or less than 0.15 ahead of the runner-up, a person confirms |
| Novelty | already in the bank; repeated in the file; same question text with other options; very similar wording; or the same question type as an existing one with new values (fine, but adds little) |
| Subject | questions that do not look like this subject at all (unknown vocabulary, nothing similar) are skipped |
| Kind and level | numerical or conceptual; recall, understanding, application or analysis (an estimate) |

Physical rules are in `scripts/qbank/plausibility.json`. A subject can add or override rules under
`"plausibility"` in its `subject.json`.

### The review sheet

`inbox/<batch>.csv` opens in Excel. One row per question:

| Column | |
| --- | --- |
| `status` | `ready`: goes in on accept · `fix`: something to look at · `duplicate` / `skip`: dropped on accept |
| `topic`, `topic_title`, `confidence` | the suggested topic; change `topic` to any topic id |
| `format`, `kind`, `level` | `mcq` or `numeric`; numerical or conceptual; the estimated level |
| `question`, `option_a` ... `option_f` | the text, editable |
| `answer`, `unit`, `tolerance` | the option letter (several letters for select-all), the value, unit and ± tolerance of a typed number, or the main wording of a short answer |
| `accepted` | short answers: the other accepted wordings, separated by `|` |
| `explanation` | the worked solution students see after a wrong answer |
| `media` | the figure, relative to `media/` |
| `flags` | ERROR / WARNING / NOTE: what the analysis found |
| `source_ref` | where it is in the original file (`Q12`, `row 5`) |

The report `reports/ingest-<batch>.md` summarises the batch: counts, problems, what it adds to each topic, and a
line per question.

Work through the rows: fix what the flags say, set the status, save. Then:

```bash
python scripts/qbank/pipeline.py accept intro-electrical-engineering lq3
```

`accept` re-checks every `ready` row (your edits may have changed anything) and refuses, changing nothing, if a
ready row still has an error. Ready rows move to `imports/lq3.csv`; `duplicate`/`skip` rows are dropped; rows
still marked `fix` stay in the inbox for later. To throw a batch away: `pipeline.py discard <subject> <batch>`.

## Publishing

```bash
python scripts/qbank/pipeline.py verify intro-electrical-engineering   # every check; writes reports/verification.md
python scripts/qbank/pipeline.py build intro-electrical-engineering    # verify, then export to the app
```

`build` writes `src/lib/data/courses/<id>.json`, which the app reads, and copies imported figures to
`public/content/<id>/`. A subject marked `"published"` is exported only when every check passes. Each export that
changes the questions adds a line to `reports/changelog.md`; bump `"version"` in `subject.json` when it does.
Commit the subject, the export and the figures together, and Vercel deploys them.

`python scripts/qbank/pipeline.py status` lists every subject, its last verification and what waits in its inbox.

## Starting a new subject

```bash
python scripts/qbank/pipeline.py new statistics-data-analysis --title "Statistics & Data Analysis" --subject "Statistics"
python scripts/qbank/pipeline.py syllabus statistics-data-analysis "Statistics&DataAnalysis_Syllabus.docx"
```

`syllabus` reads lines such as `Topic 2: Descriptive statistics (mean, median, standard deviation)` or
`Topic 4: Probability: Algebra of events, conditional probability, independence` (and `Subtopics: ...` lines) into
topics t1, t2, ... with their syllabus items and a first draft of keywords. Check the keywords: the coverage check
counts questions by them. Then fill the topics with questions, either or both:

- write generators in `generators.py` (numerical questions with computed answers, plus conceptual questions); see
  the two existing subjects; or
- `ingest` papers and Q&A sheets (`--create-topics` makes topics from a paper's headings when there is no syllabus).

A subject outside electrical engineering can replace the physical rules with its own under `"plausibility"` in
`subject.json` (`"use_defaults": false` plus its own `laws`); Statistics checks that probabilities lie in 0 to 1,
correlations in −1 to 1, R² in 0 to 1, and that variances are not negative.

`build` exports a draft too. The app shows a draft course only to teachers and admins (Teacher Studio, the tests page
and analytics), so it can be checked before students see it. To publish: the tutor approves the conceptual and
imported questions in `review.csv`, `verify` passes (at least 100 questions per topic), set `"status": "published"`,
check the prices in `subject.json`, then `build`, commit and deploy.

## Checks in `verify`

| Check | Level |
| --- | --- |
| Reproducible: generating twice gives the identical bank | error |
| Structure: question, one correct answer, distinct options (4 generated, 2 to 6 imported); generated questions have a solution | error |
| Answer matches solution; the solution's arithmetic is re-computed | error |
| Physically possible: no physical law broken | error |
| Realistic values | warning |
| Imported questions carry a worked solution | warning |
| No duplicate questions | error |
| Every figure exists | error |
| Generated numerical questions have re-computed variants | warning |
| Topic size: at least 100 questions per topic | error |
| Variety: at least 4 question types per topic, none above 35% | warning |
| Syllabus coverage: every syllabus item has at least 2 questions | warning |
| Fresh retakes: a topic holds at least twice the Part Test size | error |
| No question rejected by the expert remains; expert sign-off complete | error (sign-off: warning where the subject says so) |

## Tests

```bash
python -m unittest discover -s scripts/qbank/tests -v
```

They include a planted-errors paper (`scripts/qbank/tests/fixtures/planted.txt`) that walks through ingest, review,
accept, verify and build on a throw-away subject.
