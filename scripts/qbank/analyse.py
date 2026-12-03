"""
Analysis of a new question set, before a person reviews it.

For every question the analysis works out what it is, where it belongs,
whether it is new, and whether it can be trusted:

  structure     text, options, exactly one answer                     (checks.py)
  answer        where the answer came from; sources that disagree     (sources.py)
  arithmetic    the worked solution re-computed                       (checks.py)
  plausibility  realistic values and physical laws                    (plausibility.py)
  topic         the best topic and a confidence, from three signals:
                  similar questions already in the bank    60%  (less when even
                                                                 the closest is far)
                  the syllabus: each topic's keywords, and  30%
                    its title, blurb and syllabus items
                  a heading in the file ("Unit 3: ...")     10%
                A question with the same template as an existing question
                type (same words, different numbers) takes that type's topic.
  novelty       a duplicate, a new value set of an existing type, or new
  kind, level   numerical or conceptual; recall, understanding,
                application or analysis (an estimate from the wording)

Each question then gets a status:
  ready      nothing found; it goes in when the batch is accepted
  fix        an error or a warning; a person must look (the flags say what)
  duplicate  already in the bank, or earlier in the same file
  skip       does not belong to this subject

No AI model is involved: the same file always gives the same result.
"""
import collections
import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field

import checks
import sources
from checks import norm, parse_numeric, signature

W_BANK, W_SYLLABUS, W_HEADING = 0.60, 0.30, 0.10
STRONG_MATCH = 0.45              # bank evidence counts fully only when the closest question is at least this similar
K_NEIGHBOURS = 10
NEIGHBOUR_SHARE = 0.6            # a neighbour votes only if it is at least this close, relative to the best match
SURE, LEAD = 0.5, 0.15        # below this confidence, or this lead over the runner-up, a person decides
NEAR_DUPLICATE = 0.92            # cosine similarity of wording
OFF_SUBJECT = 0.12               # best similarity to the bank below this, with no syllabus keyword: not this subject
OFF_SUBJECT_WORDS = 0.4          # or: fewer than this share of its words were ever used in the subject
OFF_SUBJECT_FILE = 0.45          # a file whose median question is below this share is not this subject at all
MAX_OPTIONS = 6
LETTERS = "ABCDEFGH"

ERROR_ISSUES = ("disagree", "outside its own acceptable range", "no figure was found", "not taken from PDFs",
                "points past", "could not be", "is not a number")
NOTE_ISSUES = ("are highlighted",)

ASKS_FOR_VALUE = re.compile(r"\b(?:find|determine|calculate|compute|evaluate|estimate|what is the value|how many|"
                            r"how much)\b|\(in [^)]{1,25}\)", re.I)
RECALL = re.compile(r"\b(?:unit of|si unit|stands for|is defined as|definition|is called|is known as|is termed|"
                    r"symbol (?:of|for)|named after|which of the following (?:is|are) (?:a|an|the)?)", re.I)

_NUMBER = re.compile(r"(?<![A-Za-z_\d])[-−]?\d+(?:[.,]\d+)*")


def template(text):
    """The question with its numbers masked: same template = same question type with different values."""
    return re.sub(r"\s+", " ", _NUMBER.sub("#", str(text).lower())).strip(" .?:")


def _plain(text):
    t = unicodedata.normalize("NFKD", checks.fold_notation(text).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))          # Thévenin -> thevenin
    return re.sub(r"\d+(?:\.\d+)?", " ", t)


def _stem(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _tokens(text):
    """Words for the similarity model: lower case, no numbers, no stop words, plurals folded; plus word pairs."""
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    words = [_stem(w) for w in re.findall(r"(?u)\b[^\W\d_]\w*\b|[√°]", _plain(text)) if w not in ENGLISH_STOP_WORDS]
    return words + [a + " " + b for a, b in zip(words, words[1:])]


def _doc(prompt, options):
    return prompt + " " + " ".join(options)


def _share(scores):
    """Scores -> a distribution over topics (empty when there is no evidence)."""
    tot = sum(v for v in scores.values() if v > 0)
    return {t: v / tot for t, v in scores.items() if v > 0} if tot else {}


# ───────────────────────── What the subject already holds ─────────────────────────

class Subject:
    """The subject being filled: its topics, syllabus keywords and current bank."""

    def __init__(self, manifest, topics, questions):
        self.manifest = manifest
        self.topics = [t["id"] for t in topics]
        self.title = {t["id"]: t["title"] for t in topics}
        topic_of = {qid: t["id"] for t in topics for qid in t["questionIds"]}
        self.bank = questions
        self.bank_topic = [topic_of.get(q["id"]) for q in questions]
        self.count = collections.Counter(self.bank_topic)

        mt = {t["id"]: t for t in manifest.get("topics", [])}
        self.syllabus = {tid: mt.get(tid, {}).get("syllabus", []) for tid in self.topics}
        share = collections.Counter()
        for tid in self.topics:
            for k in {k.lower() for s in self.syllabus[tid] for k in s["keywords"]}:
                share[k] += 1
        self.keywords = [(tid, re.compile(r"\b" + re.escape(k.lower())), 1 / share[k.lower()])
                         for tid in self.topics for k in {k.lower() for s in self.syllabus[tid] for k in s["keywords"]}]

        docs = [_doc(q["prompt"], [o["text"] for o in q.get("options", [])]) for q in questions]
        tdocs = [" ".join([self.title[t], mt.get(t, {}).get("blurb", "")] +
                          [s["item"] + " " + " ".join(s["keywords"]) for s in self.syllabus[t]]) for t in self.topics]
        self.vec = self.X = self.T = None
        if any(d.strip() for d in docs + tdocs):
            from sklearn.feature_extraction.text import TfidfVectorizer
            self.vec = TfidfVectorizer(analyzer=_tokens, sublinear_tf=True)
            self.vec.fit(docs + tdocs)
            self.X = self.vec.transform(docs) if docs else None
            self.T = self.vec.transform(tdocs) if tdocs else None

        self.signatures = {}
        self.templates = collections.defaultdict(list)
        self.bank_template = [template(q["prompt"]) for q in questions]
        for q, tid in zip(questions, self.bank_topic):
            a = q.get("answer") or {}
            self.signatures.setdefault(signature(q["prompt"], [o["text"] for o in q.get("options", [])],
                                                 a.get("value")), q["id"])
            self.templates[template(q["prompt"])].append((q["id"], q.get("concept", ""), tid))

    def topic_named(self, name):
        """A topic id from an id or a title written in a file ('t3', 'Network Theorems')."""
        s = norm(name)
        if not s:
            return None
        for tid in self.topics:
            if s == tid.lower() or s == norm(self.title[tid]):
                return tid
        squash = lambda x: re.sub(r"[^a-z0-9]+", "", x.lower())
        for tid in self.topics:
            if squash(name) == squash(self.title[tid]):
                return tid
        m = re.fullmatch(r"(?:topic|unit|chapter|module)\s*(\d{1,3})", s)      # "Topic 3" = the syllabus's topic 3
        if m and f"t{int(m.group(1))}" in self.topics:
            return f"t{int(m.group(1))}"
        return None

    def keyword_hits(self, prompt, options=()):
        """Syllabus keywords found, weighted by how many topics share each; words only in the options count half."""
        low, opts = _plain(prompt), _plain(" ".join(options))
        hits = collections.Counter()
        for tid, rx, w in self.keywords:
            if rx.search(low):
                hits[tid] += w
            elif opts and rx.search(opts):
                hits[tid] += w / 2
        return hits

    def known_share(self, text):
        """Share of a question's words that the subject has ever used (bank, titles, syllabus)."""
        if self.vec is None:
            return 1.0
        words = [w for w in _tokens(text) if " " not in w and len(w) > 2]
        return sum(w in self.vec.vocabulary_ for w in words) / len(words) if words else 1.0

    def syllabus_items_hit(self, tid, text):
        low = text.lower()
        return [s["item"] for s in self.syllabus.get(tid, [])
                if any(re.search(r"\b" + re.escape(k.lower()), low) for k in s["keywords"])]


# ───────────────────────── One analysed question ─────────────────────────

@dataclass
class Item:
    id: str
    ref: str
    status: str = "ready"
    topic: str = ""
    topic_title: str = ""
    confidence: float = 0.0
    format: str = "single"               # single | multiple | true_false | numeric | short | written
    kind: str = "conceptual"             # numerical | conceptual
    level: str = ""
    question: str = ""
    options: list = field(default_factory=list)
    answer: str = ""                     # letter(s) for choices, a number, or the main accepted wording
    accepted: str = ""                   # short answers: other accepted wordings, separated by |
    unit: str = ""
    tolerance: str = ""
    explanation: str = ""
    media: str = ""
    flags: list = field(default_factory=list)       # (level, text)
    # evidence for the report
    candidates: list = field(default_factory=list)  # [(topic, score)]
    nearest: tuple = ()                             # (bank id, similarity)
    answer_from: str = ""
    off_subject: bool = False

    def flag(self, level, text):
        if (level, text) not in self.flags:
            self.flags.append((level, text))

    def has(self, level):
        return any(l == level for l, _ in self.flags)


def _issue_level(text):
    if any(k in text for k in ERROR_ISSUES):
        return "error"
    if any(k in text for k in NOTE_ISSUES):
        return "note"
    return "warning"


def _kind(q):
    if not q.options:
        return "numerical" if q.answer_value is not None or ASKS_FOR_VALUE.search(q.prompt) else "conceptual"
    numeric = sum(parse_numeric(o) is not None for o in q.options)
    return "numerical" if numeric >= max(2, 0.75 * len(q.options)) else "conceptual"


def question_format(q):
    """Which of the six question types a raw question is."""
    given = checks.FORMAT_ALIASES.get(q.fmt.strip().lower(), q.fmt.strip().lower()) if q.fmt else ""
    if given in checks.FORMATS:
        return given
    if q.options:
        if sources.is_true_false(q.options):
            return "true_false"
        return "multiple" if len(q.answers) >= 2 else "single"
    if q.answer_value is not None:
        return "numeric"
    if q.accepted or sources.BLANK.search(q.prompt):
        return "short"
    if ASKS_FOR_VALUE.search(q.prompt) and not q.explanation:
        return "numeric"
    return "written"


def _level(q, kind, rules):
    givens = len(rules.quantities(q.prompt))
    steps = q.explanation.count("=")
    figure = bool(q.images)
    if kind == "numerical":
        return "analysis" if figure or givens >= 4 or steps >= 3 else "application"
    if RECALL.search(q.prompt) and len(q.prompt) < 140:
        return "recall"
    return "analysis" if figure else "understanding"


# ───────────────────────── The analysis ─────────────────────────

def analyse(subject, raw, *, batch, id_prefix, rules, media=None, given_topic=None, new_topics=False):
    """
    Analyse raw questions (from sources.read_source) against a subject.
    Returns (items, summary). Writes nothing.
    """
    media = media or {}
    items = []
    for n, q in enumerate(raw, 1):
        it = Item(id=q.qid or f"{id_prefix}-{batch}-{n:03d}", ref=q.ref, question=q.prompt.strip(),
                  options=list(q.options), explanation=q.explanation.strip())
        for issue in q.issues:
            it.flag(_issue_level(issue), issue)
        items.append(it)

    # Similarity to the bank and to each topic's description, for every question at once
    sims = desc = None
    label_sims = {}
    if subject.vec is not None and raw:
        V = subject.vec.transform([q.prompt + " " + " ".join(q.options) for q in raw])
        if subject.X is not None:
            sims = (V @ subject.X.T).toarray()
        if subject.T is not None:
            desc = (subject.vec.transform([q.prompt for q in raw]) @ subject.T.T).toarray()
            labels = sorted({q.topic_label for q in raw if q.topic_label})
            if labels:
                for lab, row in zip(labels, (subject.vec.transform(labels) @ subject.T.T).toarray()):
                    label_sims[lab] = row

    # Words the subject has never used: one odd question may be off-subject; a whole file of them is
    known = [subject.known_share(q.prompt + " " + " ".join(q.options)) for q in raw]
    file_off = bool(raw) and subject.X is not None and sorted(known)[len(known) // 2] < OFF_SUBJECT_FILE

    fresh_topics = {}                       # label -> provisional new topic id
    next_topic = 1 + max([int(m.group(1)) for m in (re.fullmatch(r"t(\d+)", t) for t in subject.topics) if m] + [0])
    seen_sig, seen_tmpl = {}, {}

    for i, (q, it) in enumerate(zip(raw, items)):
        # ── format, answer, structure ──
        it.format = question_format(q)
        it.kind = "numerical" if it.format == "numeric" else _kind(q) if q.options else "conceptual"
        if it.format in ("single", "multiple", "true_false"):
            picked = q.answers if it.format == "multiple" else ([q.answer] if q.answer is not None else [])
            if picked:
                it.answer = ", ".join(LETTERS[i] for i in picked)
                want = tuple(q.answers) if it.format == "multiple" else q.answer
                it.answer_from = next((k for k, v in q.signals.items() if v == want), "")
            else:
                hint = f" (the file says '{q.answer_text}')" if q.answer_text else ""
                it.flag("error", "no answer found: put the letter of the correct option in the answer column" + hint)
            v = {"prompt": q.prompt, "explanation": q.explanation,
                 "options": [{"text": o, "correct": j in picked} for j, o in enumerate(q.options)]}
            span = (2, max(2, len(q.options) - 1)) if it.format == "multiple" else (1, 1)
            errs, warns, _ = checks.check_version(v, it.kind, min_options=2, max_options=MAX_OPTIONS,
                                                  require_solution=False, correct_range=span)
            for e in errs:
                if not picked and "marked correct" in e:
                    continue
                if e == "an option is empty":
                    e = ("an option is an equation picture; type it as text" if q.equations
                         else "an option is empty")
                it.flag("error", e)
            for w in warns:
                it.flag("note" if w == "no worked solution" else "warning", w)
            if it.format == "single" and len(q.options) < 4:
                it.flag("note", f"only {len(q.options)} options (1 in {len(q.options)} by guessing)")
            if it.format == "multiple":
                it.flag("note", "select all that apply: marked correct only when exactly the right options are chosen")
        elif it.format == "numeric":
            if q.answer_value is not None:
                it.answer = f"{q.answer_value:g}"
                it.unit = q.answer_unit
                it.answer_from = q.value_from or "answer line"
                if q.value_from == "end of the worked solution":
                    it.flag("note", "the answer was read from the end of the worked solution; check it")
            if q.tolerance is not None:
                it.tolerance = f"{q.tolerance:g}"
            v = {"prompt": q.prompt, "explanation": q.explanation,
                 "answer": {"value": q.answer_value, "unit": q.answer_unit, "tolerance": q.tolerance}}
            errs, warns, _ = checks.check_numeric_entry(v)
            for e in errs:
                it.flag("error", "no answer found: put the numeric answer in the answer column"
                        if e == "no answer value" else e)
            for w in warns:
                it.flag("note" if w == "no worked solution" else "warning", w)
            if q.answer_value is not None and q.tolerance is None:
                it.flag("note", "no tolerance given: graded to the precision of the answer")
        elif it.format == "short":
            if q.accepted:
                it.answer, it.accepted = q.accepted[0], " | ".join(q.accepted[1:])
                it.answer_from = "answer line"
            errs, warns, _ = checks.check_short({"prompt": q.prompt, "answer": {"accepted": q.accepted}})
            for e in errs:
                it.flag("error", "no answer found: put the accepted answer in the answer column (other accepted "
                                 "wordings go in 'accepted', separated by |)" if e == "no accepted answer" else e)
            for w in warns:
                it.flag("warning", w)
            it.flag("note", "typed answer: matched ignoring case, spacing and punctuation; list other accepted "
                            "wordings in 'accepted'")
        else:
            errs, warns, _ = checks.check_written({"prompt": q.prompt, "explanation": q.explanation})
            for e in errs:
                it.flag("error", e)
            for w in warns:
                it.flag("warning", w)
            it.flag("note", "written answer: marked by the tutor against the model answer in 'explanation'")

        # ── pictures ──
        it.media = media.get(q.ref, "") or q.media
        if q.equations and q.options and all(o.strip() for o in q.options):
            it.flag("warning", f"{q.equations} equation(s) are pictures; they are shown with the question as an image, "
                               "check they read correctly (or type them as text)")
        elif q.equations and not q.options:
            it.flag("warning", f"{q.equations} equation(s) are pictures; check the image reads correctly")

        # ── physical plausibility (the question and its correct answer only) ──
        chosen = q.answers if it.format == "multiple" else ([q.answer] if q.answer is not None else [])
        if it.format in ("single", "multiple", "true_false"):
            ans_text = ", ".join(q.options[i] for i in chosen if i < len(q.options))
        elif it.format == "numeric" and q.answer_value is not None:
            ans_text = f"{q.answer_value:g} {q.answer_unit}"
        else:
            ans_text = q.accepted[0] if q.accepted else ""
        for f in rules.check(q.prompt, ans_text):
            it.flag(f["level"], f"{f['rule']}: {f['detail']}")

        # ── topic ──
        row = sims[i] if sims is not None else None
        best_sim = float(row.max()) if row is not None and row.size else 0.0
        explicit = q.topic or given_topic
        tid = subject.topic_named(explicit) if explicit else None
        label_tid = subject.topic_named(q.topic_label) if q.topic_label else None
        tmpl = template(q.prompt)
        tmatch = subject.templates.get(tmpl)
        has_numbers = tmpl != norm(q.prompt).strip(" .?:")

        scores = collections.Counter()
        parts = []
        if row is not None and row.size and best_sim > 0:
            # Nearest question types vote, weighted by similarity squared. Each type votes once (the bank
            # holds many copies of a template), and only neighbours close to the best match count.
            order = row.argsort()[::-1]
            vote, types = collections.Counter(), set()
            for j in order[:K_NEIGHBOURS * 20]:
                if row[j] < NEIGHBOUR_SHARE * best_sim or len(types) >= K_NEIGHBOURS:
                    break
                if subject.bank_template[j] in types or not subject.bank_topic[j]:
                    continue
                types.add(subject.bank_template[j])
                vote[subject.bank_topic[j]] += row[j] ** 2
            if vote:
                parts.append((W_BANK * min(1.0, best_sim / STRONG_MATCH), _share(vote)))
            it.nearest = (subject.bank[int(order[0])]["id"], round(best_sim, 3))
        # Syllabus: curated keywords, and the wording of each topic's title, blurb and syllabus items
        kw = subject.keyword_hits(q.prompt, q.options)
        syl = collections.Counter({t: 0.5 * s for t, s in _share(kw).items()})
        if desc is not None:
            d = _share({t: float(s) ** 2 for t, s in zip(subject.topics, desc[i])})
            for t, s in d.items():
                syl[t] += (0.5 if kw else 1.0) * s
        if syl:
            parts.append((W_SYLLABUS, _share(syl)))
        if q.topic_label in label_sims and label_sims[q.topic_label].sum() > 0:
            parts.append((W_HEADING, _share({t: float(s) for t, s in zip(subject.topics, label_sims[q.topic_label])})))
        wsum = sum(w for w, _ in parts)
        for w, dist in parts:
            for t, s in dist.items():
                scores[t] += w * s / wsum
        ranked = scores.most_common()
        it.candidates = [(t, round(s, 2)) for t, s in ranked[:3]]

        if explicit and tid is None and not new_topics:
            it.flag("error", f"the file names topic '{explicit}', which is not in this subject")
        if explicit and tid:
            it.topic, it.confidence = tid, 1.0
            if ranked and ranked[0][0] != tid and ranked[0][1] >= 0.6:
                it.flag("warning", f"the file puts this in '{subject.title[tid]}', but it reads like "
                                   f"'{subject.title[ranked[0][0]]}' ({ranked[0][1]:.2f})")
        elif tmatch and has_numbers:
            votes = collections.Counter(t for _, _, t in tmatch if t)
            it.topic, it.confidence = votes.most_common(1)[0][0], 0.99
            qid, concept, _ = tmatch[0]
            it.flag("note", f"same question type as {qid}" + (f" ({concept})" if concept not in ("", "conceptual", "imported") else "")
                    + ", with different values")
        elif label_tid:
            it.topic, it.confidence = label_tid, round(max(0.9, scores.get(label_tid, 0)), 2)
            if ranked and ranked[0][0] != label_tid and ranked[0][1] >= 0.6:
                it.flag("warning", f"the heading puts this in '{subject.title[label_tid]}', but it reads like "
                                   f"'{subject.title[ranked[0][0]]}' ({ranked[0][1]:.2f})")
        elif ranked:
            it.topic, it.confidence = ranked[0][0], round(ranked[0][1], 2)
            lead = ranked[0][1] - (ranked[1][1] if len(ranked) > 1 else 0)
            if ranked[0][1] < SURE or lead < LEAD:
                alts = ", ".join(f"{subject.title[t]} {s:.2f}" for t, s in ranked[:2])
                it.flag("warning", f"topic uncertain ({alts}); confirm or change the topic")
        if new_topics and not it.topic:
            name = (explicit or q.topic_label or "").strip()
            if name:
                if name not in fresh_topics:
                    fresh_topics[name] = f"t{next_topic}"
                    next_topic += 1
                it.topic, it.confidence = fresh_topics[name], 1.0
                it.topic_title = name
                it.flag("note", f"new topic '{fresh_topics[name]}: {name}' is created when the batch is accepted")
        if not it.topic and not (explicit and tid is None):
            it.flag("error", "no topic: choose one" + ("" if subject.topics else
                                                       " (this subject has no topics yet: add them to subject.json "
                                                       "or ingest with --create-topics)"))
        elif not it.topic_title:
            it.topic_title = subject.title.get(it.topic, "")

        # ── does it belong here at all? ──
        why_off = ""
        if subject.X is not None and not explicit:
            if file_off:
                why_off = "the file as a whole uses words this subject never uses"
            elif best_sim < OFF_SUBJECT and not kw:
                why_off = f"nothing similar in the bank (closest {best_sim:.2f}) and no syllabus keyword"
            elif known[i] < OFF_SUBJECT_WORDS and best_sim < 2 * OFF_SUBJECT:
                why_off = f"only {round(known[i] * 100)}% of its words appear anywhere in this subject"
        it.off_subject = bool(why_off)

        # ── novelty ──
        sig = signature(q.prompt, q.options, q.answer_value if not q.options else None,
                        q.accepted if it.format == "short" else ())
        dup = subject.signatures.get(sig)
        within = (sig, tuple(sorted(q.images)))
        if dup:
            it.flag("note", f"already in the bank as {dup}")
        elif within in seen_sig:
            it.flag("note", f"repeats {seen_sig[within]} of this file")
        elif tmatch and not has_numbers:
            it.flag("warning", f"same question text as {tmatch[0][0]}, with different options; keep one of them")
        elif it.nearest and it.nearest[1] >= NEAR_DUPLICATE and not (tmatch and has_numbers):
            other = next((b for b in subject.bank if b["id"] == it.nearest[0]), None)
            it.flag("warning", f"very similar to {it.nearest[0]} ({it.nearest[1]:.2f}): "
                               f"'{(other or {}).get('prompt', '')[:70]}'")
        if has_numbers and tmpl in seen_tmpl and within not in seen_sig:
            it.flag("note", f"same question type as {seen_tmpl[tmpl]} of this file")
        seen_sig.setdefault(within, q.ref)
        seen_tmpl.setdefault(tmpl, q.ref)

        it.level = _level(q, it.kind, rules)

        # ── status ──
        if it.off_subject:
            it.status = "skip"
            it.flag("warning", f"does not look like {subject.manifest.get('title', 'this subject')}: {why_off}")
        elif dup or within in seen_sig and seen_sig[within] != q.ref:
            it.status = "duplicate"
        elif it.has("error") or it.has("warning"):
            it.status = "fix"
        else:
            it.status = "ready"

    return items, summarise(subject, raw, items, fresh_topics)


# ───────────────────────── The batch as a whole ─────────────────────────

def summarise(subject, raw, items, fresh_topics):
    s = {"questions": len(items),
         "status": dict(collections.Counter(it.status for it in items)),
         "format": dict(collections.Counter(it.format for it in items)),
         "kind": dict(collections.Counter(it.kind for it in items)),
         "level": dict(collections.Counter(it.level for it in items)),
         "answer_from": dict(collections.Counter(it.answer_from or "none" for it in items)),
         "figures": sum(1 for it in items if it.media),
         "new_topics": fresh_topics, "batch_flags": []}
    flags = s["batch_flags"]

    unanswered = sum(1 for it in items if it.format != "written" and not it.answer)
    if items and unanswered >= 0.8 * len(items):
        flags.append(("warning", f"{unanswered} of {len(items)} questions have no answer: this looks like a question "
                                 "paper without its key. Add the answers in the review sheet, or ingest the key too."))
    off = sum(it.off_subject for it in items)
    if items and off >= 0.5 * len(items):
        flags.append(("error", f"{off} of {len(items)} questions do not look like "
                               f"{subject.manifest.get('title', 'this subject')}. Is this the right subject?"))
    letters = collections.Counter(it.answer for it in items if it.format == "single" and it.answer)
    n = sum(letters.values())
    if n >= 20:
        top, k = letters.most_common(1)[0]
        if k > 0.4 * n:
            flags.append(("note", f"{k} of {n} answers are option {top}. The app shuffles options, so students cannot "
                                  "exploit this, but check the key was not filled in carelessly."))
    disagree = [it.ref for it in items if any(t.startswith("answer sources disagree") for _, t in it.flags)]
    if disagree:
        flags.append(("warning", f"answer sources disagree in {len(disagree)} question(s): {', '.join(disagree[:10])}"))

    # coverage: what the ready and fixable questions add to each topic
    cov = []
    topic_ids = list(subject.topics) + [t for t in fresh_topics.values() if t not in subject.topics]
    titles = {**subject.title, **{v: k for k, v in fresh_topics.items()}}
    for tid in topic_ids:
        mine = [it for it in items if it.topic == tid and it.status in ("ready", "fix")]
        if not mine:
            continue
        hit = collections.Counter()
        for it in mine:
            for item in subject.syllabus_items_hit(tid, _doc(it.question, it.options)):
                hit[item] += 1
        cov.append({"topic": tid, "title": titles.get(tid, tid), "in_bank": subject.count.get(tid, 0),
                    "ready": sum(it.status == "ready" for it in mine), "fix": sum(it.status == "fix" for it in mine),
                    "syllabus": dict(hit)})
    s["coverage"] = cov
    s["uncertain_topics"] = sum(1 for it in items if any(t.startswith("topic uncertain") for _, t in it.flags))
    return s


# ───────────────────────── The review sheet (CSV) ─────────────────────────

SHEET = ["id", "status", "topic", "topic_title", "confidence", "format", "kind", "level", "question",
         "option_a", "option_b", "option_c", "option_d", "option_e", "option_f",
         "answer", "accepted", "unit", "tolerance", "explanation", "media", "flags", "source_ref"]
STATUSES = ("ready", "fix", "duplicate", "skip")


def item_row(it):
    r = {"id": it.id, "status": it.status, "topic": it.topic, "topic_title": it.topic_title,
         "confidence": f"{it.confidence:.2f}" if it.topic else "", "format": it.format, "kind": it.kind,
         "level": it.level, "question": it.question, "answer": it.answer, "accepted": it.accepted, "unit": it.unit,
         "tolerance": it.tolerance, "explanation": it.explanation, "media": it.media,
         "flags": " | ".join(f"{l.upper()}: {t}" for l, t in it.flags), "source_ref": it.ref}
    for j, letter in enumerate("abcdef"):
        r[f"option_{letter}"] = it.options[j] if j < len(it.options) else ""
    return r


def write_sheet(items, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=SHEET)
        w.writeheader()
        for it in items:
            w.writerow(item_row(it))


def read_sheet(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def row_format(row):
    """The question type a sheet row declares (older sheets say 'mcq' / 'open')."""
    f = (row.get("format") or "").strip().lower()
    f = checks.FORMAT_ALIASES.get(f, f)
    if f in checks.FORMATS:
        return f
    has_options = any((row.get(f"option_{c}") or "").strip() for c in "abcdef")
    return "single" if has_options else "numeric" if parse_numeric(row.get("answer") or "") else "written"


def row_question(row, *, media_url=lambda m: m):
    """A review-sheet row as a bank question (the shape `generate` exports)."""
    opts = [row.get(f"option_{c}", "").strip() for c in "abcdef"]
    while opts and not opts[-1]:
        opts.pop()
    q = {"id": row["id"].strip(), "prompt": row["question"].strip(), "explanation": row.get("explanation", "").strip(),
         "kind": (row.get("kind") or "conceptual").strip(), "concept": "imported",
         "level": (row.get("level") or "").strip()}
    answer = (row.get("answer") or "").strip()
    fmt = row_format(row)
    if fmt == "numeric":
        p = parse_numeric(answer)
        tol = (row.get("tolerance") or "").strip().lstrip("±")
        q["options"] = []
        q["format"] = "numeric"
        q["answer"] = {"value": p[0] if p else None, "unit": (row.get("unit") or (p[1] if p else "")).strip(),
                       "tolerance": float(tol) if re.fullmatch(r"\d+(?:\.\d+)?", tol) else None}
    elif fmt == "short":
        q["options"] = []
        q["format"] = "short"
        q["answer"] = {"accepted": list(dict.fromkeys(
            [answer] * bool(answer) + sources.split_accepted(row.get("accepted") or "")))}
    elif fmt == "written":
        q["options"] = []
        q["format"] = "written"
    else:
        picks = {LETTERS.index(x.upper()) for x in re.findall(r"\b([A-Fa-f])\b", answer)}
        q["options"] = [{"id": "abcdefgh"[j], "text": o, "correct": j in picks} for j, o in enumerate(opts)]
        if fmt != "single":
            q["format"] = fmt
    if (row.get("media") or "").strip():
        q["media"] = media_url(row["media"].strip())
    return q


def check_question(q):
    """(errors, warnings) for one bank question of any type."""
    fmt = checks.format_of(q)
    if fmt == "numeric":
        e, w, _ = checks.check_numeric_entry(q)
    elif fmt == "short":
        e, w, _ = checks.check_short(q)
    elif fmt == "written":
        e, w, _ = checks.check_written(q)
    else:
        n = len(q.get("options", []))
        span = (2, max(2, n - 1)) if fmt == "multiple" else (1, 1)
        e, w, _ = checks.check_version(q, q.get("kind", "conceptual"), min_options=2, max_options=MAX_OPTIONS,
                                       require_solution=False, correct_range=span)
        if fmt == "true_false" and not sources.is_true_false([o["text"] for o in q.get("options", [])]):
            e.append("a true/false question needs exactly the options True and False")
    return e, w


def check_row(row, subject, rules, *, known_topics):
    """Errors that stop a 'ready' row from being accepted (the review may have changed anything)."""
    errs = []
    q = row_question(row)
    if row["status"].strip().lower() not in STATUSES:
        errs.append(f"status '{row['status']}' is not one of {', '.join(STATUSES)}")
    if row.get("topic", "").strip() not in known_topics:
        errs.append(f"unknown topic '{row.get('topic', '')}'")
    errs += check_question(q)[0]
    fmt = checks.format_of(q)
    answer = (row.get("answer") or "").strip()
    if fmt == "numeric" and q["answer"]["value"] is None and answer:
        errs.append(f"answer '{answer}' is not a number")
    if fmt in ("single", "multiple", "true_false") and not re.fullmatch(
            r"[A-Fa-f](?:\s*(?:,|and|&)\s*[A-Fa-f])*", answer):
        errs.append(f"answer '{answer}' must be the letter of an option (several letters for select-all)")
    errs += [f"{f['rule']}: {f['detail']}" for f in rules.check(q["prompt"], checks.correct_text(q))
             if f["level"] == "error"]
    a = q.get("answer") or {}
    dup = subject.signatures.get(signature(q["prompt"], [o["text"] for o in q["options"]], a.get("value"),
                                           a.get("accepted") or ()))
    if dup and dup != q["id"]:
        errs.append(f"already in the bank as {dup}")
    return errs


# ───────────────────────── The report ─────────────────────────

def render_report(title, source, batch, summary, items, subject):
    S = summary
    st = S["status"]
    L = [f"# Ingest report: {batch}", "",
         f"Source: `{source}` · subject: {title} · {S['questions']} questions", "",
         "| Ready | Fix | Duplicate | Skip |", "| --- | --- | --- | --- |",
         f"| {st.get('ready', 0)} | {st.get('fix', 0)} | {st.get('duplicate', 0)} | {st.get('skip', 0)} |", "",
         "- Formats: " + ", ".join(f"{k} {v}" for k, v in sorted(S["format"].items())),
         "- Kinds: " + ", ".join(f"{k} {v}" for k, v in sorted(S["kind"].items())),
         "- Levels (estimated): " + ", ".join(f"{k} {v}" for k, v in sorted(S["level"].items())),
         "- Answers taken from: " + ", ".join(f"{k} {v}" for k, v in sorted(S["answer_from"].items())),
         f"- Figures attached: {S['figures']}",
         f"- Questions whose topic needs a person: {S['uncertain_topics']}"]
    if S["batch_flags"]:
        L += ["", "## About the whole file", ""] + [f"- **{l.upper()}** {t}" for l, t in S["batch_flags"]]
    if S["coverage"]:
        L += ["", "## What it adds to each topic", "",
              "| Topic | In the bank | Ready | To fix | Syllabus items touched |", "| --- | --- | --- | --- | --- |"]
        for c in S["coverage"]:
            syl = "; ".join(f"{k} ({v})" for k, v in sorted(c["syllabus"].items(), key=lambda kv: -kv[1])) or "-"
            L.append(f"| {c['title']} | {c['in_bank']} | {c['ready']} | {c['fix']} | {syl} |")
    counts = collections.Counter(t.split(":")[0].split(" (")[0][:60] for it in items for l, t in it.flags
                                 if l in ("error", "warning"))
    if counts:
        L += ["", "## Problems found", "", "| Problem | Questions |", "| --- | --- |"]
        L += [f"| {k} | {v} |" for k, v in counts.most_common()]
    L += ["", "## Every question", "", "| Ref | Id | Status | Topic (confidence) | Format | Answer | Flags |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for it in items:
        topic = f"{subject.title.get(it.topic, it.topic_title or it.topic)} ({it.confidence:.2f})" if it.topic else "-"
        ans = f"{it.answer} {it.unit}".strip() + (f" ±{it.tolerance}" if it.tolerance else "")
        fl = "<br>".join(f"{l}: {t}" for l, t in it.flags if l != "note") or "-"
        L.append(f"| {it.ref} | {it.id} | {it.status} | {topic} | {it.format} | {ans or '-'} | "
                 f"{fl.replace('|', '/')} |")
    L += ["", "Next: edit the review sheet (set each `status`, fix what the flags say), then run "
              "`pipeline.py accept <subject> " + batch + "`."]
    return "\n".join(L) + "\n"


def report_json(summary, items):
    return {"summary": summary,
            "questions": [{**item_row(it), "flags": [{"level": l, "text": t} for l, t in it.flags],
                           "options": it.options, "candidates": it.candidates, "nearest": list(it.nearest),
                           "answer_from": it.answer_from} for it in items]}
