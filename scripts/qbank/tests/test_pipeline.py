"""
Tests for the content pipeline.

    python -m unittest discover -s scripts/qbank/tests -v

The flow tests build a small throw-away subject in a temporary folder, ingest
fixtures/planted.txt (a paper with one planted problem per question), review
the sheet, accept it, verify and build, and check every step's result.
"""
import contextlib
import csv
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import analyse        # noqa: E402
import checks         # noqa: E402
import pipeline       # noqa: E402
import sources        # noqa: E402
from plausibility import Rules  # noqa: E402

PLANTED = os.path.join(HERE, "fixtures", "planted.txt")


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


# ───────────────────────── checks.py ─────────────────────────

class Recompute(unittest.TestCase):
    def status(self, s):
        return checks.recompute(s)[0]

    def test_correct_step(self):
        self.assertEqual(self.status("V = IR = 10×2 = 20 V"), "ok")

    def test_wrong_step(self):
        self.assertEqual(self.status("V = IR = 10×3 = 33 V"), "mismatch")

    def test_an_equation_is_not_an_evaluation(self):
        self.assertEqual(self.status("KCL: in = out ⇒ 7+5 = 11+x ⇒ x = 1 A."), "n/a")

    def test_remark_after_the_value(self):
        self.assertEqual(self.status("Z₁₁ = (series + shunt) = 8 + 16 = 24 Ω (port 2 open)."), "ok")
        self.assertEqual(self.status("Z₁₁ = (series + shunt) = 8 + 16 = 25 Ω (port 2 open)."), "mismatch")

    def test_fractions_and_unit_prefixes(self):
        self.assertEqual(self.status("E = ½CV² = ½×4×10² = 200 J."), "ok")
        self.assertEqual(self.status("I = 5/1000 = 5 mA"), "ok")
        self.assertEqual(self.status("MMF = N·I = 1000×1 = 1000 ampere-turns."), "ok")


class Duplicates(unittest.TestCase):
    def test_notation_does_not_hide_a_duplicate(self):
        same = [("Find V_x for the circuit shown in Figure 5.", "Find Vx for the circuit shown in Figure 5."),
                ("The voltage is 25 V at t₀ = 0.", "The voltage is 25 V at t0 = 0."),
                ("Norton’s theorem is the dual of:", "Norton's theorem is the dual of:")]
        for a, b in same:
            self.assertEqual(checks.signature(a, ["20 cos (500t – 30°) V", "Power,", "−2A"]),
                             checks.signature(b, ["20 cos (500t – 30o) V", "Power", "-2 A"]))

    def test_different_values_are_not_duplicates(self):
        self.assertNotEqual(checks.signature("A 5 Ω resistor carries 2 A.", ["10 V", "7 V"]),
                            checks.signature("A 5 Ω resistor carries 3 A.", ["15 V", "8 V"]))


class NumericEntry(unittest.TestCase):
    def test_loose_tolerance_is_a_warning(self):
        e, w, _ = checks.check_numeric_entry({"prompt": "p", "answer": {"value": 0.395, "tolerance": 0.095}})
        self.assertEqual(e, [])
        self.assertTrue(any("more than 20%" in x for x in w))

    def test_answer_must_follow_from_its_solution(self):
        e, _, status = checks.check_numeric_entry(
            {"prompt": "p", "answer": {"value": 36}, "explanation": "P = I²R = 3²×4 = 34 W"})
        self.assertEqual(status, "mismatch")
        self.assertTrue(any("does not appear" in x for x in e))

    def test_missing_value(self):
        e, _, _ = checks.check_numeric_entry({"prompt": "p", "answer": {"value": None}})
        self.assertIn("no answer value", e)


# ───────────────────────── plausibility.py ─────────────────────────

class Plausibility(unittest.TestCase):
    rules = Rules()

    def rules_hit(self, prompt, answer):
        return [(f["level"], f["rule"]) for f in self.rules.check(prompt, answer)]

    def test_given_condition_is_not_the_answer(self):
        self.assertEqual(self.rules_hit("Its voltage regulation at power factor of 0.6 lagging will be", "4.4%"), [])

    def test_answer_to_the_asked_quantity(self):
        self.assertEqual(self.rules_hit("A load draws 10 A at 230 V and 1.5 kW. The power factor is", "1.2"),
                         [("error", "Power factor lies between 0 and 1")])
        self.assertEqual(self.rules_hit("A load draws 10 A at 230 V and 1.5 kW. The power factor is", "0.65"), [])

    def test_impossible_value_in_the_question(self):
        self.assertEqual(self.rules_hit("A motor with an efficiency of 105% draws 10 A. The output is", "2 kW"),
                         [("error", "Efficiency cannot exceed 100%")])

    def test_context_and_typical_ranges(self):
        self.assertIn(("warning", "Household supply voltage"),
                      self.rules_hit("A household supply of 2,300 V feeds a heater. The current is", "10 A"))
        self.assertEqual(self.rules_hit("A 4 F capacitor is charged to 10 V. The energy is", "200 J"),
                         [("warning", "Unusual capacitance")])
        self.assertEqual(self.rules_hit("A 4 µF capacitor is charged to 10 V. The energy is", "200 µJ"), [])

    def test_negative_inductance(self):
        self.assertEqual(self.rules_hit("A coil of −5 mH carries 2 A. The energy stored is", "10 mJ"),
                         [("error", "inductance cannot be negative")])


# ───────────────────────── sources.py ─────────────────────────

class Readers(unittest.TestCase):
    def test_planted_paper(self):
        qs, pre, _ = sources.read_source(PLANTED)
        self.assertEqual([q.number for q in qs], list(range(1, 11)))
        self.assertEqual(pre[0], "Practice paper with planted problems (used by test_pipeline.py)")
        q1 = qs[0]
        self.assertEqual(q1.options, ["5 V", "20 V", "12 V", "8 V"])
        self.assertEqual(q1.answer, 1)
        self.assertEqual(q1.explanation, "V = IR = 10×2 = 20 V")
        self.assertEqual(q1.topic_label, "Resistive circuits")
        self.assertIsNone(qs[4].answer)                                  # Q5: no answer
        q6 = qs[5]
        self.assertEqual((q6.options, q6.answer_value, q6.answer_unit, q6.tolerance), ([], 2.0, "A", 0.1))
        self.assertTrue(any("disagree" in i for i in qs[8].issues))     # Q9: tolerance vs range
        self.assertEqual((qs[9].options, qs[9].answer_value), ([], None))  # Q10: written answer

    def write(self, name, text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return p

    def test_answer_key_and_disagreement(self):
        p = self.write("key.txt", "Q1. First?\nA. one\nB. two *\nC. three\nD. four\n\n"
                                  "Q2. Second?\n(a) x (b) y (c) z (d) w\nAnswer: C\n\nAnswer key\n1. B   2. D\n")
        qs, _, _ = sources.read_source(p)
        self.assertEqual(qs[0].answer, 1)                   # key and star agree
        self.assertEqual(qs[0].issues, [])
        self.assertEqual(qs[1].answer, 2)                   # the answer line wins ...
        self.assertTrue(any("disagree" in i for i in qs[1].issues))   # ... and the clash is reported

    def test_spreadsheet_with_answer_as_text(self):
        p = self.write("set.csv", "Question,Option A,Option B,Option C,Option D,Correct Answer,Topic\n"
                                  "Unit of resistance?,volt,ohm,ampere,watt,ohm,t1\n"
                                  "How many joules in 1 Wh?,3600,60,1000,1,A,t1\n")
        qs, _, _ = sources.read_source(p)
        self.assertEqual([q.answer for q in qs], [1, 0])
        self.assertEqual(qs[0].topic, "t1")


TYPES = os.path.join(HERE, "fixtures", "types.txt")


class QuestionTypes(unittest.TestCase):
    def write(self, text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = os.path.join(d, "paper.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def test_every_type_is_recognised(self):
        qs, _, _ = sources.read_source(TYPES)
        by = {q.ref: q for q in qs}
        self.assertEqual(by["Q1"].answers, [0, 2])
        self.assertEqual((by["Q2"].options, by["Q2"].answer), (["True", "False"], 1))
        self.assertEqual(by["Q3"].accepted, ["median", "the median"])
        self.assertTrue(by["Q4"].explanation.startswith("Variance is the average"))
        self.assertEqual((by["Q5"].answer_value, by["Q5"].tolerance), (8.0, 0.01))
        self.assertEqual(by["Q6"].answer, 0)
        self.assertEqual([analyse.question_format(by[f"Q{i}"]) for i in range(1, 7)],
                         ["multiple", "true_false", "short", "written", "numeric", "single"])
        self.assertEqual(by["Q1"].topic_label, "Topic 2")

    def test_question_and_answer_document(self):
        """Like a teacher's Q&A notes: each question followed by its written answer, no options anywhere."""
        qs, _, _ = sources.read_source(self.write(
            "Topic 1\n1. What is variance?\nVariance measures how far the data points spread out from the mean.\n"
            "2. Define the median.\nThe median is the middle value when the data are put in order.\n"
            "3. Find the population variance of 5, 7 and 9.\nMean = (5 + 7 + 9) / 3 = 7\n"
            "Variance = (4 + 0 + 4) / 3 = 2.67\nThus, the variance is 2.67\n"))
        self.assertEqual([q.prompt for q in qs], ["What is variance?", "Define the median.",
                                                  "Find the population variance of 5, 7 and 9."])
        self.assertTrue(qs[0].explanation.startswith("Variance measures"))
        self.assertEqual([analyse.question_format(q) for q in qs], ["written", "written", "numeric"])
        self.assertEqual((qs[2].answer_value, qs[2].value_from), (2.67, "end of the worked solution"))

    def test_question_paper_keeps_its_stems(self):
        """In a paper, lines after the first one are more of the question, not an answer."""
        qs, _, _ = sources.read_source(self.write(
            "1. A circuit has the following values:\nR = 10 Ω and I = 2 A.\nWhat is the voltage?\n"
            "(A) 20 V (B) 5 V (C) 12 V (D) 8 V\nAnswer: A\n\n"
            "2. Find the current in amperes.\nGiven V = 10 V and R = 5 Ω.\nAnswer: 2 A\n"))
        self.assertEqual(qs[0].prompt, "A circuit has the following values: R = 10 Ω and I = 2 A. What is the voltage?")
        self.assertEqual((qs[1].prompt, qs[1].answer_value), ("Find the current in amperes. Given V = 10 V and R = 5 Ω.", 2.0))

    def test_sheet_rows_become_bank_questions(self):
        row = {"id": "x-1", "question": "Which are measures of spread?", "format": "multiple", "answer": "A, C",
               "option_a": "Range", "option_b": "Mean", "option_c": "Standard deviation", "option_d": "Mode"}
        q = analyse.row_question(row)
        self.assertEqual([o["correct"] for o in q["options"]], [True, False, True, False])
        self.assertEqual(q["format"], "multiple")
        q = analyse.row_question({"id": "x-2", "question": "The middle value is the ____.", "format": "short",
                                  "answer": "median", "accepted": "the median | middle value"})
        self.assertEqual(q["answer"], {"accepted": ["median", "the median", "middle value"]})
        q = analyse.row_question({"id": "x-3", "question": "Define variance.", "format": "written",
                                  "explanation": "The average squared deviation from the mean."})
        self.assertEqual((q["format"], q["options"]), ("written", []))
        self.assertEqual(analyse.check_question(q), ([], []))


# ───────────────────────── The whole flow on a throw-away subject ─────────────────────────

MANIFEST = {
    "id": "demo", "title": "Demo Circuits", "subtitle": "", "subject": "Electrical", "description": "",
    "status": "draft", "version": "0.1.0", "id_prefix": "demo", "seed": 1,
    "tests": {"part_test_questions": 2}, "prices": {},
    "verification": {"min_questions_per_topic": 3, "require_expert_signoff": False},
    "topics": [
        {"id": "t1", "title": "Resistive Circuits", "blurb": "Ohm's law and power in resistors.",
         "syllabus": [{"item": "Ohm's law", "keywords": ["resistor", "ohm"]},
                      {"item": "Power in resistors", "keywords": ["power dissipated", "watt"]}]},
        {"id": "t2", "title": "Inductors and Capacitors", "blurb": "Energy storage elements.",
         "syllabus": [{"item": "Inductors", "keywords": ["inductor", "inductance", "magnetic field"]},
                      {"item": "Capacitors", "keywords": ["capacitor", "capacitance", "electric field"]}]},
    ],
}
BANK = [
    {"id": "demo-b1", "topic": "t1", "prompt": "A 5 Ω resistor carries 2 A. The voltage across it is:",
     "options": ["10 V", "2.5 V", "7 V", "3 V"], "answer": 0, "explanation": "V = IR = 5×2 = 10 V", "kind": "numerical"},
    {"id": "demo-b2", "topic": "t1", "prompt": "The power dissipated in a 2 Ω resistor carrying 3 A is:",
     "options": ["18 W", "6 W", "12 W", "9 W"], "answer": 0, "explanation": "P = I²R = 3²×2 = 18 W", "kind": "numerical"},
    {"id": "demo-b3", "topic": "t1", "prompt": "Ohm's law relates voltage, current and:",
     "options": ["resistance", "power", "energy", "charge"], "answer": 0, "explanation": "V = IR."},
    {"id": "demo-b4", "topic": "t2", "prompt": "An inductor stores energy in its:",
     "options": ["magnetic field", "electric field", "resistance", "insulation"], "answer": 0,
     "explanation": "W = ½LI², stored in the magnetic field."},
    {"id": "demo-b5", "topic": "t2", "prompt": "A capacitor stores energy in its:",
     "options": ["electric field", "magnetic field", "resistance", "core"], "answer": 0,
     "explanation": "W = ½CV², stored in the electric field."},
    {"id": "demo-b6", "topic": "t2", "prompt": "The unit of inductance is the:",
     "options": ["henry", "farad", "ohm", "tesla"], "answer": 0, "explanation": "Inductance is measured in henry."},
]


class Flow(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="adhyan-test-")
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.saved = (pipeline.SUBJECTS, pipeline.APP_DIR, pipeline.PUBLIC)
        pipeline.SUBJECTS = os.path.join(self.root, "subjects")
        pipeline.APP_DIR = os.path.join(self.root, "app")
        pipeline.PUBLIC = os.path.join(self.root, "public")
        self.addCleanup(self.restore)
        self.sd = os.path.join(pipeline.SUBJECTS, "demo")
        os.makedirs(os.path.join(self.sd, "imports"))
        with open(os.path.join(self.sd, "subject.json"), "w", encoding="utf-8") as f:
            json.dump(MANIFEST, f)
        with open(os.path.join(self.sd, "imports", "bank.json"), "w", encoding="utf-8") as f:
            json.dump(BANK, f, ensure_ascii=False)

    def restore(self):
        pipeline.SUBJECTS, pipeline.APP_DIR, pipeline.PUBLIC = self.saved

    def sheet(self):
        return analyse.read_sheet(os.path.join(self.sd, "inbox", "planted.csv"))

    def save(self, rows):
        with open(os.path.join(self.sd, "inbox", "planted.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=analyse.SHEET)
            w.writeheader()
            w.writerows(rows)

    def test_ingest_review_accept_verify_build(self):
        quiet(pipeline.ingest, "demo", PLANTED, batch="planted")
        rows = self.sheet()
        status = {r["source_ref"]: r["status"] for r in rows}
        flags = {r["source_ref"]: r["flags"] for r in rows}
        self.assertEqual(status, {"Q1": "ready", "Q2": "fix", "Q3": "fix", "Q4": "fix", "Q5": "fix", "Q6": "ready",
                                  "Q7": "duplicate", "Q8": "skip", "Q9": "fix", "Q10": "fix"})
        self.assertIn("same question type as demo-b1", flags["Q1"])
        self.assertIn("arithmetic in the solution does not check out", flags["Q2"])
        self.assertIn("Household supply voltage", flags["Q3"])
        self.assertIn("Efficiency cannot exceed 100%", flags["Q4"])
        self.assertIn("no answer found", flags["Q5"])
        self.assertIn("the heading puts this in 'Resistive Circuits', but it reads like 'Inductors and Capacitors'",
                      flags["Q5"])
        self.assertIn("repeats Q1 of this file", flags["Q7"])
        self.assertIn("does not look like Demo Circuits", flags["Q8"])
        self.assertIn("disagree", flags["Q9"])
        self.assertIn("no model answer for the tutor", flags["Q10"])          # a written answer, tutor-marked
        self.assertEqual({r["source_ref"]: r["format"] for r in rows}["Q10"], "written")
        by = {r["source_ref"]: r for r in rows}
        self.assertEqual((by["Q1"]["topic"], by["Q6"]["topic"]), ("t1", "t1"))
        self.assertEqual((by["Q6"]["format"], by["Q6"]["answer"], by["Q6"]["unit"], by["Q6"]["tolerance"]),
                         ("numeric", "2", "A", "0.1"))
        self.assertTrue(os.path.isfile(os.path.join(self.sd, "reports", "ingest-planted.md")))

        # A row marked ready without fixing it is refused, and nothing changes.
        by["Q2"]["status"] = "ready"
        self.save(rows)
        with self.assertRaises(SystemExit):
            quiet(pipeline.accept, "demo", "planted")
        self.assertFalse(os.path.exists(os.path.join(self.sd, "imports", "planted.csv")))

        # The reviewer fixes Q2 and Q5, drops Q9, and leaves Q3, Q4 and Q10 for later.
        by["Q2"]["explanation"] = "V = IR = 10×3 = 30 V"
        by["Q5"].update(answer="B", status="ready", topic="t2")
        by["Q9"]["status"] = "skip"
        self.save(rows)
        quiet(pipeline.accept, "demo", "planted")
        accepted = analyse.read_sheet(os.path.join(self.sd, "imports", "planted.csv"))
        self.assertEqual(sorted(r["source_ref"] for r in accepted), ["Q1", "Q2", "Q5", "Q6"])
        self.assertEqual(sorted(r["source_ref"] for r in self.sheet()), ["Q10", "Q3", "Q4"])

        # A figure for Q1, then verify and build.
        os.makedirs(os.path.join(self.sd, "media", "planted"))
        shutil.copyfile(PLANTED, os.path.join(self.sd, "media", "planted", "q1.png"))   # any file will do
        for r in accepted:
            if r["source_ref"] == "Q1":
                r["media"] = "planted/q1.png"
        with open(os.path.join(self.sd, "imports", "planted.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=analyse.SHEET)
            w.writeheader()
            w.writerows(accepted)
        report, (m, topics, questions) = quiet(pipeline.verify, "demo")
        failed = {c["check"] for c in report["checks"] if not c["passed"] and c["level"] == "error"}
        self.assertEqual(failed, set(), report["checks"])
        self.assertEqual(report["totals"]["numeric_entry"], 1)
        quiet(pipeline.build, "demo")
        with open(os.path.join(pipeline.APP_DIR, "demo.json"), encoding="utf-8") as f:
            exported = json.load(f)
        q6 = next(q for q in exported["questions"] if q.get("format") == "numeric")
        self.assertEqual(q6["answer"], {"value": 2.0, "unit": "A", "tolerance": 0.1})
        q1 = next(q for q in exported["questions"] if q["id"] == by["Q1"]["id"])
        self.assertEqual(q1["media"], "/content/demo/planted/q1.png")
        self.assertTrue(os.path.isfile(os.path.join(pipeline.PUBLIC, "content", "demo", "planted", "q1.png")))
        self.assertEqual([len(t["questionIds"]) for t in topics], [3 + 3, 3 + 1])

        # Ingesting the same paper again finds what is now in the bank (Q2 too: the same question,
        # whose solution was fixed on the way in), and what is still waiting (Q3) is not a duplicate.
        quiet(pipeline.discard, "demo", "planted")
        items, _ = quiet(pipeline.ingest, "demo", PLANTED, batch="again", dry_run=True)
        again = {it.ref: it.status for it in items}
        self.assertEqual([again[k] for k in ("Q1", "Q2", "Q5", "Q6", "Q3")],
                         ["duplicate", "duplicate", "duplicate", "duplicate", "fix"])

    def test_new_subject_from_a_paper(self):
        quiet(pipeline.new_subject, "fresh-subject", "Fresh Subject", "Electrical")
        quiet(pipeline.ingest, "fresh-subject", PLANTED, batch="first", create_topics=True)
        rows = analyse.read_sheet(os.path.join(pipeline.SUBJECTS, "fresh-subject", "inbox", "first.csv"))
        self.assertEqual({(r["topic"], r["topic_title"]) for r in rows}, {("t1", "Resistive circuits")})
        for r in rows:
            r["status"] = "ready" if r["source_ref"] in ("Q1", "Q6") else "skip"
        with open(os.path.join(pipeline.SUBJECTS, "fresh-subject", "inbox", "first.csv"), "w",
                  encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=analyse.SHEET)
            w.writeheader()
            w.writerows(rows)
        quiet(pipeline.accept, "fresh-subject", "first")
        m = pipeline.load_manifest("fresh-subject")
        self.assertEqual([(t["id"], t["title"]) for t in m["topics"]], [("t1", "Resistive circuits")])
        self.assertEqual((m["status"], m["id_prefix"]), ("draft", "fs"))
        _, topics, questions = pipeline.generate("fresh-subject")
        self.assertEqual([q["id"] for q in questions], ["fs-first-001", "fs-first-006"])

    def test_off_subject_file(self):
        p = os.path.join(self.root, "maths.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("1. Let X be a Poisson random variable with mean 2. Find the variance of X.\n"
                    "2. Find the maximum likelihood estimator of the mean of a normal sample.\n"
                    "3. The probability density of a uniform random variable on the interval from 0 to 1 is:\n")
        items, summary = quiet(pipeline.ingest, "demo", p, dry_run=True)
        self.assertEqual({it.status for it in items}, {"skip"})
        self.assertTrue(any(level == "error" for level, _ in summary["batch_flags"]))


class RealSubject(unittest.TestCase):
    """The Introduction to Electrical Engineering subject as it is in the repository."""

    def test_generate_is_reproducible_and_complete(self):
        m, t1, q1 = pipeline.generate("intro-electrical-engineering")
        _, t2, q2 = pipeline.generate("intro-electrical-engineering")
        self.assertEqual(pipeline.content_hash(t1, q1), pipeline.content_hash(t2, q2))
        ids = {q["id"] for q in q1}
        self.assertTrue({f"ell100-q{n}" for n in range(1, 67)} <= ids)
        self.assertEqual(sum(len(t["questionIds"]) for t in t1), len(q1))
        missing = [q["media"] for q in q1 if q.get("media")
                   and not os.path.isfile(pipeline.media_source("intro-electrical-engineering", q["media"]))]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
