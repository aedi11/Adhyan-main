#!/usr/bin/env python3
"""
Adhyan content pipeline: one repeatable path from a syllabus (and any question
papers you already have) to a published, verified question bank. The same
commands work for every subject.

    pipeline.py new      <subject> --title "..." --subject "..."  scaffold a subject
    pipeline.py syllabus <subject> <file>                         read the syllabus into topics
    pipeline.py ingest  <subject> <file> [--batch NAME]          analyse a question set -> review sheet
    pipeline.py accept  <subject> <batch>                        take the reviewed sheet into the bank
    pipeline.py discard <subject> <batch>                        drop a batch that is still in the inbox
    pipeline.py verify  <subject>                                generate + every check + reports
    pipeline.py build   <subject>                                verify, then export to the app
    pipeline.py status                                           every subject and inbox at a glance

A subject lives in content/subjects/<id>/:
    subject.json     manifest: titles, topics + syllabus items, test sizes, prices, thresholds
    generators.py    optional: TOPICS = {topic_id: (title, numerical_fn, conceptual_fn)}
    inbox/           review sheets from `ingest`, waiting for a person
    imports/         accepted question sets (*.csv review sheets, *.json)
    media/           figures for imported questions
    review.csv       expert sign-off sheet for questions a machine cannot prove
    reports/         verification and ingest reports

`build` writes src/lib/data/courses/<id>.json (read by the app) and copies the
figures to public/content/<id>/. A subject whose status is "published" is
exported only if every verification check passes.
"""
import argparse
import collections
import csv
import datetime
import hashlib
import importlib.util
import json
import os
import random
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SUBJECTS = os.path.join(ROOT, "content", "subjects")
APP_DIR = os.path.join(ROOT, "src", "lib", "data", "courses")
PUBLIC = os.path.join(ROOT, "public")
sys.path.insert(0, HERE)

import analyse                                     # noqa: E402
import sources                                     # noqa: E402
from checks import (check_numeric_entry, check_short, check_version, check_written, correct_text,  # noqa: E402
                    format_of, norm, qhash, signature)
from plausibility import rules_for                 # noqa: E402

DEFAULT_VERIFICATION = {
    "min_questions_per_topic": 100,
    "min_concepts_per_topic": 4,
    "max_concept_share": 0.35,
    "min_syllabus_hits": 2,
    "require_expert_signoff": True,
}


# ───────────────────────── Loading a subject ─────────────────────────

def subject_dir(sid):
    d = os.path.join(SUBJECTS, sid)
    if not os.path.isfile(os.path.join(d, "subject.json")):
        sys.exit(f"No subject '{sid}' (expected {os.path.join(d, 'subject.json')})")
    return d


def load_manifest(sid):
    with open(os.path.join(subject_dir(sid), "subject.json"), encoding="utf-8") as f:
        m = json.load(f)
    m["verification"] = {**DEFAULT_VERIFICATION, **m.get("verification", {})}
    m.setdefault("topics", [])
    return m


def save_manifest(sid, m):
    out = {k: v for k, v in m.items()}
    with open(os.path.join(subject_dir(sid), "subject.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_generators(sid):
    path = os.path.join(subject_dir(sid), "generators.py")
    if not os.path.isfile(path):
        return {}
    spec = importlib.util.spec_from_file_location(f"generators_{sid.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, "TOPICS", {})


def tidy(text):
    """Normalise a trailing '.0' so options and solutions agree."""
    return re.sub(r"(?<=\d)\.0(?![0-9])", "", str(text))


def as_json(it):
    return {
        "prompt": tidy(it["q"]),
        "options": [
            {"id": "abcdefgh"[j], "text": tidy(o), "correct": j == it["answer"]}
            for j, o in enumerate(it["options"])
        ],
        "explanation": tidy(it["sol"]),
    }


def instances_for(it, n):
    """Re-run the item's generator for n more value sets (each re-computed)."""
    g = it.get("gen")
    if g is None:
        return []
    seen, out = {it["q"]}, []
    for _ in range(n * 15):
        if len(out) >= n:
            break
        nxt = g()
        if nxt and nxt["q"] not in seen:
            seen.add(nxt["q"])
            out.append(as_json(nxt))
    return out


def media_url(sid, path):
    """A figure path in a sheet ('lq3/lq3-q12.png') -> the URL the app uses."""
    return path if path.startswith(("/", "http")) else f"/content/{sid}/{path}"


def media_source(sid, url):
    """Where the file behind a media URL lives in the repository."""
    pre = f"/content/{sid}/"
    if url.startswith(pre):
        return os.path.join(subject_dir(sid), "media", *url[len(pre):].split("/"))
    return os.path.join(PUBLIC, *url.lstrip("/").split("/"))


# ───────────────────────── Stage 1: generate ─────────────────────────

def generate(sid):
    """Build the whole bank in memory, deterministically (seeded per topic)."""
    m = load_manifest(sid)
    gens = load_generators(sid)
    per_topic = m.get("questions_per_topic", 100)
    n_inst = m.get("instances_per_question", 5)
    prefix = m.get("id_prefix", sid.split("-")[0])
    topics, questions = [], []

    for idx, t in enumerate(m["topics"]):
        key = t["id"]
        qids = []
        if key in gens:
            entry = gens[key]
            num_fn, con_fn = entry[-2], entry[-1]          # (title, num, con) or (num, con)
            random.seed(m.get("seed", 1000) + idx)          # reproducible per topic
            con = con_fn()
            num = num_fn()
            items = con + num[: max(0, per_topic - len(con))]
            random.shuffle(items)
            for i, it in enumerate(items, 1):
                qid = f"{prefix}-{key}-q{i:03d}"
                qids.append(qid)
                g = it.get("gen")
                row = {"id": qid, **as_json(it),
                       "kind": "numerical" if g else "conceptual",
                       "concept": g.__name__ if g else "conceptual",
                       "source": "generated" if g else "curated"}
                extra = instances_for(it, n_inst)
                if extra:
                    row["instances"] = extra
                questions.append(row)
        topics.append({"id": key, "title": t["title"], "blurb": t.get("blurb", ""), "questionIds": qids})

    # Imported question sets: accepted review sheets (*.csv) and curated files (*.json).
    imp_dir = os.path.join(subject_dir(sid), "imports")
    by_topic = {t["id"]: t for t in topics}
    if os.path.isdir(imp_dir):
        for fname in sorted(os.listdir(imp_dir)):
            path = os.path.join(imp_dir, fname)
            if fname.endswith(".csv"):
                rows = [(r.get("topic", "").strip(), analyse.row_question(r, media_url=lambda p: media_url(sid, p)))
                        for r in analyse.read_sheet(path)
                        if r.get("status", "").strip().lower() in ("", "ready")]
            elif fname.endswith(".json"):
                with open(path, encoding="utf-8") as f:
                    rows = [(r["topic"], _json_question(sid, prefix, fname, n, r))
                            for n, r in enumerate(json.load(f), 1)]
            else:
                continue
            for n, (tid, q) in enumerate(rows, 1):
                if tid not in by_topic:
                    sys.exit(f"imports/{fname}: question {n} ({q['id']}) names unknown topic '{tid}'")
                q["source"] = f"imported:{fname}"
                questions.append(q)
                by_topic[tid]["questionIds"].append(q["id"])

    return m, topics, questions


def _json_question(sid, prefix, fname, n, r):
    stem = re.sub(r"[^a-z0-9]+", "", os.path.splitext(fname)[0].lower())[:8]
    q = {"id": r.get("id") or f"{prefix}-{r['topic']}-{stem}{n:03d}", "prompt": r["prompt"]}
    a = r.get("answer")
    fmt = format_of({"format": r.get("format", "")}) if r.get("format") else ""
    if fmt == "written":                                       # marked by the tutor
        q["options"], q["format"] = [], "written"
    elif isinstance(a, dict) and "accepted" in a:              # short typed answer
        q["options"], q["format"] = [], "short"
        q["answer"] = {"accepted": [str(x) for x in a["accepted"]]}
    elif isinstance(a, dict):                                  # typed number
        q["options"] = []
        q["format"] = "numeric"
        q["answer"] = {"value": a.get("value"), "unit": a.get("unit", ""), "tolerance": a.get("tolerance")}
    else:                                                      # single choice, select all, true/false
        right = set(a) if isinstance(a, list) else {a}
        q["options"] = [{"id": "abcdefgh"[j], "text": str(o), "correct": j in right}
                        for j, o in enumerate(r["options"])]
        if fmt in ("multiple", "true_false") or len(right) > 1:
            q["format"] = fmt if fmt in ("multiple", "true_false") else "multiple"
    q["explanation"] = r.get("explanation", "")
    q["kind"] = r.get("kind", "conceptual")
    q["concept"] = r.get("concept", "imported")
    if r.get("media"):
        q["media"] = media_url(sid, r["media"])
    return q


def content_hash(topics, questions):
    blob = json.dumps({"topics": topics, "questions": questions}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


# ───────────────────────── Stage 2: verify ─────────────────────────

def load_reviews(sid):
    path = os.path.join(subject_dir(sid), "review.csv")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def write_review_sheet(sid, topics, questions, old):
    """
    Expert sign-off sheet for questions a machine cannot prove (conceptual and
    imported). An approval is kept only while the question text is unchanged.
    """
    title_of = {qid: t["title"] for t in topics for qid in t["questionIds"]}
    rows, counts = [], {"approved": 0, "rejected": 0, "pending": 0}
    for q in questions:
        if q["kind"] == "numerical" and q["source"] == "generated":
            continue
        h = qhash(q)
        prev = old.get(q["id"], {})
        same = prev.get("content_hash") == h
        status = prev.get("status", "pending").strip().lower() if same else "pending"
        if status not in counts:
            status = "pending"
        counts[status] += 1
        rows.append({
            "id": q["id"], "topic": title_of.get(q["id"], ""), "source": q["source"],
            "question": q["prompt"],
            "options": " | ".join(o["text"] for o in q["options"]),
            "marked_answer": correct_text(q),
            "solution": q.get("explanation", ""),
            "content_hash": h, "status": status,
            "reviewer": prev.get("reviewer", "") if same else "",
            "note": prev.get("note", "") if same else "",
        })
    path = os.path.join(subject_dir(sid), "review.csv")
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)
    return counts


def verify(sid, quiet=False):
    m, topics, questions = generate(sid)
    V = m["verification"]
    n_options = m.get("options_per_question", 4)
    rules = rules_for(m)
    errors, warnings, checks = [], [], []

    def check(name, what, failed, examples=(), level="error"):
        ok = failed == 0
        checks.append({"check": name, "what": what, "level": level, "passed": ok, "failed": failed,
                       "examples": list(examples)[:8]})
        if not ok:
            (errors if level == "error" else warnings).append(f"{name}: {failed}")

    # 0. Reproducibility: a second run must give the identical bank.
    h1 = content_hash(topics, questions)
    _, t2, q2 = generate(sid)
    check("Reproducible build", "Generating twice from the same seed gives the identical bank",
          0 if content_hash(t2, q2) == h1 else 1)

    # 1-4. Per-version checks: structure, distinct options, answer-in-solution, arithmetic.
    struct, arith_bad, no_solution, versions = [], [], [], 0
    rec, numeric_versions = {"ok": 0, "n/a": 0, "mismatch": 0}, 0
    impossible, unusual = {}, {}
    for q in questions:
        generated = q["source"] == "generated"
        fmt = format_of(q)
        for k, v in enumerate([q] + q.get("instances", [])):
            versions += 1
            if fmt == "numeric":
                errs, warns, status = check_numeric_entry({**v, "answer": q.get("answer")})
            elif fmt == "short":
                errs, warns, status = check_short({**v, "answer": q.get("answer")})
            elif fmt == "written":
                errs, warns, status = check_written(v)
            else:
                n = len(v.get("options", []))
                errs, warns, status = check_version(
                    v, q["kind"], min_options=n_options if generated else 2,
                    max_options=n_options if generated else analyse.MAX_OPTIONS, require_solution=generated,
                    correct_range=(2, max(2, n - 1)) if fmt == "multiple" else (1, 1))
            if q["kind"] == "numerical":
                numeric_versions += 1
                rec[status] += 1
            tag = f"{q['id']}" + (f" (version {k + 1})" if k else "")
            for e in errs:
                (arith_bad if "arithmetic" in e or "own solution" in e else struct).append(f"{tag}: {e}")
            if any(w in ("no worked solution", "no model answer for the tutor to mark against") for w in warns) and not k:
                no_solution.append(q["id"])
            for f in rules.check(v["prompt"], correct_text({**v, "answer": q.get("answer")})):
                (impossible if f["level"] == "error" else unusual).setdefault(q["id"], f"{tag}: {f['rule']}: {f['detail']}")
    check("Structure", f"Every version has a question and a key: choice questions have distinct options "
          f"({n_options} for generated questions, 2 to {analyse.MAX_OPTIONS} for imported ones) with exactly one "
          "correct (two or more for select-all), typed numbers a value, short answers an accepted wording; "
          "generated questions have a worked solution", len(struct), struct)
    check("Answer matches solution", "Where there is a worked solution, the marked answer appears in it, "
          "and the arithmetic written in it is re-computed independently", len(arith_bad), arith_bad)
    check("Physically possible", "No question or correct answer breaks a physical law (efficiency above 100%, "
          "power factor above 1, negative capacitance, ...)", len(impossible), impossible.values())
    check("Realistic values", "Values in the question and the correct answer are in a realistic range for what "
          "they describe (household supply 100 to 250 V, capacitors pF to mF, ...)", len(unusual),
          unusual.values(), level="warning")
    check("Worked solutions", "Imported questions carry a worked solution (students see it after a wrong answer); "
          "written questions carry a model answer for the tutor",
          len(no_solution), [f"{len(no_solution)} imported questions have no worked solution or model answer"]
          if no_solution else [], level="warning")

    # 5. Uniqueness.
    ids = [q["id"] for q in questions]
    dup_ids = sorted({i for i in ids if ids.count(i) > 1}) if len(set(ids)) != len(ids) else []
    seen, dup_prompts = {}, []
    for q in questions:
        a = q.get("answer") or {}
        key = signature(q["prompt"], [o["text"] for o in q["options"]], a.get("value"), a.get("accepted") or ())
        if key in seen:
            dup_prompts.append(f"{q['id']} repeats {seen[key]}")
        seen[key] = q["id"]
    check("No duplicates", "No two questions in the subject are the same", len(dup_ids) + len(dup_prompts),
          dup_ids + dup_prompts)

    # 6. Figures.
    missing = [f"{q['id']}: {q['media']}" for q in questions if q.get("media")
               and not os.path.isfile(media_source(sid, q["media"]))]
    check("Figures present", "Every figure a question refers to exists", len(missing), missing)

    # 7. Variants.
    no_inst = [q["id"] for q in questions if q["kind"] == "numerical" and q["source"] == "generated"
               and len(q.get("instances", [])) < 2]
    check("Variants available", "Every generated numerical question has re-computed alternate versions",
          len(no_inst), no_inst, level="warning")

    # 8. Topic coverage of the bank.
    by_id = {q["id"]: q for q in questions}
    cov, small, narrow, lopsided, syllabus_gaps = [], [], [], [], []
    for t, mt in zip(topics, m["topics"]):
        qs = [by_id[i] for i in t["questionIds"]]
        n = len(qs)
        concepts = {}
        for q in qs:
            concepts[q["concept"]] = concepts.get(q["concept"], 0) + 1
        gen_concepts = {c: k for c, k in concepts.items() if c not in ("conceptual", "imported")}
        top_share = max(gen_concepts.values()) / n if gen_concepts and n else 0
        if n < V["min_questions_per_topic"]:
            small.append(f"{t['title']}: {n} questions (needs {V['min_questions_per_topic']})")
        if len(concepts) < V["min_concepts_per_topic"]:
            narrow.append(f"{t['title']}: only {len(concepts)} question types")
        if top_share > V["max_concept_share"]:
            lopsided.append(f"{t['title']}: one question type is {round(top_share * 100)}% of the topic")
        items = []
        for s in mt.get("syllabus", []):
            kws = [k.lower() for k in s["keywords"]]
            hits = sum(1 for q in qs if any(
                k in (q["prompt"] + " " + q.get("explanation", "") + " " + " ".join(o["text"] for o in q["options"])).lower()
                for k in kws))
            items.append({"item": s["item"], "questions": hits})
            if hits < V["min_syllabus_hits"]:
                syllabus_gaps.append(f"{t['title']}: '{s['item']}' has {hits} question(s)")
        cov.append({"id": t["id"], "title": t["title"], "questions": n,
                    "numerical": sum(q["kind"] == "numerical" for q in qs),
                    "conceptual": sum(q["kind"] == "conceptual" for q in qs),
                    "imported": sum(q["source"].startswith("imported") for q in qs),
                    "question_types": len(concepts), "largest_type_share": round(top_share, 2),
                    "syllabus": items})
    check("Topic size", f"Every topic has at least {V['min_questions_per_topic']} questions", len(small), small)
    check("Variety within a topic", f"Every topic has at least {V['min_concepts_per_topic']} question types and none "
          f"exceeds {round(V['max_concept_share'] * 100)}% of the topic", len(narrow) + len(lopsided), narrow + lopsided,
          level="warning")
    check("Syllabus coverage", f"Every syllabus item has at least {V['min_syllabus_hits']} questions",
          len(syllabus_gaps), syllabus_gaps, level="warning")
    part = m.get("tests", {}).get("part_test_questions", 50)
    thin = [f"{c['title']}: {c['questions']} questions for a {part}-question Part Test" for c in cov if c["questions"] < 2 * part]
    check("Fresh retakes", f"Every topic holds at least twice the Part Test size ({2 * part}), so a retake is a different paper",
          len(thin), thin)

    # 9. Expert sign-off.
    counts = write_review_sheet(sid, topics, questions, load_reviews(sid))
    check("No rejected questions", "No question rejected by the subject expert is still in the bank",
          counts["rejected"], [f"{counts['rejected']} rejected in review.csv"])
    check("Expert sign-off", "Conceptual and imported questions are approved by the subject expert (review.csv)",
          counts["pending"], [f"{counts['pending']} awaiting sign-off, {counts['approved']} approved"],
          level="error" if V["require_expert_signoff"] else "warning")

    verdict = "PASS" if not errors else "FAIL"
    report = {
        "subject": sid, "title": m["title"], "status": m["status"], "version": m.get("version", ""),
        "contentHash": h1, "verdict": verdict,
        "totals": {"topics": len(topics), "questions": len(questions), "versions": versions,
                   "numerical": sum(q["kind"] == "numerical" for q in questions),
                   "conceptual": sum(q["kind"] == "conceptual" for q in questions),
                   "imported": sum(q["source"].startswith("imported") for q in questions),
                   "numeric_entry": sum(q.get("format") == "numeric" for q in questions),
                   "formats": dict(sorted(collections.Counter(format_of(q) for q in questions).items())),
                   "numerical_versions": numeric_versions,
                   "arithmetic_recomputed": rec["ok"], "arithmetic_not_machine_readable": rec["n/a"]},
        "review": counts, "checks": checks, "coverage": cov,
    }
    rdir = os.path.join(subject_dir(sid), "reports")
    os.makedirs(rdir, exist_ok=True)
    with open(os.path.join(rdir, "verification.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    with open(os.path.join(rdir, "verification.md"), "w", encoding="utf-8") as f:
        f.write(render_report(report))
    if not quiet:
        print(render_summary(report))
    return report, (m, topics, questions)


def render_summary(r):
    t = r["totals"]
    out = [f"\n{r['title']}  [{r['status']}, v{r['version']}]  bank {r['contentHash']}",
           f"  {t['topics']} topics, {t['questions']} questions, {t['versions']} versions "
           f"({t['numerical']} numerical, {t['conceptual']} conceptual, {t['imported']} imported, "
           f"{t['numeric_entry']} typed-answer)",
           f"  question types: " + ", ".join(f"{k} {v}" for k, v in t.get("formats", {}).items()),
           f"  arithmetic re-computed for {t['arithmetic_recomputed']} of {t['numerical_versions']} numerical versions"]
    for c in r["checks"]:
        mark = "PASS" if c["passed"] else ("FAIL" if c["level"] == "error" else "WARN")
        out.append(f"  [{mark}] {c['check']}" + ("" if c["passed"] else f"  ({c['failed']})"))
        for e in ([] if c["passed"] else c["examples"][:3]):
            out.append(f"         - {e}")
    out.append(f"  VERDICT: {r['verdict']}\n")
    return "\n".join(out)


def render_report(r):
    t = r["totals"]
    L = [f"# Verification report: {r['title']}", "",
         f"Verdict: **{r['verdict']}** · status {r['status']} · version {r['version']} · bank `{r['contentHash']}`", "",
         f"{t['topics']} topics · {t['questions']} questions · {t['versions']} versions including variants · "
         f"{t['numerical']} numerical, {t['conceptual']} conceptual, {t['imported']} imported, "
         f"{t['numeric_entry']} with a typed answer.", "",
         f"Arithmetic independently re-computed for {t['arithmetic_recomputed']} of {t['numerical_versions']} numerical "
         f"versions; the remaining {t['arithmetic_not_machine_readable']} have solutions written in words (or none) and "
         "are covered by the answer-in-solution check where a solution exists.", "",
         f"Expert review: {r['review']['approved']} approved, {r['review']['pending']} pending, {r['review']['rejected']} rejected.", "",
         "## Checks", "", "| Check | What it proves | Result |", "| --- | --- | --- |"]
    for c in r["checks"]:
        res = "Pass" if c["passed"] else f"{'FAIL' if c['level'] == 'error' else 'Warning'} ({c['failed']})"
        L.append(f"| {c['check']} | {c['what']} | {res} |")
    for c in r["checks"]:
        if not c["passed"]:
            L += ["", f"### {c['check']}", ""] + [f"- {e}" for e in c["examples"]]
    L += ["", "## Coverage by topic", "",
          "| Topic | Questions | Numerical | Conceptual | Imported | Question types | Largest type |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for c in r["coverage"]:
        L.append(f"| {c['title']} | {c['questions']} | {c['numerical']} | {c['conceptual']} | {c['imported']} | "
                 f"{c['question_types']} | {round(c['largest_type_share'] * 100)}% |")
    L += ["", "## Syllabus items", "", "| Topic | Syllabus item | Questions |", "| --- | --- | --- |"]
    for c in r["coverage"]:
        for s in c["syllabus"]:
            L.append(f"| {c['title']} | {s['item']} | {s['questions']} |")
    return "\n".join(L) + "\n"


# ───────────────────────── Syllabus: the topics of a subject ─────────────────────────

def read_syllabus(sid, path, replace=False):
    """Read a syllabus file into the subject's topics, syllabus items and draft keywords."""
    import syllabus
    sd = subject_dir(sid)
    with open(os.path.join(sd, "subject.json"), encoding="utf-8") as f:
        raw = json.load(f)
    if raw.get("topics") and not replace:
        sys.exit(f"{sid} already has {len(raw['topics'])} topics. Use --replace to read the syllabus again "
                 "(questions already sorted into topics keep their topic ids).")
    topics = syllabus.parse_syllabus(sources.read_lines(path))
    if not topics:
        sys.exit(f"No topics found in {path}. Each topic should be on its own line, e.g. "
                 "'Topic 2: Descriptive statistics (mean, median, standard deviation)'.")
    raw["topics"] = syllabus.manifest_topics(topics)
    save_manifest(sid, raw)
    print(f"\n{os.path.basename(path)} -> {len(topics)} topics in {os.path.relpath(os.path.join(sd, 'subject.json'), ROOT)}")
    for t in raw["topics"]:
        print(f"  {t['id']:4} {t['title']}")
        for s in t["syllabus"]:
            print(f"         - {s['item']}   [{', '.join(s['keywords'][:4])}]")
    print("\nThe keywords are a first draft: check them, since the coverage check counts questions by them.")


# ───────────────────────── Ingest: a new question set ─────────────────────────

def _slug(text, n=16):
    return re.sub(r"[^a-z0-9]+", "", text.lower())[:n] or "batch"


def ingest(sid, path, *, batch=None, topic=None, create_topics=False, replace=False, dry_run=False, out=None):
    """Read a question file, analyse every question, and write a review sheet + report."""
    if not os.path.isfile(path):
        sys.exit(f"No such file: {path}")
    m, topics, questions = generate(sid)
    subj = analyse.Subject(m, topics, questions)
    if topic and not subj.topic_named(topic) and not create_topics:
        sys.exit(f"--topic '{topic}' is not a topic of {sid}. Topics: " +
                 ", ".join(f"{t['id']} ({t['title']})" for t in topics))
    batch = _slug(batch or os.path.splitext(os.path.basename(path))[0])
    sd = subject_dir(sid)
    inbox = os.path.join(sd, "inbox", f"{batch}.csv")
    imported = os.path.join(sd, "imports", f"{batch}.csv")
    if not dry_run and not replace and (os.path.exists(inbox) or os.path.exists(imported)):
        sys.exit(f"Batch '{batch}' already exists ({os.path.relpath(inbox if os.path.exists(inbox) else imported, ROOT)}). "
                 "Use --batch NAME for a new batch, or --replace to analyse it again.")
    if replace and os.path.exists(imported):
        sys.exit(f"Batch '{batch}' has already been accepted into the bank; ingest it under another --batch name.")

    raw, preamble, ctx = sources.read_source(path)
    if not raw:
        sys.exit(f"No questions found in {path}. Questions should be numbered (1., Q1, Question 1) or, in a "
                 "spreadsheet, have a 'question' column and option columns.")

    # Figures from Word files: one PNG per question.
    work = None
    if dry_run:
        work = tempfile.mkdtemp(prefix="adhyan-ingest-")
        fig_dir = os.path.join(out or work, "media", batch)
    else:
        fig_dir = os.path.join(sd, "media", batch)
        if replace and os.path.isdir(fig_dir):
            shutil.rmtree(fig_dir)
    try:
        figs = sources.extract_figures(raw, ctx, fig_dir, batch)
    finally:
        if work and not out:
            shutil.rmtree(work, ignore_errors=True)
    media = {ref: f"{batch}/{name}" for ref, name in figs.items()}

    items, summary = analyse.analyse(subj, raw, batch=batch, id_prefix=m.get("id_prefix", sid.split("-")[0]),
                                     rules=rules_for(m), media=media, given_topic=topic, new_topics=create_topics)
    source = os.path.basename(path)
    report = analyse.render_report(m["title"], source, batch, summary, items, subj)

    if dry_run and not out:
        print(_ingest_console(source, batch, summary, items, None, None))
        return items, summary
    sheet_path = os.path.join(out, f"{batch}.csv") if dry_run else inbox
    rep_dir = out if dry_run else os.path.join(sd, "reports")
    os.makedirs(os.path.dirname(sheet_path), exist_ok=True)
    os.makedirs(rep_dir, exist_ok=True)
    analyse.write_sheet(items, sheet_path)
    rep_path = os.path.join(rep_dir, f"ingest-{batch}.md")
    with open(rep_path, "w", encoding="utf-8") as f:
        f.write(report)
    with open(os.path.join(rep_dir, f"ingest-{batch}.json"), "w", encoding="utf-8") as f:
        json.dump({"source": source, "batch": batch, "date": datetime.date.today().isoformat(),
                   "preamble": preamble[:6], **analyse.report_json(summary, items)}, f, ensure_ascii=False, indent=1)
    print(_ingest_console(source, batch, summary, items, sheet_path, rep_path, sid=None if dry_run else sid))
    return items, summary


def _ingest_console(source, batch, S, items, sheet, rep, sid=None):
    st = S["status"]
    L = [f"\n{source} -> batch '{batch}': {S['questions']} questions",
         f"  ready {st.get('ready', 0)} · fix {st.get('fix', 0)} · duplicate {st.get('duplicate', 0)} · "
         f"skip {st.get('skip', 0)}",
         "  " + ", ".join(f"{k} {v}" for k, v in sorted(S["format"].items())) + " | " +
         ", ".join(f"{k} {v}" for k, v in sorted(S["kind"].items())) +
         f" | figures {S['figures']} | topic needs a person: {S['uncertain_topics']}"]
    for lvl, t in S["batch_flags"]:
        L.append(f"  [{lvl.upper()}] {t}")
    import collections
    probs = collections.Counter(t.split(":")[0].split(" (")[0][:60] for it in items for l, t in it.flags
                                if l in ("error", "warning"))
    for k, v in probs.most_common(8):
        L.append(f"    {v:4}  {k}")
    if S["coverage"]:
        L.append("  adds to: " + "; ".join(f"{c['title'][:28]} +{c['ready']}" + (f" (+{c['fix']} to fix)" if c["fix"] else "")
                                           for c in S["coverage"]))
    if sheet:
        L += [f"  review sheet: {os.path.relpath(sheet, ROOT)}", f"  report:       {os.path.relpath(rep, ROOT)}"]
    if sid:
        L.append(f"  next: edit the sheet (status: ready / fix / duplicate / skip), then\n"
                 f"        python scripts/qbank/pipeline.py accept {sid} {batch}")
    return "\n".join(L) + "\n"


def accept(sid, batch):
    """Take the reviewed sheet into the bank: ready rows go to imports/, the rest stay or are dropped."""
    sd = subject_dir(sid)
    batch = _slug(batch)
    inbox = os.path.join(sd, "inbox", f"{batch}.csv")
    if not os.path.isfile(inbox):
        sys.exit(f"No batch '{batch}' in {os.path.relpath(os.path.dirname(inbox), ROOT)}")
    rows = analyse.read_sheet(inbox)
    m, topics, questions = generate(sid)
    subj = analyse.Subject(m, topics, questions)
    rules = rules_for(m)
    known = {t["id"] for t in m["topics"]}
    new_topics = {}
    for r in rows:
        tid, title = r.get("topic", "").strip(), r.get("topic_title", "").strip()
        if r["status"].strip().lower() == "ready" and tid not in known and re.fullmatch(r"t\d+", tid) and title:
            if new_topics.setdefault(tid, title) != title:
                sys.exit(f"Topic {tid} has two titles in the sheet: '{new_topics[tid]}' and '{title}'")

    ready = [r for r in rows if r["status"].strip().lower() == "ready"]
    waiting = [r for r in rows if r["status"].strip().lower() == "fix"]
    dropped = [r for r in rows if r["status"].strip().lower() in ("duplicate", "skip")]
    bad = [r for r in rows if r["status"].strip().lower() not in analyse.STATUSES]
    problems = []
    ids = [r["id"].strip() for r in ready]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        problems.append(f"{i}: the id is used twice in the sheet")
    bank_ids = {q["id"] for q in questions}
    for r in ready:
        if r["id"].strip() in bank_ids:
            problems.append(f"{r['id']}: this id is already in the bank")
        for e in analyse.check_row(r, subj, rules, known_topics=known | set(new_topics)):
            problems.append(f"{r['id']} ({r.get('source_ref', '')}): {e}")
    for r in bad:
        problems.append(f"{r['id']}: status '{r['status']}' must be ready, fix, duplicate or skip")
    if problems:
        print(f"\nNot accepted: {len(problems)} problem(s) in rows marked ready. Nothing was changed.")
        for p in problems[:40]:
            print("  - " + p)
        if len(problems) > 40:
            print(f"  ... and {len(problems) - 40} more")
        print("Fix them in the sheet (or set those rows to 'fix' to leave them for later), then run accept again.")
        sys.exit(1)
    if not ready:
        sys.exit("No rows are marked ready; nothing to accept.")

    if new_topics:
        for tid, title in sorted(new_topics.items(), key=lambda kv: int(kv[0][1:])):
            m["topics"].append({"id": tid, "title": title, "blurb": "", "syllabus": []})
            print(f"  created topic {tid}: {title} (add its syllabus items to subject.json)")
        saved = {k: v for k, v in m.items() if k != "verification"}
        with open(os.path.join(sd, "subject.json"), encoding="utf-8") as f:
            saved["verification"] = json.load(f).get("verification", {})
        save_manifest(sid, saved)

    os.makedirs(os.path.join(sd, "imports"), exist_ok=True)
    dest = os.path.join(sd, "imports", f"{batch}.csv")
    analyse_rows = ([r for r in analyse.read_sheet(dest)] if os.path.isfile(dest) else []) + ready
    with open(dest, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=analyse.SHEET, extrasaction="ignore")
        w.writeheader()
        w.writerows(analyse_rows)
    if waiting:
        with open(inbox, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=analyse.SHEET, extrasaction="ignore")
            w.writeheader()
            w.writerows(waiting)
    else:
        os.remove(inbox)
    log = os.path.join(sd, "reports", f"ingest-{batch}.json")
    if os.path.isfile(log):
        with open(log, encoding="utf-8") as f:
            data = json.load(f)
        data.setdefault("accepted", []).append({"date": datetime.date.today().isoformat(), "ready": len(ready),
                                                "dropped": [r["id"] for r in dropped],
                                                "left_in_inbox": [r["id"] for r in waiting]})
        with open(log, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"\nAccepted {len(ready)} question(s) into {os.path.relpath(dest, ROOT)}; "
          f"dropped {len(dropped)} (duplicate/skip)" +
          (f"; {len(waiting)} still marked 'fix' stay in the inbox" if waiting else "") + ".")
    print(f"Next: python scripts/qbank/pipeline.py verify {sid}   then   build {sid}")


def discard(sid, batch):
    sd = subject_dir(sid)
    batch = _slug(batch)
    inbox = os.path.join(sd, "inbox", f"{batch}.csv")
    if not os.path.isfile(inbox):
        sys.exit(f"No batch '{batch}' in the inbox")
    os.remove(inbox)
    accepted = os.path.isfile(os.path.join(sd, "imports", f"{batch}.csv"))
    if not accepted:
        shutil.rmtree(os.path.join(sd, "media", batch), ignore_errors=True)
        for ext in ("md", "json"):
            p = os.path.join(sd, "reports", f"ingest-{batch}.{ext}")
            if os.path.isfile(p):
                os.remove(p)
    print(f"Discarded batch '{batch}'" + (" (its accepted questions stay in imports/)" if accepted else "") + ".")


# ───────────────────────── Stage 3: export to the app ─────────────────────────

def _changes(old, new):
    o = {q["id"]: qhash(q) for q in old}
    n = {q["id"]: qhash(q) for q in new}
    return ([i for i in n if i not in o], [i for i in o if i not in n],
            [i for i in n if i in o and n[i] != o[i]])


def build(sid):
    report, (m, topics, questions) = verify(sid)
    if m["status"] == "published" and report["verdict"] != "PASS":
        sys.exit(f"NOT EXPORTED: '{sid}' is marked published but verification failed. "
                 "Fix the errors above, or set status to \"draft\" for a teacher-only preview.")
    os.makedirs(APP_DIR, exist_ok=True)
    out = os.path.join(APP_DIR, f"{sid}.json")
    previous = None
    if os.path.isfile(out):
        with open(out, encoding="utf-8") as f:
            previous = json.load(f)

    # Figures of imported questions -> public/content/<id>/
    pub = os.path.join(PUBLIC, "content", sid)
    shutil.rmtree(pub, ignore_errors=True)
    copied = 0
    for q in questions:
        url = q.get("media", "")
        if url.startswith(f"/content/{sid}/"):
            src = media_source(sid, url)
            dst = os.path.join(PUBLIC, *url.lstrip("/").split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            copied += 1

    app_manifest = {k: m[k] for k in ("id", "title", "subtitle", "subject", "description", "status", "version",
                                      "tests", "prices") if k in m}
    app_manifest["contentHash"] = report["contentHash"]
    app_manifest["verification"] = report["verdict"]
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"manifest": app_manifest, "topics": topics, "questions": questions}, f, ensure_ascii=False, indent=0)
    print(f"exported {len(questions)} questions -> {os.path.relpath(out, ROOT)}  ({os.path.getsize(out) // 1024} KB), "
          f"{copied} figure(s) -> public/content/{sid}/, status {m['status']}")

    if previous and previous["manifest"].get("contentHash") != report["contentHash"]:
        added, removed, changed = _changes(previous["questions"], questions)
        line = (f"- {datetime.date.today().isoformat()} · v{m.get('version', '')} · bank {report['contentHash']} · "
                f"{len(added)} added, {len(removed)} removed, {len(changed)} changed")
        log = os.path.join(subject_dir(sid), "reports", "changelog.md")
        new_file = not os.path.isfile(log)
        with open(log, "a", encoding="utf-8") as f:
            if new_file:
                f.write(f"# Changes to {m['title']}\n\n")
            f.write(line + "\n")
        print("  " + line[2:])
        if previous["manifest"].get("version") == m.get("version"):
            print(f"  NOTE: the questions changed but the version is still {m.get('version')}; "
                  "bump \"version\" in subject.json so students' results can be traced to a bank.")


# ───────────────────────── new / status ─────────────────────────

def new_subject(sid, title, subject):
    if not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", sid):
        sys.exit("Subject id must be lower-case words joined by hyphens, e.g. engineering-mechanics")
    dest = os.path.join(SUBJECTS, sid)
    if os.path.exists(dest):
        sys.exit(f"{dest} already exists")
    shutil.copytree(os.path.join(HERE, "template"), dest)
    mpath = os.path.join(dest, "subject.json")
    with open(mpath, encoding="utf-8") as f:
        m = json.load(f)
    m.update({"id": sid, "title": title, "subject": subject,
              "id_prefix": "".join(w[0] for w in sid.split("-"))[:4] or sid[:3]})
    with open(mpath, "w", encoding="utf-8", newline="\n") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Created {os.path.relpath(dest, ROOT)} (status: draft). Then either or both:\n"
          f"  a. Edit subject.json (topics + syllabus items) and write generators.py, or\n"
          f"  b. python scripts/qbank/pipeline.py ingest {sid} <paper.docx|pdf|csv|xlsx> --create-topics\n"
          f"     (topics are taken from the headings in the paper)\n"
          f"  then: verify {sid}  ->  build {sid}  (a draft is visible to teachers and admins only)")


def status():
    print(f"{'subject':38} {'status':10} {'version':8} {'questions':>9}  last verification")
    for sid in sorted(os.listdir(SUBJECTS)):
        if not os.path.isfile(os.path.join(SUBJECTS, sid, "subject.json")):
            continue
        m = load_manifest(sid)
        rp = os.path.join(SUBJECTS, sid, "reports", "verification.json")
        r = json.load(open(rp, encoding="utf-8")) if os.path.isfile(rp) else None
        exported = os.path.isfile(os.path.join(APP_DIR, f"{sid}.json"))
        print(f"{sid:38} {m['status']:10} {m.get('version', ''):8} {(r['totals']['questions'] if r else '-'):>9}  "
              f"{(r['verdict'] if r else 'never run')}{'' if exported else '  (not exported to the app)'}")
        inbox = os.path.join(SUBJECTS, sid, "inbox")
        for f in sorted(os.listdir(inbox)) if os.path.isdir(inbox) else []:
            if f.endswith(".csv"):
                rows = analyse.read_sheet(os.path.join(inbox, f))
                by = {}
                for r_ in rows:
                    by[r_["status"]] = by.get(r_["status"], 0) + 1
                print(f"    inbox: {f[:-4]:20} " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))


def main():
    ap = argparse.ArgumentParser(description="Adhyan content pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="scaffold a new subject")
    n.add_argument("id")
    n.add_argument("--title", required=True)
    n.add_argument("--subject", required=True)
    sy = sub.add_parser("syllabus", help="read a syllabus file into the subject's topics")
    sy.add_argument("id")
    sy.add_argument("file")
    sy.add_argument("--replace", action="store_true", help="replace topics the subject already has")
    g = sub.add_parser("ingest", help="analyse a question file and write a review sheet")
    g.add_argument("id")
    g.add_argument("file")
    g.add_argument("--batch", help="name for this set (default: from the file name)")
    g.add_argument("--topic", help="put every question in this topic (id or title)")
    g.add_argument("--create-topics", action="store_true", help="make topics from the file's headings")
    g.add_argument("--replace", action="store_true", help="analyse a batch that is still in the inbox again")
    g.add_argument("--dry-run", action="store_true", help="analyse only; change nothing in the subject")
    g.add_argument("--out", help="with --dry-run: write the sheet and report to this folder")
    for name, h in (("accept", "take a reviewed sheet into the bank"), ("discard", "drop a batch from the inbox")):
        p = sub.add_parser(name, help=h)
        p.add_argument("id")
        p.add_argument("batch")
    for name, h in (("verify", "generate and run every check"), ("build", "verify, then export to the app")):
        p = sub.add_parser(name, help=h)
        p.add_argument("id")
    sub.add_parser("status", help="list subjects and inboxes")
    a = ap.parse_args()
    if a.cmd == "new":
        new_subject(a.id, a.title, a.subject)
    elif a.cmd == "syllabus":
        read_syllabus(a.id, a.file, replace=a.replace)
    elif a.cmd == "ingest":
        ingest(a.id, a.file, batch=a.batch, topic=a.topic, create_topics=a.create_topics, replace=a.replace,
               dry_run=a.dry_run, out=a.out)
    elif a.cmd == "accept":
        accept(a.id, a.batch)
    elif a.cmd == "discard":
        discard(a.id, a.batch)
    elif a.cmd == "verify":
        report, _ = verify(a.id)
        sys.exit(0 if report["verdict"] == "PASS" else 1)
    elif a.cmd == "build":
        build(a.id)
    else:
        status()


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
