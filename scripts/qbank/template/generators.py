"""
Question generators for this subject. Optional: a subject can also be built
only from imported question sets (`pipeline.py ingest`).

TOPICS maps a topic id in subject.json to (title, numerical_fn, conceptual_fn):

  numerical_fn()   returns generated questions. Each generator draws random
                   values, COMPUTES the answer and writes the worked solution
                   from the same values, so the key cannot be wrong. The
                   pipeline re-runs it for the alternate value sets.
  conceptual_fn()  returns fixed questions (checked by the subject expert in
                   review.csv).

A full example is content/subjects/intro-electrical-engineering/generators.py.
"""
import os
import random
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(_ROOT, "scripts", "qbank"))
from lib import batch, cset, fmt, mcq  # noqa: E402


def example_numerical():
    def ohm():
        r, i = random.choice([2, 4, 5, 10]), random.choice([1, 2, 3])
        return mcq(f"A {r} Ω resistor carries {i} A. The voltage across it is:", fmt(r * i, "V"),
                   [fmt(r + i, "V"), fmt(round(r / i, 2), "V")], f"V = IR = {r}×{i} = {r * i} V.")
    return batch([ohm], 60)


def example_conceptual():
    return cset([
        # (question, [options], index of the correct option, solution)
        ("The SI unit of resistance is the:", ["volt", "ohm", "ampere", "watt"], 1, "Resistance is measured in ohms."),
    ])


# Fill in one entry per topic id from subject.json, e.g.
# TOPICS = {"t1": ("Topic 1 — Resistive circuits", example_numerical, example_conceptual)}
TOPICS = {}
