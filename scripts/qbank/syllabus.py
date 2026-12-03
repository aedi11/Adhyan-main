"""
Read a course syllabus into topics, syllabus items and keywords.

Understands the usual ways a syllabus lists its topics:

  Topic 2: Descriptive statistics (mean, median, standard deviation)
  Topic 4: Probability: Algebra of events, conditional probability, independence
  Unit 1 - Data summary; Types of data
  Topic 3: Data Visualization
  Subtopics: stem & leaf display, box plot          (added to the topic above)

Each topic becomes t<N> in subject.json with its syllabus items. The keywords
written for each item are a first draft (the item's own words and their usual
variants): review them, because the coverage check counts questions by them.
"""
import re

TOPIC_LINE = re.compile(r"^\s*(?:topic|unit|chapter|module|week|lecture|part)\s*(\d{1,3})\s*[:.\-–—)]\s*(.+)$", re.I)
SUB_LINE = re.compile(r"^\s*(?:sub-?\s*topics?|contents?|includes?|covers?)\s*[:\-–—]\s*(.+)$", re.I)


def _cap(s):
    return s[:1].upper() + s[1:]


def split_items(text):
    """Comma / semicolon separated items (commas inside brackets do not split); long 'X and Y' pairs split."""
    parts, cur, depth = [], "", 0
    for ch in text:
        depth += ch == "("
        depth -= ch == ")"
        if ch in ",;" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    items = []
    for p in parts:
        p = re.sub(r"\s+", " ", p).strip().strip(".").strip()
        if not p:
            continue
        halves = re.split(r"\s+and\s+(?:the\s+)?", p, maxsplit=1)
        if len(halves) == 2 and all(len(h.split()) >= 2 for h in halves) and "(" not in p:
            items += [_cap(h.strip()) for h in halves]
        else:
            items.append(_cap(p))
    return items


def split_topic(rest):
    """'Title: items', 'Title (items)', 'A; B' or just a title."""
    rest = re.sub(r"\s+", " ", rest).strip().rstrip(".")
    if ":" in rest:
        title, tail = rest.split(":", 1)
        return title.strip(), split_items(tail)
    m = re.match(r"^(.*?)\s*\((.+)\)\s*$", rest)
    if m:
        return m.group(1).strip(), split_items(m.group(2))
    if ";" in rest:
        items = split_items(rest)
        return " & ".join(items), items
    return rest, []


def parse_syllabus(lines):
    topics = []
    for raw in lines:
        t = re.sub(r"\s+", " ", raw).strip()
        m = TOPIC_LINE.match(t)
        if m:
            title, items = split_topic(m.group(2))
            topics.append({"n": int(m.group(1)), "title": _cap(title), "items": items})
            continue
        s = SUB_LINE.match(t)
        if s and topics:
            topics[-1]["items"] += split_items(s.group(1))
    return topics


def keywords_for(item):
    """A first draft of keywords: the item's words, what is in its brackets, and the usual spelling variants."""
    low = item.lower()
    base = re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", low)).strip()
    kws = [base] + [x.strip() for x in re.findall(r"\((.*?)\)", low) if x.strip()]
    more = []
    for k in kws:
        if "&" in k:
            more += [k.replace(" & ", " and "), k.replace(" & ", "-and-").replace(" ", "-")]
        if " " in k and "&" not in k and len(k.split()) == 2:      # 'box plot' -> 'box-plot', 'boxplot'
            more += [k.replace(" ", "-"), k.replace(" ", "")]
        if "-" in k and "&" not in k:
            more.append(k.replace("-", " "))
        last = k.split()[-1] if k.split() else ""
        if len(last) > 4 and last.endswith("s") and not last.endswith(("ss", "is", "us")):
            more.append(k[:-1])                                     # 'transformations' -> 'transformation'
    return list(dict.fromkeys(k for k in kws + more if len(k) >= 3))


def manifest_topics(topics):
    out = []
    for t in topics:
        items = t["items"] or [t["title"]]
        out.append({"id": f"t{t['n']}", "title": t["title"],
                    "blurb": (", ".join(i[:1].lower() + i[1:] for i in items) + ".")[:1].upper()
                    + (", ".join(i[:1].lower() + i[1:] for i in items) + ".")[1:],
                    "syllabus": [{"item": i, "keywords": keywords_for(i)} for i in items]})
    return out
