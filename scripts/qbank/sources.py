"""
Readers: turn a question file into raw questions.

Supported: Word (.docx), PDF (.pdf), CSV (.csv), Excel (.xlsx), JSON (.json),
plain text (.txt, .md). Every reader produces the same RawQuestion shape, so
the analysis never cares where a question came from.

What the readers understand
  numbering    "1.", "Q1.", "Question 1:", and Word's automatic numbering
               (decimal = question, letters = options)
  options      "(A)", "[A]", "A.", "a)" -- one per line or several on one line
  answers      "Answer: B" lines, an answer key at the end ("1. B"), answer-key
               tables, highlighted / bold / starred options, an answer column
  solutions    "Solution:", or text after the answer on the "Answer:" line
  topics       headings such as "Topic 3: Network Theorems" or "Section B: AC
               Circuits", or a topic column
  figures      pictures in a Word file (with "Fig. N" captions), equation
               images (kept as figures, and flagged)

Nothing here decides whether a question is right; that is the analysis.
"""
import csv
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

LETTERS = "ABCDEFGH"


@dataclass
class RawQuestion:
    ref: str                                     # where it came from: "Q12", "row 5"
    number: int | None = None
    prompt: str = ""
    options: list = field(default_factory=list)
    answer: int | None = None                    # index into options, after reconciling signals
    answers: list = field(default_factory=list)  # select-all questions: every correct index
    signals: dict = field(default_factory=dict)  # answer source -> index, or a tuple of indexes
    answer_text: str = ""                        # an answer given as text ("Answer: 10 Ω")
    accepted: list = field(default_factory=list) # short answers: every accepted wording
    answer_value: float | None = None            # numeric-entry questions (no options)
    answer_unit: str = ""
    tolerance: float | None = None               # absolute; None = graded to the key's precision
    tolerance_text: str = ""
    answer_range: tuple | None = None            # "Acceptable answer: 2.5 to 3.1"
    value_from: str = ""                         # where a numeric answer was read from
    explanation: str = ""
    topic_label: str = ""                        # heading in force when the question appeared
    images: list = field(default_factory=list)   # source image keys (Word only)
    equations: int = 0                           # equation objects embedded in the text
    issues: list = field(default_factory=list)   # problems found while reading
    # Carried over from structured sources (CSV / JSON)
    qid: str = ""
    status: str = ""
    topic: str = ""
    media: str = ""
    kind: str = ""
    fmt: str = ""                                # question type given by a structured source
    pending: list = field(default_factory=list)  # text after an option-less question: its stem or its answer


@dataclass
class Line:
    text: str
    kind: str = ""            # "question" | "option" from Word numbering
    highlighted: str = ""
    bold: str = ""
    images: list = field(default_factory=list)
    equations: int = 0
    heading: bool = False
    in_table: bool = False
    key_pairs: list = field(default_factory=list)


# ───────────────────────── The line-based question parser ─────────────────────────

QSTART = re.compile(
    r"^\s*(?:(?P<q>Q(?:uestion)?)\s*\.?\s*(?P<qn>\d{1,3})\s*[\.\):\-–]?|(?P<n>\d{1,3})\s*(?:\.(?!\d)|\)))\s*(?P<rest>.*)$",
    re.I)
OPT_START = re.compile(r"^\s*(?:(?P<b>\[\s*[A-Ha-h]\s*\])|(?P<p>\(\s*[A-Ha-h]\s*\))|(?P<d>[A-H]\.(?=\s))|(?P<r>[A-Ha-h]\)(?=\s)))")
INLINE = {
    "b": re.compile(r"\[\s*([A-Ha-h])\s*\]"),
    "p": re.compile(r"\(\s*([A-Ha-h])\s*\)"),
    "d": re.compile(r"(?:(?<=\s)|^)([A-H])\.(?=\s)"),
    "r": re.compile(r"(?:(?<=\s)|^)([A-Ha-h])\)(?=\s)"),
}
ANSWER = re.compile(
    r"^\s*(?:correct\s+)?(?:ans(?:wer)?|key|right\s+option|correct\s+option)\s*(?:is)?\s*[:\-–—=.]?\s*"
    r"[\(\[]?\s*(?P<l>[A-Ha-h])\s*[\)\]]?(?=[\s.,:;)\]]|$)(?P<rest>.*)$", re.I)
ANSWER_TEXT = re.compile(r"^\s*(?:correct\s+)?ans(?:wer)?\s*[:\-–—=]\s*(?P<t>.+)$", re.I)
MULTI_ANSWER = re.compile(
    r"^\s*(?:correct\s+)?(?:ans(?:wer)?s?|correct\s+options?|keys?)\s*(?:are|is)?\s*[:\-–—=.]?\s*"
    r"(?P<ls>[\(\[]?[A-Ha-h][\)\]]?(?:\s*(?:,|and|&|/|;|\+)\s*[\(\[]?[A-Ha-h][\)\]]?)+)\s*\.?\s*$", re.I)
SELECT_ALL = re.compile(r"\b(?:select|choose|tick|mark)\s+all\b|\ball\s+(?:that|which)\s+apply\b|"
                        r"\bmore\s+than\s+one\b|\bwhich\s+of\s+the\s+following\s+are\b|\bone\s+or\s+more\b", re.I)
BLANK = re.compile(r"_{3,}|…{2,}|\.{5,}")
TRUE_FALSE = re.compile(r"^\s*(?:state\s+)?(?:whether\s+)?(?:true\s+or\s+false|t\s*/\s*f)\b", re.I)


def is_true_false(options):
    return len(options) == 2 and {o.strip().strip(".").lower() for o in options} in ({"true", "false"}, {"t", "f"})


def split_accepted(text):
    """'median / the median | middle value' -> ['median', 'the median', 'middle value']"""
    parts = re.split(r"\s*\|\s*|\s+/\s+|\s*;\s*|\s+or\s+", text.strip().rstrip("."))
    return list(dict.fromkeys(p.strip() for p in parts if p.strip()))


def short_answer(text):
    """An answer short enough to be typed and matched (a word or a phrase, not a sentence)."""
    t = text.strip().rstrip(".")
    return 0 < len(t.split()) <= 6 and not re.search(r"[.!?]\s", t)
KEY_HEAD = re.compile(r"^\s*(?:answer\s*key|answers|answer\s*sheet|key\s+to\s+answers?|solutions?\s*key)\b\s*[:\-–—]?\s*(?P<rest>.*)$", re.I)
TOLERANCE = re.compile(r"^\s*(?:tolerance|tol\.?)\s*[:\-–=]?\s*±?\s*(?P<v>\d+(?:\.\d+)?)\s*(?P<pct>%)?", re.I)
NO_TOLERANCE = re.compile(r"^\s*(?:no|zero|nil)\s+tolerance\b", re.I)
ACCEPT_RANGE = re.compile(r"^\s*acceptable\s+(?:answers?|range|values?)\s*[:\-–=]?\s*(?P<lo>-?\d+(?:\.\d+)?)\s*(?:to|–|—|-)\s*(?P<hi>-?\d+(?:\.\d+)?)", re.I)
NUMERIC_ANSWER = re.compile(r"^\s*(?P<v>[-−]?\s?\d+(?:\.\d+)?)\s*(?P<unit>[^\d\s(][^()]*?)?\s*\.?\s*$")


def _num(s):
    return float(s.replace("−", "-").replace(" ", ""))
KEY_PAIR = re.compile(r"(?<!\d)(\d{1,3})\s*[\.\):\-–]?\s*[\(\[]?\s*([A-Ha-h])\s*[\)\]]?(?![A-Za-z])")
EXPLAIN = re.compile(r"^\s*(?:solution|explanation|sol|reason|hint|working)\s*[:\-–—.]\s*(?P<t>.*)$", re.I)
ANSWER_LABEL = re.compile(r"^\s*(?:model\s+)?(?:ans(?:wer)?s?|solution|explanation|sol)\s*[:\-–—.]?\s*$", re.I)
SOLUTION_CHAIN = re.compile(r"=\s*[\(\[]?\s*-?\d+(?:\.\d+)?\s*[+\-*/×÷^]\s*[\(\[]?\s*-?\d.*=\s*-?\d")
ASKS_VALUE = re.compile(r"\b(?:find|calculate|compute|determine|evaluate|estimate|what is the value|how many|how much)\b", re.I)
FINAL_VALUE = re.compile(r"(?:\bis|=|equals|≈)\s*(?P<v>-?\d+(?:\.\d+)?)\s*(?P<unit>[^\s\d,;:.]*)\s*\.?\s*$", re.I)
BARE_HEADING = re.compile(r"^\s*(?:topic|unit|chapter|section|module|part)\s*(?:\d{1,3}|[IVX]{1,4})\s*$", re.I)
HEADING = re.compile(r"^\s*(?:topic|unit|chapter|section|module|part)\b\s*(?:[\dIVX]{1,4}|[A-Z])?\s*[:\-–—.·]\s*(?P<label>.*)$", re.I)
HEADING_IN = re.compile(r"\b(?:topic|unit|chapter|module)\s*\d+\s*[:\-–—]\s*(?P<label>[^·|]+?)\s*$", re.I)
FIGCAP = re.compile(r"^\s*Fig(?:ure)?\.?\s*(\d+)\b", re.I)
FIGREF = re.compile(r"\bFig(?:ure)?\.?\s*(\d+)", re.I)
MENTIONS_FIG = re.compile(r"\b(?:fig(?:ure)?\.?|shown\s+(?:below|above|in)|given\s+below|following\s+(?:circuit|figure|network)|circuit\s+(?:shown|given|below))", re.I)
STAR = re.compile(r"^\s*(?:\*+|✓|✔)\s*|\s*(?:\*+|✓|✔|\((?:correct|ans(?:wer)?)\))\s*$", re.I)


def _plain_math(s):
    """Word equations use mathematical italic letters (U+1D400 block); make them plain."""
    return "".join(unicodedata.normalize("NFKC", c) if 0x1D400 <= ord(c) <= 0x1D7FF else c for c in s)


def _clean(s):
    s = _plain_math(s).replace("\xa0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r" *\n *", "\n", s).strip()


def _split_inline(text, expected):
    """Split '[A] x [B] y' into option texts. Returns [(letter_index, text)]."""
    m = OPT_START.match(text)
    if not m:
        return []
    style = next(k for k in "bpdr" if m.group(k))
    marks = [(mm.start(), mm.end(), LETTERS.index(mm.group(1).upper())) for mm in INLINE[style].finditer(text)]
    if not marks or marks[0][0] != m.start(style):
        return []
    # keep only consecutive letters starting at the first marker (so "Both (a) and (b)" stays intact)
    keep = [marks[0]]
    for mk in marks[1:]:
        if mk[2] == keep[-1][2] + 1:
            keep.append(mk)
    if keep[0][2] != expected:
        return []
    out = []
    for i, (s, e, idx) in enumerate(keep):
        end = keep[i + 1][0] if i + 1 < len(keep) else len(text)
        out.append((idx, text[e:end]))
    return out


def _is_caption(ln):
    t = _clean(ln.text)
    return bool(t) and bool(FIGCAP.match(t)) and len(t) < 40 and not ln.kind


def _picture_next_to(lines, i, step):
    """The picture in the first non-blank paragraph above (step -1) or below (+1) line i, if that paragraph is only a picture."""
    j = i + step
    while 0 <= j < len(lines):
        ln = lines[j]
        if _clean(ln.text):
            return None
        if ln.images:
            return ln.images[-1] if step < 0 else ln.images[0]
        j += step
    return None


def _caption_side(lines):
    """Does this document put figure captions below their pictures (the usual) or above them?"""
    below = above = 0
    for i, ln in enumerate(lines):
        if _is_caption(ln):
            up, down = _picture_next_to(lines, i, -1), _picture_next_to(lines, i, 1)
            below += bool(up and not down)
            above += bool(down and not up)
    return "above" if above > below else "below"


def parse_lines(lines):
    """
    The state machine shared by Word, PDF and text files.
    Returns (questions, preamble_lines, key_found).
    """
    qs, preamble = [], []
    cur = None
    in_key = False
    key = {}
    label = ""
    in_expl = False
    images_since_caption = []
    figures = {}            # figure number -> image key
    last_num = 0
    side = _caption_side(lines)

    def finish():
        nonlocal cur
        if cur is not None:
            qs.append(cur)
        cur = None

    def stem(q):
        """Text held after an option-less question turned out to be part of the question itself."""
        for t in q.pending:
            q.prompt = (q.prompt + ("\n" if re.match(r"^\(?[ivx]+[\).]", t) else " ") + t).strip()
        q.pending = []

    for idx, ln in enumerate(lines):
        text = _clean(ln.text)
        for a, b in ln.key_pairs:
            key[a] = b
        if ln.key_pairs:
            continue
        if not text and not ln.images:
            continue

        # Answer key block at the end of a paper
        hk = KEY_HEAD.match(text) if text else None
        if hk and not QSTART.match(text) and (not hk.group("rest") or KEY_PAIR.search(hk.group("rest"))):
            finish()
            in_key = True
            for a, b in KEY_PAIR.findall(hk.group("rest") or ""):
                key[int(a)] = b
            continue
        if in_key:
            pairs = KEY_PAIR.findall(text)
            if pairs and len(re.sub(r"[\d\s\.\):\-–\(\)\[\],;A-Ha-h]", "", text)) < 4:
                for a, b in pairs:
                    key[int(a)] = b
                continue
            qm = QSTART.match(text)
            if not (qm and qm.group("q")) and ln.kind != "question":
                continue                      # headers / blank answer tables after the key heading
            in_key = False

        # Figure captions: "Fig. 3" names the picture beside it (below it in most papers, above in some)
        if _is_caption(ln):
            n = int(FIGCAP.match(text).group(1))
            up, down = _picture_next_to(lines, idx, -1), _picture_next_to(lines, idx, 1)
            pick = ln.images[-1] if ln.images else (down or up) if side == "above" else (up or down)
            pick = pick or (images_since_caption[-1] if images_since_caption else None)
            if pick and pick not in figures.setdefault(n, []):
                figures[n].append(pick)                 # "Fig. 72 (a)", "Fig. 72 (b)": one number, two pictures
            images_since_caption = []
            continue

        # Topic / section headings between questions ("Topic 2" on its own line is always a heading)
        if text and not ln.kind and BARE_HEADING.match(text):
            label = text.strip()
            finish()
            continue
        between = cur is None or bool(cur.options)
        if text and between and not ln.kind and len(text) < 100:
            hm = HEADING.match(text) or HEADING_IN.search(text)
            style_heading = ln.heading and cur is not None and len(text) <= 60
            if (hm and not text.endswith("?")) or style_heading:
                lab = (hm.group("label") if hm else text).strip(" :-–—.")
                if lab and not OPT_START.match(text):
                    label = lab
                    finish()
                    continue

        # New question?
        qm = QSTART.match(text) if text else None
        is_q = ln.kind == "question"
        if not is_q and qm and not ln.kind:
            n = int(qm.group("qn") or qm.group("n"))
            sequential = n == last_num + 1 or (n == 1 and (cur is None or cur.options))
            if qm.group("q") or sequential:
                # a bare "2." inside an unfinished question (no options yet) is not a new question
                if qm.group("q") or cur is None or cur.options or n == last_num + 1:
                    is_q = True
        if is_q:
            finish()
            if ln.kind == "question":
                last_num += 1
                n = last_num
                body = text
            else:
                n = int(qm.group("qn") or qm.group("n"))
                last_num = n
                body = qm.group("rest") or ""
            cur = RawQuestion(ref=f"Q{n}", number=n, prompt=body, topic_label=label)
            in_expl = False
            if ln.images:
                cur.images += ln.images
                images_since_caption += ln.images
            cur.equations += ln.equations
            continue

        if cur is None:
            if text:
                preamble.append(text)
            images_since_caption += ln.images
            continue

        cur.images += ln.images
        images_since_caption += ln.images
        cur.equations += ln.equations

        # "Answer" / "Solution" on a line of its own: what follows is the answer
        if text and not ln.kind and ANSWER_LABEL.match(text):
            stem(cur)
            in_expl = True
            continue

        # Numeric-entry questions: tolerance / acceptable-range lines
        if text and not ln.kind:
            tm = TOLERANCE.match(text)
            if tm:
                stem(cur)
                v = float(tm.group("v"))
                if tm.group("pct") and cur.answer_value is not None:
                    v = abs(cur.answer_value) * v / 100
                cur.tolerance = v
                cur.tolerance_text = text
                continue
            if NO_TOLERANCE.match(text):
                stem(cur)
                cur.tolerance = None
                cur.tolerance_text = text
                continue
            ar = ACCEPT_RANGE.match(text)
            if ar:
                stem(cur)
                cur.answer_range = tuple(sorted((float(ar.group("lo")), float(ar.group("hi")))))
                cur.tolerance_text = (cur.tolerance_text + " " + text).strip()
                continue

        # Answer line
        mm = MULTI_ANSWER.match(text) if text and cur.options else None
        if mm and not ln.kind:                           # "Answer: A, C" -- a select-all question
            stem(cur)
            picks = sorted({LETTERS.index(x.upper()) for x in re.findall(r"\b([A-Ha-h])\b", mm.group("ls"))})
            cur.signals["answer line"] = tuple(picks) if len(picks) > 1 else picks[0]
            in_expl = True
            continue
        am = ANSWER.match(text) if text else None
        if am and not ln.kind:
            stem(cur)
            idx = LETTERS.index(am.group("l").upper())
            cur.signals["answer line"] = idx
            rest = am.group("rest").strip(" .:-–—")
            if rest:
                cur.explanation = (cur.explanation + " " + rest).strip()
            in_expl = True
            continue
        at = ANSWER_TEXT.match(text) if text else None
        if at and not ln.kind:
            stem(cur)
            given = at.group("t").strip()
            nm = NUMERIC_ANSWER.match(given) if not cur.options else None
            if nm:
                cur.answer_value = _num(nm.group("v"))
                cur.answer_unit = (nm.group("unit") or "").strip(" .")
                cur.value_from = "answer line"
                in_expl = False
            else:
                cur.answer_text = given
                if not cur.options and short_answer(given):
                    cur.accepted = split_accepted(given)     # a word or phrase: typed and matched
                elif not cur.options:                        # a written answer: the tutor's model answer
                    cur.explanation = (cur.explanation + " " + given).strip()
                in_expl = True
            continue
        em = EXPLAIN.match(text) if text else None
        if em and not ln.kind:
            stem(cur)
            cur.explanation = (cur.explanation + " " + em.group("t")).strip()
            in_expl = True
            continue

        # A worked calculation under an option-less question ("Mean = (5 + 7 + 9) / 3 = 7") starts its solution
        if (text and not ln.kind and not cur.options and not in_expl and SOLUTION_CHAIN.search(text)
                and not OPT_START.match(text) and ASKS_VALUE.search(" ".join([cur.prompt] + cur.pending))):
            stem(cur)
            cur.explanation = (cur.explanation + " " + text).strip()
            in_expl = True
            continue

        # Options
        expected = len(cur.options)
        parts = []
        if ln.kind == "option":
            parts = [(expected, text)]
        elif text and not in_expl:
            parts = _split_inline(text, expected)
        if parts:
            stem(cur)
            for idx, otext in parts:
                o = otext.strip()
                if STAR.search(o):
                    o = STAR.sub("", o).strip()
                    cur.signals.setdefault("_starred", []).append(idx)
                cur.options.append(o)
            if ln.highlighted.strip():
                hl = _clean(ln.highlighted)
                for idx, otext in parts:
                    ot = _clean(otext)
                    if ot and (hl == ot or (len(parts) == 1 and len(hl) >= 0.5 * len(ot))) or (len(parts) > 1 and ot and hl and hl in ot and len(hl) >= 0.6 * len(ot)):
                        cur.signals.setdefault("_highlight", []).append(idx)
            if ln.bold.strip():
                b = _clean(ln.bold)
                for idx, otext in parts:
                    ot = _clean(otext)
                    if ot and len(b) >= 0.8 * len(ot) and ot in b:
                        cur.signals.setdefault("_bold", []).append(idx)
            continue

        # Continuation text
        if not text:
            continue
        if in_expl:
            cur.explanation = (cur.explanation + " " + text).strip()
        elif not cur.options:
            cur.pending.append(text)             # more of the question, or its written answer: decided below
        elif len(text) < 120 and not ln.in_table:
            cur.options[-1] = (cur.options[-1] + " " + text).strip()
        else:
            cur.issues.append(f"text after the options was ignored: '{text[:60]}'")
    finish()

    # Text held after option-less questions: in a question-and-answer document (almost no options, prose
    # after most questions) it is the written answer; in a question paper it is more of the question.
    with_options = sum(1 for q in qs if q.options)
    open_qs = [q for q in qs if not q.options]
    with_prose = sum(1 for q in open_qs if len(" ".join(q.pending).split()) >= 6 or q.explanation)
    qa_document = bool(qs) and with_options <= 0.2 * len(qs) and with_prose >= 0.5 * max(1, len(open_qs))
    for q in qs:
        if q.pending and qa_document and not q.options:
            q.explanation = (" ".join(q.pending) + " " + q.explanation).strip()
            q.pending = []
        else:
            stem(q)
        if not q.options and q.answer_value is None and q.explanation and ASKS_VALUE.search(q.prompt):
            fm = FINAL_VALUE.search(q.explanation.strip())       # "... Thus, the variance is 12.67"
            if fm:
                q.answer_value, q.answer_unit = float(fm.group("v")), fm.group("unit")
                q.value_from = "end of the worked solution"

    # Reconcile answers, figures, and key entries. A captioned picture belongs to the question that refers
    # to it ("shown in Fig. 77"), wherever it sits in the file.
    caption_of = {img: n for n, imgs in figures.items() for img in imgs}
    referenced = {int(n) for q in qs for n in FIGREF.findall(q.prompt + " " + " ".join(q.options))}
    for q in qs:
        if q.number in key:
            q.signals["answer key"] = LETTERS.index(key[q.number].upper())
        bold = q.signals.pop("_bold", [])
        if len(bold) == 1 and len(q.options) > 1:
            q.signals["bold option"] = bold[0]
        starred = sorted(set(q.signals.pop("_starred", [])))
        if starred:
            q.signals["starred option"] = starred[0] if len(starred) == 1 else tuple(starred)
        settle_range(q)
        marked = sorted(set(q.signals.pop("_highlight", [])))
        if len(marked) == 1:
            q.signals["highlighted option"] = marked[0]
        elif 1 < len(marked) < len(q.options) and SELECT_ALL.search(q.prompt):
            q.signals["highlighted option"] = tuple(marked)          # a select-all question
        elif len(marked) > 1 and not q.signals:
            # a highlighted block (every option shaded) says nothing about the answer
            q.issues.append(f"{len(marked)} options are highlighted, so the highlight does not show the answer")
        if not q.options and TRUE_FALSE.search(q.prompt):            # "True or false: ..." with a written answer
            said = (q.answer_text or "").strip().strip(".").lower()
            q.options, q.accepted = ["True", "False"], []
            if said in ("true", "t", "false", "f"):
                q.signals["answer line"] = 0 if said in ("true", "t") else 1
        refs = [int(n) for n in FIGREF.findall(q.prompt + " " + " ".join(q.options))]
        mapped = [img for n in refs for img in figures.get(n, [])]
        own = [i for i in q.images if i not in caption_of or caption_of[i] in refs or caption_of[i] not in referenced]
        q.images = list(dict.fromkeys(mapped + own))
        if mapped:
            continue
        if refs and not q.images:
            q.issues.append(f"refers to Figure {', '.join(map(str, refs))}, but no figure was found")
        elif not q.images and MENTIONS_FIG.search(q.prompt):
            q.issues.append("mentions a figure, but no figure was found")
    return qs, preamble, bool(key)


def settle_range(q):
    """An acceptable range sets the tolerance unless one is stated; the two must agree when both are given."""
    if not q.answer_range or q.answer_value is None:
        return
    lo, hi = q.answer_range
    v = q.answer_value
    if not (lo - 1e-9 <= v <= hi + 1e-9):
        q.issues.append(f"the answer {v:g} lies outside its own acceptable range {lo:g} to {hi:g}")
        return
    from_range = round(max(hi - v, v - lo), 9)
    if q.tolerance is None:
        q.tolerance = from_range
    elif abs(from_range - q.tolerance) > 0.1 * q.tolerance + 1e-9:
        q.issues.append(f"the tolerance ±{q.tolerance:g} and the acceptable range {lo:g} to {hi:g} disagree "
                        "(one of them has a typo); the stated tolerance is used")


# ───────────────────────── Word (.docx) ─────────────────────────

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "v": "urn:schemas-microsoft-com:vml",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
}
W = "{%s}" % NS["w"]
RID = "{%s}" % NS["r"]
# Symbol font: private-use code points F0xx -> Unicode
SYMBOL = {0x41: "Α", 0x42: "Β", 0x43: "Χ", 0x44: "Δ", 0x45: "Ε", 0x46: "Φ", 0x47: "Γ", 0x48: "Η", 0x4C: "Λ", 0x50: "Π",
          0x51: "Θ", 0x52: "Ρ", 0x53: "Σ", 0x57: "Ω", 0x58: "Ξ", 0x59: "Ψ", 0x61: "α", 0x62: "β", 0x63: "χ", 0x64: "δ",
          0x65: "ε", 0x66: "φ", 0x67: "γ", 0x68: "η", 0x69: "ι", 0x6A: "ϕ", 0x6B: "κ", 0x6C: "λ", 0x6D: "µ", 0x6E: "ν",
          0x6F: "ο", 0x70: "π", 0x71: "θ", 0x72: "ρ", 0x73: "σ", 0x74: "τ", 0x75: "υ", 0x77: "ω", 0x78: "ξ", 0x79: "ψ",
          0x7A: "ζ", 0xB0: "°", 0xB1: "±", 0xB4: "×", 0xB8: "÷", 0xA3: "≤", 0xB3: "≥", 0xB9: "≠", 0xBB: "≈", 0xD6: "√",
          0xA5: "∞", 0xAE: "→", 0xDE: "⇒", 0xB6: "∂", 0x2D: "−", 0x3D: "=", 0x2B: "+"}
SUPER = str.maketrans("0123456789-+()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺⁽⁾ⁿ")
SUBSC = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _symbol(ch):
    code = ord(ch)
    if 0xF000 <= code <= 0xF0FF:
        code -= 0xF000
    return SYMBOL.get(code, ch)


def _docx_numbering(z):
    """(numId, ilvl) -> number format ('decimal', 'upperLetter', ...)."""
    try:
        root = ET.fromstring(z.read("word/numbering.xml"))
    except KeyError:
        return {}
    fmts = {}
    for an in root.findall(W + "abstractNum"):
        aid = an.get(W + "abstractNumId")
        for lvl in an.findall(W + "lvl"):
            f = lvl.find(W + "numFmt")
            fmts[(aid, lvl.get(W + "ilvl"))] = f.get(W + "val") if f is not None else ""
    out = {}
    for num in root.findall(W + "num"):
        nid = num.get(W + "numId")
        aid = num.find(W + "abstractNumId").get(W + "val")
        for (a, il), f in fmts.items():
            if a == aid:
                out[(nid, il)] = f
    return out


def _run_text(r, prev):
    """Text of one run, with Symbol font, superscripts and subscripts made readable."""
    rpr = r.find(W + "rPr")
    symbol_font = False
    va = ""
    if rpr is not None:
        f = rpr.find(W + "rFonts")
        if f is not None and "symbol" in (f.get(W + "ascii") or f.get(W + "hAnsi") or "").lower():
            symbol_font = True
        v = rpr.find(W + "vertAlign")
        va = v.get(W + "val") if v is not None else ""
    out = []
    for el in r:
        tag = el.tag.split("}")[1]
        if tag == "t":
            t = el.text or ""
            out.append("".join(_symbol(c) for c in t) if symbol_font else t)
        elif tag == "sym":
            out.append(_symbol(chr(int(el.get(W + "char"), 16))))
        elif tag == "tab":
            out.append(" ")
        elif tag in ("br", "cr"):
            out.append("\n")
    t = "".join(out)
    if not t:
        return ""
    if va == "superscript":
        if t.strip() in ("0", "o", "O") and prev[-1:].isdigit():
            return "°"
        if all(c in "0123456789-+()n " for c in t):
            return t.translate(SUPER)
        return "^" + t
    if va == "subscript":
        if t.isdigit():
            return t.translate(SUBSC)
        return ("_" if prev[-1:].isalnum() else "") + t
    return t


def _is_on(el):
    return el is not None and (el.get(W + "val") or "true").lower() not in ("0", "false", "none")


def _docx_paragraph(p, numfmt, rels):
    text, hl, bold = "", "", ""
    images, equations = [], 0
    for el in p.iter():
        tag = el.tag
        if tag == W + "r":
            t = _run_text(el, text)
            text += t
            rpr = el.find(W + "rPr")
            if rpr is not None and t.strip():
                h = rpr.find(W + "highlight")
                shd = rpr.find(W + "shd")
                if (h is not None and (h.get(W + "val") or "") not in ("", "none")) or \
                        (shd is not None and (shd.get(W + "fill") or "auto").lower() not in ("auto", "ffffff", "")):
                    hl += t
                if _is_on(rpr.find(W + "b")):
                    bold += t
        elif tag == "{%s}t" % NS["m"]:
            text += el.text or ""
        elif tag == W + "object":
            equations += 1
            for im in el.iter("{%s}imagedata" % NS["v"]):
                rid = im.get(RID + "id")
                if rid in rels:
                    images.append(("equation", rels[rid]))
        elif tag == "{%s}blip" % NS["a"]:
            rid = el.get(RID + "embed")
            if rid in rels:
                images.append(("figure", rels[rid]))
        elif tag == "{%s}imagedata" % NS["v"]:
            pass                                    # handled under w:object, or below for plain w:pict
        elif tag == W + "pict":
            for im in el.iter("{%s}imagedata" % NS["v"]):
                rid = im.get(RID + "id")
                if rid in rels:
                    images.append(("figure", rels[rid]))
    kind = ""
    heading = False
    ppr = p.find(W + "pPr")
    if ppr is not None:
        st = ppr.find(W + "pStyle")
        if st is not None and re.match(r"(heading|title)", st.get(W + "val") or "", re.I):
            heading = True
        np_ = ppr.find(W + "numPr")
        if np_ is not None:
            nid = np_.find(W + "numId")
            il = np_.find(W + "ilvl")
            nid = nid.get(W + "val") if nid is not None else None
            il = il.get(W + "val") if il is not None else "0"
            fmt = numfmt.get((nid, il), "")
            if fmt in ("decimal", "decimalZero"):
                kind = "question"
            elif fmt in ("upperLetter", "lowerLetter"):
                kind = "option"
    return Line(text=text, kind=kind, highlighted=hl, bold=bold, images=[i[1] for i in images],
                equations=sum(1 for i in images if i[0] == "equation") or equations, heading=heading)


def _table_lines(tbl, numfmt, rels):
    lines = []
    for tr in tbl.findall(W + "tr"):
        cells = []
        for tc in tr.findall(W + "tc"):
            cell = [_docx_paragraph(p, numfmt, rels) for p in tc.iter(W + "p")]
            cells.append(cell)
        texts = [_clean(" ".join(l.text for l in c)) for c in cells]
        pairs = []
        for i in range(len(texts) - 1):
            if re.fullmatch(r"\d{1,3}", texts[i]) and re.fullmatch(r"[\(\[]?[A-Ha-h][\)\]]?", texts[i + 1]):
                pairs.append((int(texts[i]), texts[i + 1].strip("()[]")))
        if pairs:
            lines.append(Line(text="", key_pairs=pairs))
            continue
        for c in cells:
            for l in c:
                l.in_table = True
                lines.append(l)
    return lines


def read_lines(path):
    """The text lines of a document, in reading order (for a syllabus)."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        z = zipfile.ZipFile(path)
        root = ET.fromstring(z.read("word/document.xml"))
        numfmt = _docx_numbering(z)
        out = []
        for child in root.find(W + "body"):
            if child.tag == W + "p":
                out.append(_clean(_docx_paragraph(child, numfmt, {}).text))
            elif child.tag == W + "tbl":
                out += [_clean(l.text) for l in _table_lines(child, numfmt, {})]
        return [l for l in out if l]
    if ext == ".pdf":
        from pypdf import PdfReader
        return [l for p in PdfReader(path).pages for l in (p.extract_text() or "").splitlines() if l.strip()]
    if ext in (".txt", ".md"):
        with open(path, encoding="utf-8-sig") as f:
            return [l for l in f.read().splitlines() if l.strip()]
    raise ValueError(f"Unsupported file type '{ext}' for a syllabus. Use .docx, .pdf, .txt or .md.")


def read_docx(path):
    z = zipfile.ZipFile(path)
    root = ET.fromstring(z.read("word/document.xml"))
    numfmt = _docx_numbering(z)
    rels = {}
    try:
        rroot = ET.fromstring(z.read("word/_rels/document.xml.rels"))
        for rel in rroot:
            if rel.get("TargetMode") != "External":
                rels[rel.get("Id")] = "word/" + rel.get("Target").lstrip("/").replace("word/", "")
    except KeyError:
        pass
    lines = []
    for child in root.find(W + "body"):
        if child.tag == W + "p":
            lines.append(_docx_paragraph(child, numfmt, rels))
        elif child.tag == W + "tbl":
            lines += _table_lines(child, numfmt, rels)
    qs, pre, keyed = parse_lines(lines)
    return qs, pre, {"zip": z}


# ───────────────────────── PDF ─────────────────────────

def read_pdf(path):
    from pypdf import PdfReader
    pages = [(p.extract_text() or "").splitlines() for p in PdfReader(path).pages]
    # drop running headers/footers: lines that repeat at the top or bottom of most pages
    edge = {}
    for pl in pages:
        for l in set(pl[:2] + pl[-2:]):
            edge[l.strip()] = edge.get(l.strip(), 0) + 1
    repeated = {l for l, c in edge.items() if l and len(pages) >= 3 and c >= 0.6 * len(pages)}
    lines = []
    for pl in pages:
        for l in pl:
            s = l.strip()
            if not s or s in repeated or re.fullmatch(r"(?:page\s*)?\d{1,3}(?:\s*(?:of|/)\s*\d{1,3})?", s, re.I):
                continue
            lines.append(Line(text=s))
    qs, pre, keyed = parse_lines(lines)
    for q in qs:
        if q.issues and any("no figure was found" in i for i in q.issues):
            q.issues = [i.replace("no figure was found", "figures are not taken from PDFs; attach the image")
                        if "no figure was found" in i else i for i in q.issues]
    return qs, pre, {}


# ───────────────────────── Text / Markdown ─────────────────────────

def read_text(path):
    with open(path, encoding="utf-8-sig") as f:
        raw = f.read().splitlines()
    lines = []
    for l in raw:
        s = re.sub(r"^\s*(?:[-•]\s+)", "", l)
        bold = ""
        mb = re.fullmatch(r"(.*?)\*\*(.+?)\*\*\s*", s)
        if mb:
            bold = mb.group(2)
        s = s.replace("**", "").replace("__", "")
        h = bool(re.match(r"^\s*#{1,6}\s", s))
        s = re.sub(r"^\s*#{1,6}\s*", "", s)
        lines.append(Line(text=s, bold=bold, heading=h))
    qs, pre, keyed = parse_lines(lines)
    return qs, pre, {}


# ───────────────────────── Tables: CSV / Excel / JSON ─────────────────────────

HEADER = {
    "id": ("id", "question id", "qid"),
    "status": ("status",),
    "topic": ("topic", "topic id", "chapter", "unit", "section"),
    "question": ("question", "prompt", "stem", "question text"),
    "answer": ("answer", "correct", "correct answer", "key", "ans", "correct option"),
    "explanation": ("explanation", "solution", "reason", "worked solution", "rationale"),
    "media": ("media", "image", "figure", "picture"),
    "kind": ("kind",),
    "format": ("format", "type", "question type", "qtype", "question format"),
    "tolerance": ("tolerance", "tol"),
}
OPT_HEADER = re.compile(r"^(?:option|opt|choice)?\s*([a-h]|[1-8])$")


def _map_header(cols):
    m, opts = {}, {}
    for i, c in enumerate(cols):
        h = re.sub(r"[_\-]+", " ", str(c or "")).strip().lower()
        compact = h.replace(" ", "")
        om = OPT_HEADER.match(compact)
        if om:
            g = om.group(1)
            opts[(ord(g) - 97) if g.isalpha() else int(g) - 1] = i
            continue
        for key, names in HEADER.items():
            if h in names and key not in m:
                m[key] = i
    return m, [opts[k] for k in sorted(opts)]


def resolve_answer(cell, options):
    """An answer cell may hold a letter, several letters ('A, C'), the option's text, or a 1-based number."""
    s = str(cell if cell is not None else "").strip()
    if not s:
        return None
    if re.fullmatch(r"[\(\[]?[A-Ha-h][\)\]]?(?:\s*(?:,|&|and|/|;|\+)\s*[\(\[]?[A-Ha-h][\)\]]?)+", s):
        picks = sorted({LETTERS.index(x.upper()) for x in re.findall(r"\b([A-Ha-h])\b", s)})
        return tuple(picks) if len(picks) > 1 and all(i < len(options) for i in picks) else None
    mm = re.fullmatch(r"[\(\[]?\s*([A-Ha-h])\s*[\)\]]?", s)
    if mm:
        i = LETTERS.index(mm.group(1).upper())
        return i if i < len(options) else None
    low = re.sub(r"\s+", " ", s).lower()
    for i, o in enumerate(options):
        if re.sub(r"\s+", " ", str(o)).strip().lower() == low:
            return i
    if re.fullmatch(r"\d+", s) and 1 <= int(s) <= len(options):
        return int(s) - 1
    return None


def _rows_to_questions(rows, where):
    if not rows:
        return []
    hm, oc = _map_header(rows[0])
    if "question" not in hm or len(oc) < 2:
        raise ValueError(f"{where}: could not find a question column and option columns in the header "
                         f"(found: {', '.join(str(c) for c in rows[0])})")
    qs = []
    for n, r in enumerate(rows[1:], 2):
        r = list(r) + [""] * (len(rows[0]) - len(r))
        get = lambda k: str(r[hm[k]]).strip() if k in hm and r[hm[k]] is not None else ""
        prompt = get("question")
        if not prompt:
            continue
        opts = [str(r[i]).strip() for i in oc if r[i] is not None and str(r[i]).strip()]
        q = RawQuestion(ref=f"row {n}", number=n - 1, prompt=prompt, options=opts,
                        explanation=get("explanation"), qid=get("id"), status=get("status").lower(),
                        topic=get("topic"), media=get("media"), kind=get("kind").lower(), fmt=get("format").lower())
        a = get("answer")
        if opts:
            idx = resolve_answer(a, opts)
            if idx is not None:
                q.signals["answer column"] = idx
            elif a:
                q.answer_text = a
        else:
            _numeric_entry(q, a, get("tolerance"))
        qs.append(q)
    return qs


def _numeric_entry(q, answer, tolerance):
    """A question without options: its answer is a number (with an optional unit)."""
    nm = NUMERIC_ANSWER.match(str(answer or ""))
    if nm:
        q.answer_value = _num(nm.group("v"))
        q.answer_unit = (nm.group("unit") or "").strip(" .")
        q.value_from = "answer column"
    elif str(answer or "").strip():
        q.answer_text = str(answer).strip()
        if short_answer(q.answer_text):
            q.accepted = split_accepted(q.answer_text)
        elif not q.explanation:
            q.explanation = q.answer_text                 # a written answer: the tutor's model answer
    t = str(tolerance if tolerance is not None else "").strip().lstrip("±").strip()
    if t:
        try:
            q.tolerance = abs(float(t.rstrip("%")))
            if t.endswith("%") and q.answer_value is not None:
                q.tolerance = abs(q.answer_value) * q.tolerance / 100
            q.tolerance_text = f"±{t}"
        except ValueError:
            q.issues.append(f"tolerance '{t}' is not a number")


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return _rows_to_questions(rows, os.path.basename(path)), [], {}


def read_xlsx(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True) if any(c not in (None, "") for c in r)]
        if rows:
            return _rows_to_questions(rows, f"{os.path.basename(path)} / {ws.title}"), [], {}
    return [], [], {}


def read_json(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("questions", [])
    qs = []
    for n, r in enumerate(data, 1):
        opts = r.get("options", [])
        correct = None
        if opts and isinstance(opts[0], dict):
            correct = next((i for i, o in enumerate(opts) if o.get("correct")), None)
            opts = [o.get("text", "") for o in opts]
        q = RawQuestion(ref=f"item {n}", number=n, prompt=r.get("prompt") or r.get("question", ""), options=list(opts),
                        explanation=r.get("explanation", "") or "", qid=r.get("id", ""), status=(r.get("status") or "").lower(),
                        topic=r.get("topic", ""), media=r.get("media", "") or "", kind=r.get("kind", ""),
                        fmt=str(r.get("format", "") or ""))
        a = r.get("answer", correct)
        if opts and isinstance(opts[0], str) and isinstance(r.get("options", [None])[0], dict):
            picks = [i for i, o in enumerate(r["options"]) if o.get("correct")]
            if len(picks) > 1:
                a = picks
        if not opts:
            if isinstance(a, dict) and a.get("accepted"):
                q.accepted = [str(x) for x in a["accepted"]]
            else:
                _numeric_entry(q, r.get("answer_value", a.get("value") if isinstance(a, dict) else a), r.get("tolerance"))
            if r.get("answer_unit"):
                q.answer_unit = r["answer_unit"]
        elif isinstance(a, list) and all(isinstance(i, int) for i in a) and a:
            if all(0 <= i < len(opts) for i in a):
                q.signals["answer field"] = tuple(sorted(a)) if len(a) > 1 else a[0]
        elif isinstance(a, int) and not isinstance(a, bool):
            if 0 <= a < len(opts):
                q.signals["answer field"] = a
        elif a is not None:
            idx = resolve_answer(a, opts)
            if idx is not None:
                q.signals["answer field"] = idx
            else:
                q.answer_text = str(a)
        qs.append(q)
    return qs, [], {}


READERS = {".docx": read_docx, ".pdf": read_pdf, ".csv": read_csv, ".xlsx": read_xlsx, ".json": read_json,
           ".txt": read_text, ".md": read_text}


def read_source(path):
    """Read any supported file. Returns (questions, preamble, context)."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in READERS:
        raise ValueError(f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(READERS))}. "
                         "Save a .doc as .docx first.")
    qs, pre, ctx = READERS[ext](path)
    for q in qs:
        reconcile(q)
    return qs, pre, ctx


def reconcile(q):
    """Settle the answer from all the signals, and note disagreements."""
    sig = q.signals
    if q.answer_text and not sig:
        idx = resolve_answer(q.answer_text, q.options)
        if idx is not None:
            sig["answer line"] = idx
    order = ["answer column", "answer field", "answer line", "answer key", "highlighted option", "starred option",
             "bold option"]
    found = [(k, sig[k]) for k in order if k in sig]
    say = lambda v: ", ".join(LETTERS[i] if i < len(LETTERS) else str(i) for i in (v if isinstance(v, tuple) else (v,)))
    if found:
        first = found[0][1]
        if isinstance(first, tuple):
            q.answers, q.answer = list(first), None                 # select all that apply
        else:
            q.answer = first
        distinct = {v for k, v in found if not (k == "bold option" and len(found) > 1)}
        if len(distinct) > 1:
            q.issues.append("answer sources disagree: " + ", ".join(f"{k} says {say(v)}" for k, v in found))
    picked = q.answers or ([q.answer] if q.answer is not None else [])
    if any(i >= len(q.options) for i in picked):
        q.issues.append(f"answer {say(tuple(picked))} points past the last option")
        q.answer, q.answers = None, []


# ───────────────────────── Figures from Word files ─────────────────────────

def extract_figures(questions, ctx, out_dir, stem):
    """
    Copy each question's pictures out of the Word file into out_dir as one PNG
    per question (several pictures are stacked). Vector formats (EMF/WMF) are
    converted with LibreOffice when it is installed. Returns {question_ref: filename}.
    """
    z = ctx.get("zip")
    if z is None:
        return {}
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="adhyan-fig-")
    try:
        names = sorted({i for q in questions for i in q.images})
        local = {}
        for n in names:
            dest = os.path.join(work, os.path.basename(n))
            with open(dest, "wb") as f:
                f.write(z.read(n))
            local[n] = dest
        vector = [p for p in local.values() if p.lower().endswith((".emf", ".wmf"))]
        if vector:
            office = _soffice()
            if office:
                subprocess.run([office, "--headless", "--convert-to", "png", "--outdir", work] + vector,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
            for n, p in list(local.items()):
                if p.lower().endswith((".emf", ".wmf")):
                    png = os.path.splitext(p)[0] + ".png"
                    local[n] = png if os.path.exists(png) else None
        from PIL import Image, ImageChops
        out = {}
        for q in questions:
            ims = []
            for key in q.images:
                p = local.get(key)
                if not p:
                    q.issues.append(f"a figure ({os.path.basename(key)}) could not be converted to PNG")
                    continue
                try:
                    im = Image.open(p).convert("RGB")
                except Exception:
                    q.issues.append(f"a figure ({os.path.basename(key)}) could not be read")
                    continue
                bg = Image.new("RGB", im.size, (255, 255, 255))
                box = ImageChops.difference(im, bg).getbbox()
                if box:
                    im = im.crop((max(box[0] - 8, 0), max(box[1] - 8, 0), min(box[2] + 8, im.width), min(box[3] + 8, im.height)))
                if im.width > 900:
                    im = im.resize((900, round(im.height * 900 / im.width)))
                ims.append(im)
            if not ims:
                continue
            w = max(i.width for i in ims)
            h = sum(i.height for i in ims) + 12 * (len(ims) - 1)
            sheet = Image.new("RGB", (w, h), (255, 255, 255))
            y = 0
            for i in ims:
                sheet.paste(i, (0, y))
                y += i.height + 12
            name = f"{stem}-{q.ref.lower()}.png"
            sheet.save(os.path.join(out_dir, name), optimize=True)
            out[q.ref] = name
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _soffice():
    for p in (shutil.which("soffice"), r"C:\Program Files\LibreOffice\program\soffice.exe",
              r"C:\Program Files (x86)\LibreOffice\program\soffice.exe", "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        if p and os.path.exists(p):
            return p
    return None
