"""
Physical plausibility: is a question numerically right but physically absurd?

Arithmetic checks prove that an answer follows from the given values. They
cannot tell that "a household supply of 2300 V" or "a 4 F capacitor in a
circuit" is unrealistic. This module reads every quantity written in a question
(a number with a unit, e.g. "2.5 kΩ", "4×10⁻⁶ F") and applies three kinds of
rule from plausibility.json:

  typical_ranges  each quantity has a realistic range           -> warning
  contexts        stricter ranges when the text says where       -> warning
                  ("household" means 100-250 V at 50/60 Hz)
  laws            things that can never happen                   -> error
                  (efficiency above 100%, power factor above 1,
                  negative capacitance, inductance or frequency)

Only the question text and the CORRECT answer are checked: wrong options are
meant to be wrong.
"""
import copy
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PREFIX = {"G": 1e9, "M": 1e6, "k": 1e3, "m": 1e-3, "µ": 1e-6, "n": 1e-9, "p": 1e-12}
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻−", "0123456789--")


def _merge(base, extra):
    """Subject overrides: ranges/units extend or replace; contexts and laws replace by name."""
    out = copy.deepcopy(base)
    if not extra:
        return out
    if extra.get("use_defaults") is False:        # a subject outside electrical engineering: start from its own rules
        out.update(typical_ranges={}, contexts=[], laws=[], non_negative=[])
    out["typical_ranges"].update(extra.get("typical_ranges", {}))
    out["units"] += extra.get("units", [])
    for key in ("contexts", "laws"):
        names = {r["name"] for r in extra.get(key, [])}
        out[key] = [r for r in out[key] if r["name"] not in names] + extra.get(key, [])
    if "non_negative" in extra:
        out["non_negative"] = extra["non_negative"]
    return out


class Rules:
    def __init__(self, overrides=None):
        with open(os.path.join(HERE, "plausibility.json"), encoding="utf-8") as f:
            data = _merge(json.load(f), overrides)
        self.ranges = data["typical_ranges"]
        self.contexts = data["contexts"]
        self.laws = data["laws"]
        self.non_negative = set(data["non_negative"])
        table = {}
        for u in data["units"]:
            base = u.get("factor", 1.0)
            for sym in u["symbols"]:
                table[sym] = (u["quantity"], base)
                for p in u.get("prefixes", ""):
                    table[p + sym] = (u["quantity"], base * PREFIX[p])
                    if p == "µ":
                        table["u" + sym] = (u["quantity"], base * PREFIX[p])
        self.units = table
        alts = "|".join(re.escape(s) for s in sorted(table, key=len, reverse=True))
        self.pattern = re.compile(
            r"(?<![\w.])(?P<num>[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
            r"(?:\s*(?:×|x|\*)\s*10\s*(?:\^|\*\*)?\s*\(?\s*(?P<exp>[-−⁻]?\s*[\d⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s*\)?)?"
            r"\s*(?P<unit>" + alts + r")(?![A-Za-z0-9²³_])"
        )
        self.context_res = [
            (c, re.compile(r"\b(?:" + "|".join(re.escape(w) for w in c["when"]) + r")\b", re.I))
            for c in self.contexts
        ]

    # ── reading quantities ──
    def quantities(self, text):
        text = str(text).replace("μ", "µ")          # Greek mu -> micro sign
        out = []
        for m in self.pattern.finditer(text):
            q, factor = self.units[m.group("unit")]
            num = float(m.group("num").replace(",", "").replace("−", "-"))
            exp = m.group("exp")
            if exp:
                num *= 10 ** int(exp.translate(_SUP).replace(" ", ""))
            out.append({"raw": m.group(0).strip(), "quantity": q, "value": num * factor})
        return out

    # ── the checks ──
    def check(self, prompt, answer):
        """Findings for one question version: [{'level', 'rule', 'detail'}]."""
        found = []
        given = self.quantities(prompt)
        ans = self.quantities(answer)
        everything = [(q, "question") for q in given] + [(q, "answer") for q in ans]

        for q, where in everything:
            v = q["value"]
            if q["quantity"] in self.non_negative and v < 0:
                found.append({"level": "error", "rule": f"{q['quantity'].replace('_', ' ')} cannot be negative",
                              "detail": f"{q['raw']} in the {where}"})
            r = self.ranges.get(q["quantity"])
            if r and v != 0 and not (r["range"][0] <= abs(v) <= r["range"][1]):
                why = f" ({r['why']})" if r.get("why") else ""
                found.append({"level": "warning", "rule": f"Unusual {q['quantity'].replace('_', ' ')}",
                              "detail": f"{q['raw']} in the {where} is outside the typical range {r['shown']}{why}"})

        for c, rx in self.context_res:
            if not rx.search(prompt):
                continue
            for q, where in everything:
                if q["quantity"] == c["quantity"] and not (c["range"][0] <= abs(q["value"]) <= c["range"][1]):
                    found.append({"level": "warning", "rule": c["name"],
                                  "detail": f"{q['raw']} in the {where}, expected {c['shown']} ({c['why']})"})

        # Laws: check a value the question states ("efficiency of 105%"), and the answer when the
        # quantity is what is asked ("... the efficiency is:"), but not when it is only a given
        # condition ("regulation at a power factor of 0.6").
        text = str(prompt)
        asked = re.split(r"(?<=[.?!])\s+", text.strip())[-1].lower()
        low = text.lower()
        nums = re.findall(r"-?\d+(?:\.\d+)?", str(answer).replace("−", "-"))
        for law in self.laws:
            if any(u in low for u in law.get("unless", [])):
                continue
            stated = []
            for kw in law["asked"]:
                stated += self._stated(kw, text)
            for v, pct, raw in stated:
                bad = self._outside(law, v, pct)
                if bad:
                    found.append({"level": law.get("level", "error"), "rule": law["name"],
                                  "detail": f"'{raw}' in the question is outside {bad}"})
            if stated or not nums or not any(re.search(r"(?<![a-z])" + re.escape(a), asked) for a in law["asked"]):
                continue
            v = float(nums[0])
            bad = self._outside(law, v, "%" in str(answer))
            if bad:
                found.append({"level": law.get("level", "error"), "rule": law["name"],
                              "detail": f"the answer {str(answer).strip()} is outside {bad}"})
        return found

    @staticmethod
    def _stated(keyword, text):
        """Values the question gives for a quantity: '0.8 power factor', 'power factor of 0.6', 'efficiency is 96%'."""
        k = r"(?<![A-Za-z])" + re.escape(keyword)                  # 'variance' is not inside 'covariance'
        num = r"(?P<v>-?\d+(?:\.\d+)?)\s*(?P<pct>%)?"
        out = []
        for rx in (num + r"\s*(?:(?:lagging|leading|lag|lead)\s+)?" + k,
                   k + r"\s*(?:\([^)]*\)\s*)?(?:of|is|was|=|:|at)?\s*(?:about|approximately|nearly)?\s*" + num):
            for m in re.finditer(rx, text, re.I):
                out.append((float(m.group("v")), bool(m.group("pct")), m.group(0).strip()))
        if re.search(r"\b(?:unity|zero)\s+" + k, text, re.I):
            out.append((1.0, False, "unity"))
        return out

    @staticmethod
    def _outside(law, v, pct):
        """The allowed range as text when v breaks the law, else ''."""
        pct = pct or (v > 1 and "percent_range" in law)
        lo, hi = law["percent_range"] if pct and "percent_range" in law else law["fraction_range"]
        return "" if lo <= v <= hi else f"{lo} to {hi}{'%' if pct else ''}"


_default = None


def rules_for(manifest=None):
    """Rules for a subject (its subject.json may override parts under "plausibility")."""
    global _default
    over = (manifest or {}).get("plausibility")
    if over:
        return Rules(over)
    if _default is None:
        _default = Rules()
    return _default
