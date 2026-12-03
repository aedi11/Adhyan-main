"""
Checks shared by `verify` (the whole bank) and `ingest` (a new question set).

Everything here is deterministic: no AI, no network. A check either proves
something about a question (structure, the arithmetic in its solution) or
flags it for a person to look at.
"""
import ast
import hashlib
import json
import math
import re

NUM = re.compile(r"-?\d+(?:\.\d+)?")


def norm(s):
    return re.sub(r"\s+", " ", str(s).replace("−", "-")).strip().lower()


_PLAIN_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁻₋⁺₊’‘`´", "01234567890123456789--++''''")


def fold_notation(s):
    """
    Ignore notation that does not change a question: V_x / Vx, t₀ / t0, e^-6t / e-6t,
    30° / 30o, curly / straight apostrophes, the minus sign.
    """
    t = str(s).translate(_PLAIN_DIGITS).replace("−", "-").replace("_", "").replace("^", "")
    return re.sub(r"(?<=\d)\s*[°º]|(?<=\d)o\b", "", t)


def canon(s):
    """Text for duplicate detection: notation folded, spacing, case and trailing punctuation ignored."""
    return re.sub(r"\s+", " ", fold_notation(s)).strip().strip(".,;:").lower()


def parse_numeric(text):
    """'12.5 Ω' -> (12.5, 'Ω'); None when the text is not a number (with an optional unit)."""
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*(.*?)\s*$", str(text).replace("−", "-"))
    return (float(m.group(1)), m.group(2)) if m else None


def decimals(numstr):
    return len(numstr.split(".")[1]) if "." in numstr else 0


# ───────────────────────── Independent re-computation ─────────────────────────

_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Add, ast.Sub, ast.Mult,
            ast.Div, ast.Pow, ast.USub, ast.UAdd, ast.Call, ast.Name, ast.Load)


def safe_eval(expr):
    """Evaluate plain arithmetic only (numbers, + - * / **, sqrt, pi)."""
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ValueError("not arithmetic")
        if isinstance(node, ast.Name) and node.id not in ("sqrt", "pi"):
            raise ValueError("name")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id == "sqrt"):
            raise ValueError("call")
    return eval(compile(tree, "<expr>", "eval"), {"__builtins__": {}}, {"sqrt": math.sqrt, "pi": math.pi})


def to_python(seg):
    """Turn a written expression ('4²×5', '(5×10)/(5+10)', '2π×50×0.1') into Python."""
    s = seg.strip().rstrip(".")
    s = (s.replace("−", "-").replace("×", "*").replace("·", "*").replace("÷", "/")
           .replace("²", "**2").replace("³", "**3").replace("π", "pi").replace("^", "**")
           .replace("½", "(1/2)").replace("¼", "(1/4)"))
    s = re.sub(r"√\s*\(", "sqrt(", s)
    s = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", s)
    s = re.sub(r"(\d|\))\s*(pi|sqrt|\()", r"\1*\2", s)      # implicit multiplication
    s = re.sub(r"(pi|\))\s*(\d)", r"\1*\2", s)
    return s


def recompute(solution):
    """
    Independently re-do the arithmetic written in a worked solution.

    Finds the last step written as `<arithmetic> = <value>`, evaluates the
    arithmetic with a safe evaluator and compares it with the printed value.
    A step whose right-hand side is not a plain value with an optional unit
    (an equation such as `7+5 = 11+x`) is not an evaluation and is skipped.
    Returns ("ok" | "mismatch" | "n/a", detail).
    """
    segs = re.split(r"=|≈", solution)
    for i in range(len(segs) - 2, -1, -1):
        expr = to_python(segs[i].split(":")[-1].split(";")[-1].split("⇒")[-1])
        if not re.search(r"[*/+]|\*\*|sqrt|\d\s*-\s*\d", expr) or re.search(r"[A-Za-z_]", re.sub(r"sqrt|pi", "", expr)):
            continue
        rhs = re.split(r"⇒|;|,\s", segs[i + 1])[0].replace("−", "-")
        rhs = re.sub(r"\s\(.*$", "", rhs).strip().rstrip(".")          # drop a remark: "24 Ω (port 2 open)"
        m = re.match(r"^(-?\d+(?:\.\d+)?)(.*)$", rhs)
        if not m or re.search(r"[+*×÷^()=]|\d|(?<![A-Za-z])-|-(?![A-Za-z])", m.group(2)):
            continue
        try:
            got = float(safe_eval(expr))
        except Exception:
            continue
        want = float(m.group(1))
        tol = max(0.5 * 10 ** -decimals(m.group(1)), 0.006 * abs(want)) + 1e-9
        for scale in (1, 100, 1000, 1e6, 0.001, 1e-6, 0.01):   # %, milli/kilo/micro units
            if abs(got * scale - want) <= tol:
                return "ok", ""
        return "mismatch", f"{segs[i].strip()} gives {got:.6g}, the solution says {m.group(1)}"
    return "n/a", ""


# ───────────────────────── One version of a question ─────────────────────────

FORMATS = ("single", "multiple", "true_false", "numeric", "short", "written")
FORMAT_ALIASES = {"mcq": "single", "open": "written", "": "single", "tf": "true_false", "true/false": "true_false",
                  "fill_blank": "short", "fill in the blank": "short", "short answer": "short", "integer": "numeric",
                  "select all": "multiple", "descriptive": "written", "long answer": "written"}


def format_of(q):
    """The question type of a bank question (questions without one are single choice)."""
    f = str(q.get("format") or "").strip().lower()
    return FORMAT_ALIASES.get(f, f) if FORMAT_ALIASES.get(f, f) in FORMATS else "single"


def check_version(v, kind, *, min_options=4, max_options=4, require_solution=True, correct_range=(1, 1)):
    """
    Checks on one concrete version of a choice question (single choice, select all, true/false).
    Returns (errors, warnings, recompute_status).
    """
    errs, warns = [], []
    opts = v.get("options", [])
    if not v.get("prompt", "").strip():
        errs.append("empty question text")
    if not v.get("explanation", "").strip():
        (errs if require_solution else warns).append("no worked solution")
    if not (min_options <= len(opts) <= max_options):
        want = f"{min_options}" if min_options == max_options else f"{min_options} to {max_options}"
        errs.append(f"has {len(opts)} options, expected {want}")
    correct = [o for o in opts if o.get("correct")]
    lo, hi = correct_range
    if not (lo <= len(correct) <= hi):
        want = f"exactly {lo}" if lo == hi else f"{lo} to {hi}"
        errs.append(f"{len(correct)} options marked correct, expected {want}")
    seen = set()
    for o in opts:
        if not str(o.get("text", "")).strip():
            errs.append("an option is empty")
            continue
        p = parse_numeric(o["text"])
        key = (round(p[0], 9), norm(p[1])) if p else norm(o["text"])
        if key in seen:
            errs.append(f"duplicate option '{o['text']}'")
        seen.add(key)
    status = "n/a"
    if kind == "numerical" and len(correct) == 1 and v.get("explanation"):
        p = parse_numeric(correct[0]["text"])
        if p:
            want = p[0]
            nums = [float(x) for x in NUM.findall(v["explanation"].replace("−", "-"))]
            tol = 0.011 * abs(want) + 0.011
            if not any(abs(x - want) <= tol for x in nums):
                errs.append(f"marked answer {correct[0]['text']} does not appear in its own solution")
        status, detail = recompute(v["explanation"])
        if status == "mismatch":
            errs.append("arithmetic in the solution does not check out: " + detail)
    return errs, warns, status


def check_numeric_entry(v, *, require_solution=False, max_tolerance_share=0.2):
    """
    Checks on a numeric-entry question (the student types a number; no options).
    v = {"prompt", "answer": {"value", "unit", "tolerance"}, "explanation"}.
    Returns (errors, warnings, recompute_status).
    """
    errs, warns = [], []
    if not v.get("prompt", "").strip():
        errs.append("empty question text")
    a = v.get("answer") or {}
    val, tol = a.get("value"), a.get("tolerance")
    if val is None:
        errs.append("no answer value")
    if tol is not None:
        if tol < 0:
            errs.append("tolerance cannot be negative")
        elif val not in (None, 0) and tol > max_tolerance_share * abs(val):
            warns.append(f"tolerance ±{tol:g} is more than {round(max_tolerance_share * 100)}% of the answer {val:g}, "
                         "so clearly wrong answers would be accepted")
    expl = v.get("explanation", "").strip()
    if not expl:
        (errs if require_solution else warns).append("no worked solution")
    status = "n/a"
    if val is not None and expl:
        nums = [float(x) for x in NUM.findall(expl.replace("−", "-"))]
        near = max(tol or 0, 0.011 * abs(val) + 0.011)
        if not any(abs(x - val) <= near for x in nums):
            errs.append(f"the answer {val:g} does not appear in its own solution")
        status, detail = recompute(expl)
        if status == "mismatch":
            errs.append("arithmetic in the solution does not check out: " + detail)
    return errs, warns, status


def check_short(v):
    """A typed word or phrase: at least one accepted answer, each short enough to type."""
    errs, warns = [], []
    if not v.get("prompt", "").strip():
        errs.append("empty question text")
    accepted = [a for a in ((v.get("answer") or {}).get("accepted") or []) if str(a).strip()]
    if not accepted:
        errs.append("no accepted answer")
    for a in accepted:
        if len(str(a).split()) > 6:
            warns.append(f"accepted answer '{str(a)[:40]}' is long; students must type the same words")
    if accepted and all(parse_numeric(a) for a in accepted):
        warns.append("the answer is a number: make it a typed-number question so a tolerance applies")
    return errs, warns, "n/a"


def check_written(v):
    """A written answer, marked by the tutor: needs a model answer to mark against."""
    errs, warns = [], []
    if not v.get("prompt", "").strip():
        errs.append("empty question text")
    if not v.get("explanation", "").strip():
        warns.append("no model answer for the tutor to mark against")
    return errs, warns, "n/a"


def correct_text(q):
    """The correct answer as text, whatever the question type."""
    fmt = format_of(q)
    a = q.get("answer") or {}
    if fmt == "short":
        return " / ".join(str(x) for x in a.get("accepted") or [])
    if fmt == "written":
        return ""
    if q.get("options"):
        return ", ".join(o["text"] for o in q["options"] if o.get("correct"))
    if a.get("value") is None:
        return ""
    return f"{a['value']:g} {a.get('unit', '')}".strip()


def signature(prompt, options=(), value=None, accepted=()):
    """Two questions with the same signature are the same question (option order and spacing ignored)."""
    opts = []
    for o in options:
        p = parse_numeric(fold_notation(o))
        opts.append(f"{round(p[0], 9):g} {canon(p[1])}".strip() if p else canon(o))
    if opts:
        tail = "|".join(sorted(opts))
    elif value is not None:
        tail = f"={value:g}"
    elif accepted:
        tail = "~" + "|".join(sorted(canon(a) for a in accepted))
    else:
        tail = ""
    return canon(prompt) + "||" + tail


def qhash(q):
    """Fingerprint of what a reviewer signs off: text, options, answer and solution."""
    blob = json.dumps([q["prompt"], [(o["text"], o["correct"]) for o in q["options"]], q.get("explanation", "")]
                      + ([q["answer"]] if q.get("answer") else []), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]
