"""
Shared helpers for question generators (every subject uses these).

A generator is a zero-argument function that draws random values, COMPUTES the
answer from them, and returns `mcq(prompt, correct, wrongs, solution)`. Because
the answer is computed, never typed in, a numerical question cannot carry a
wrong key; the worked solution is built from the same values.
"""
import random
import re


def fmt(x, unit=""):
    """Format a number cleanly (drop trailing zeros)."""
    if abs(x - round(x)) < 1e-9:
        s = str(int(round(x)))
    else:
        # 3 decimals so displayed options match the round(v, 2|3) used in solutions
        s = f"{x:.3f}".rstrip("0").rstrip(".")
    return f"{s} {unit}".strip()


def _perturb(value_str, k):
    """Derive an extra numeric distractor by scaling the correct answer."""
    m = re.match(r"^(-?[\d.]+)\s*(.*)$", value_str)
    if not m:
        return None
    try:
        v = float(m.group(1))
    except ValueError:
        return None
    unit = m.group(2)
    factors = [2, 0.5, 1.5, 0.25, 3, 0.75, 4, 1.25, 5, 0.2]
    nv = v * factors[k % len(factors)]
    if nv == v:
        return None
    return fmt(round(nv, 3), unit)


def mcq(prompt, correct, wrongs, sol):
    """Build an MCQ: four distinct options with the correct one placed randomly."""
    opts = [correct]
    for w in wrongs:
        if w not in opts and len(opts) < 4:
            opts.append(w)
    k = 0
    while len(opts) < 4 and k < 40:      # top up with scaled numeric distractors
        cand = _perturb(correct, k)
        k += 1
        if cand and cand not in opts:
            opts.append(cand)
    if len(opts) < 4:                    # non-numeric fallback: drop the question
        return None
    random.shuffle(opts)
    return {"q": prompt, "options": opts, "answer": opts.index(correct), "sol": sol}


def uniq(gen, n, seen):
    """Call gen() until n unique-prompt questions are produced."""
    out = []
    tries = 0
    while len(out) < n and tries < n * 40:
        tries += 1
        item = gen()
        if item and item["q"] not in seen:
            seen.add(item["q"])
            item["gen"] = gen  # lets the app exporter re-run it for variants
            out.append(item)
    return out


def cset(items):
    return [{"q": q, "options": o, "answer": a, "sol": s} for (q, o, a, s) in items]


def batch(gens, target, _=0):
    """Round-robin the generators until `target` unique-prompt questions collected."""
    seen = set()
    out = []
    tries = 0
    while len(out) < target and tries < target * 120:
        for g in gens:
            if len(out) >= target:
                break
            item = g()
            if item and item["q"] not in seen:
                seen.add(item["q"])
                item["gen"] = g  # lets the app exporter re-run it for variants
                out.append(item)
        tries += 1
    return out


