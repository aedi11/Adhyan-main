"""
Statistics & Data Analysis: question generators, one entry per syllabus topic.

Numerical questions draw random data, COMPUTE the answer and write the worked
solution from the same numbers, so the key cannot be wrong. Wrong options come
from the mistakes students actually make (n instead of n - 1, the wrong tail of
the normal curve, forgetting the square root of n, ...). The pipeline re-runs
each generator for alternate value sets.

Conceptual questions are written from the syllabus and the course's sample
questions; they need the tutor's sign-off in review.csv.

Normal probabilities are read from z rounded to 2 decimals, as from a z table;
t critical values are standard table values.
"""
import math
import os
import random
import re
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(_ROOT, "scripts", "qbank"))
from lib import batch, fmt, mcq  # noqa: E402


# ───────────────────────── helpers ─────────────────────────

def p4(x):
    """A probability or proportion to 4 decimal places ('0.1587', '0.25')."""
    s = f"{x:.4f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def f2(x):
    return fmt(round(x, 2))


def f3(x):
    return fmt(round(x, 3))


def phi(z):
    """Standard normal CDF, as read from a z table (z to 2 decimals, 4-decimal area)."""
    return round(0.5 * (1 + math.erf(round(z, 2) / math.sqrt(2))), 4)


def lst(xs):
    return ", ".join(fmt(x) for x in xs)


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def distinct(*opts):
    """True when the options are all different numbers ('100%' and '100 %' are the same option)."""
    vals = []
    for o in opts:
        m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(o))
        vals.append(round(float(m.group(1)), 6) if m else str(o).strip().lower())
    return len(set(vals)) == len(vals)


def cq(q, right, wrongs, sol):
    """A conceptual question with the correct option in a random (seeded) position."""
    opts = [right] + list(wrongs)
    random.shuffle(opts)
    return {"q": q, "options": opts, "answer": opts.index(right), "sol": sol}


Z = {90: 1.645, 95: 1.96, 99: 2.576}
# Two-sided t critical values: T[df] = (90%, 95%, 99%)
T = {5: (2.015, 2.571, 4.032), 6: (1.943, 2.447, 3.707), 7: (1.895, 2.365, 3.499), 8: (1.860, 2.306, 3.355),
     9: (1.833, 2.262, 3.250), 10: (1.812, 2.228, 3.169), 11: (1.796, 2.201, 3.106), 12: (1.782, 2.179, 3.055),
     13: (1.771, 2.160, 3.012), 14: (1.761, 2.145, 2.977), 15: (1.753, 2.131, 2.947), 16: (1.746, 2.120, 2.921),
     17: (1.740, 2.110, 2.898), 18: (1.734, 2.101, 2.878), 19: (1.729, 2.093, 2.861), 20: (1.725, 2.086, 2.845),
     21: (1.721, 2.080, 2.831), 22: (1.717, 2.074, 2.819), 23: (1.714, 2.069, 2.807), 24: (1.711, 2.064, 2.797),
     25: (1.708, 2.060, 2.787), 26: (1.706, 2.056, 2.779), 27: (1.703, 2.052, 2.771), 28: (1.701, 2.048, 2.763),
     29: (1.699, 2.045, 2.756)}
LEVEL = {90: 0, 95: 1, 99: 2}


def _int_mean(n, lo, hi):
    """n integers whose mean is a whole number (clean worked solutions)."""
    d = [random.randint(lo, hi) for _ in range(n)]
    d[-1] += (-sum(d)) % n
    return d


# ───────────────────────── Topic 1: Data summary & types of data ─────────────────────────

SURVEY = [("students", "prefer online classes"), ("people", "drink tea every day"), ("customers", "paid by UPI"),
          ("employees", "walk to work"), ("voters", "support the proposal"), ("patients", "reported a side effect"),
          ("households", "own a car"), ("students", "are left-handed"), ("shoppers", "used a discount coupon")]


def t1_numerical():
    def relfreq():
        n = random.choice([40, 50, 80, 100, 120, 150, 200, 250, 400, 500])
        k = random.randint(max(2, n // 10), n * 6 // 10)
        who, what = random.choice(SURVEY)
        return mcq(f"In a survey of {n} {who}, {k} {what}. The relative frequency of this response is:",
                   p4(k / n), [p4((n - k) / n), p4(k / (n - k)), p4(k / (n + k))],
                   f"Relative frequency = count/total = {k}/{n} = {p4(k / n)}.")

    def percent_of():
        n = random.choice([20, 25, 40, 50, 60, 80, 120])
        a, b = random.randint(2, n // 3), random.randint(2, n // 3)
        c = n - a - b
        x, y, z = random.choice([("A", "B", "C"), ("red", "blue", "green"), ("car", "bus", "metro"),
                                 ("Hindi", "English", "Tamil"), ("tea", "coffee", "juice")])
        pct = c / n * 100
        opts = [f"{f2(pct)}%", f"{c}%", f"{f2((a + b) / n * 100)}%", f"{f2(c / (a + b) * 100)}%"]
        if not distinct(*opts):
            return None
        return mcq(f"Of {n} observations, {a} are '{x}', {b} are '{y}' and the rest are '{z}'. The percentage of "
                   f"'{z}' is:", opts[0], opts[1:],
                   f"Count of '{z}' = {n} − {a} − {b} = {c}; percentage = {c}/{n} × 100 = {f2(pct)}%.")

    def cumfreq():
        start, w = random.choice([0, 10, 20, 30, 40]), random.choice([5, 10])
        freqs = [random.randint(2, 15) for _ in range(5)]
        j = random.randint(1, 3)
        labels = [f"{start + i * w}–{start + (i + 1) * w}" for i in range(5)]
        table = ", ".join(f"{l}: {f}" for l, f in zip(labels, freqs))
        cum = sum(freqs[:j + 1])
        return mcq(f"Marks of a class are grouped as (class: frequency) {table}. The cumulative frequency up to the "
                   f"class {labels[j]} is:", str(cum), [str(freqs[j]), str(sum(freqs[:j])), str(sum(freqs[j:]))],
                   f"Cumulative frequency = {' + '.join(map(str, freqs[:j + 1]))} = {cum}.")

    def data_range():
        d = random.sample(range(5, 99), random.randint(6, 9))
        s = sorted(d)
        return mcq(f"The range of the data {lst(d)} is:", str(s[-1] - s[0]),
                   [str(s[-1]), f2(sum(d) / len(d)), str(s[-2] - s[1])],
                   f"Range = largest − smallest = {s[-1]} − {s[0]} = {s[-1] - s[0]}.")

    def class_mark():
        lo, w = random.choice(range(0, 200, 5)), random.choice([4, 5, 10, 20, 25])
        hi = lo + w
        return mcq(f"The class mark (mid-point) of the class {lo}–{hi} is:", fmt((lo + hi) / 2),
                   [str(w), str(hi), fmt(lo + w / 4)],
                   f"Class mark = (lower limit + upper limit)/2 = ({lo} + {hi})/2 = {fmt((lo + hi) / 2)}.")

    def class_width():
        lo, k, w = random.choice([0, 10, 20, 50, 100]), random.choice([4, 5, 6, 8, 10]), random.choice([2, 5, 10, 20, 25])
        hi = lo + k * w
        return mcq(f"Data ranging from {lo} to {hi} are grouped into {k} classes of equal width. The class width is:",
                   str(w), [str(k), fmt(hi / (k - 1)), str((hi - lo) * k)],
                   f"Class width = (largest − smallest)/number of classes = ({hi} − {lo})/{k} = {w}.")

    def count_from_rf():
        n = random.choice([50, 80, 120, 200, 250, 400, 500, 800])
        rf = random.choice([0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45])
        k = round(n * rf)
        return mcq(f"In a sample of {n}, a category has relative frequency {rf}. The number of observations in that "
                   f"category is:", str(k), [str(round(n * (1 - rf))), str(round(rf * 100)), str(round(n / rf))],
                   f"Count = relative frequency × total = {rf} × {n} = {k}.")

    return batch([relfreq, percent_of, cumfreq, data_range, class_mark, class_width, count_from_rf], 100)


def t1_conceptual():
    return [
        cq("Blood group (A, B, AB, O) is measured on which scale?", "Nominal", ["Ordinal", "Interval", "Ratio"],
           "Categories with no natural order are nominal."),
        cq("Ranks in a class (1st, 2nd, 3rd, ...) are measured on which scale?", "Ordinal",
           ["Nominal", "Interval", "Ratio"], "Ranks have an order but the gaps between them are not equal: ordinal."),
        cq("Temperature in degrees Celsius is measured on which scale?", "Interval", ["Ratio", "Ordinal", "Nominal"],
           "Differences are meaningful but 0 °C is not 'no temperature', so ratios are not: interval."),
        cq("The height of a student in centimetres is measured on which scale?", "Ratio",
           ["Interval", "Ordinal", "Nominal"], "Height has a true zero, so ratios are meaningful: ratio scale."),
        cq("The number of children in a family is a:", "Discrete quantitative variable",
           ["Continuous quantitative variable", "Nominal variable", "Ordinal variable"],
           "It is counted (0, 1, 2, ...), so it is discrete and quantitative."),
        cq("The time taken to finish a race is a:", "Continuous quantitative variable",
           ["Discrete quantitative variable", "Nominal variable", "Ordinal variable"],
           "Time can take any value in an interval, so it is continuous."),
        cq("Which of the following is a qualitative (categorical) variable?", "Eye colour",
           ["Weight", "Age in years", "Monthly income"], "Eye colour names categories; the others are measured numbers."),
        cq("Data collected on many units at one point in time are called:", "Cross-sectional data",
           ["Time-series data", "Panel data", "Primary data only"], "One time point, many units: cross-sectional."),
        cq("The daily closing price of a share over one year is an example of:", "Time-series data",
           ["Cross-sectional data", "Nominal data", "Ordinal data"], "One unit observed over time: a time series."),
        cq("Data collected by the investigator for the first time, for the study at hand, are called:", "Primary data",
           ["Secondary data", "Census data", "Published data"], "First-hand data are primary; data from others are secondary."),
        cq("A numerical measure that describes a whole population is called a:", "Parameter",
           ["Statistic", "Variable", "Sample"], "Population measures are parameters; sample measures are statistics."),
        cq("A numerical measure computed from a sample is called a:", "Statistic", ["Parameter", "Census", "Population"],
           "A statistic is computed from sample data and estimates a parameter."),
        cq("The complete set of individuals or items that a study is about is the:", "Population",
           ["Sample", "Variable", "Frequency"], "The population is everything of interest, e.g. all students in a school."),
        cq("Why are samples used instead of studying the whole population?", "Studying every member is usually impractical or too costly",
           ["Samples always give the exact population value", "Populations cannot be defined", "Samples have no error"],
           "A well-chosen sample gives good estimates at a fraction of the cost and time."),
        cq("Which summary is most suitable for a nominal variable such as favourite sport?", "A frequency table and the mode",
           ["The mean and standard deviation", "The median and quartiles", "The correlation coefficient"],
           "Nominal data can only be counted: frequencies and the most common category."),
        cq("Customer ratings of 'poor', 'fair', 'good' and 'excellent' are:", "Ordinal categorical data",
           ["Nominal categorical data", "Interval data", "Ratio data"], "The categories have a natural order: ordinal."),
        cq("Which of the following has a true zero point?", "Weight in kilograms",
           ["Temperature in °C", "Calendar year", "Shoe size number"], "Zero kilograms means no weight: a ratio scale."),
        cq("The relative frequencies in a frequency table always add up to:", "1",
           ["100", "The sample size", "0"], "Each relative frequency is count/total, so together they make 1 (100%)."),
        cq("PIN codes of cities are an example of:", "Nominal data", ["Ratio data", "Interval data", "Continuous data"],
           "The numbers are only labels; arithmetic on them has no meaning."),
    ]


# ───────────────────────── Topic 2: Descriptive statistics ─────────────────────────

def t2_numerical():
    def mean_():
        n = random.randint(5, 8)
        d = [random.randint(2, 60) for _ in range(n)]
        s = sorted(d)
        med = (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)
        return mcq(f"The mean of {lst(d)} is:", f2(sum(d) / n), [fmt(med), f2(sum(d) / (n - 1)), fmt((s[0] + s[-1]) / 2)],
                   f"Mean = sum/n = {sum(d)}/{n} = {f2(sum(d) / n)}.")

    def median_():
        n = random.randint(5, 9)
        d = random.sample(range(1, 80), n)
        s = sorted(d)
        if n % 2:
            med = s[n // 2]
            sol = f"Ordered: {lst(s)}. The middle ({ordinal(n // 2 + 1)}) value is {med}."
        else:
            med = (s[n // 2 - 1] + s[n // 2]) / 2
            sol = f"Ordered: {lst(s)}. Median = ({s[n // 2 - 1]} + {s[n // 2]})/2 = {fmt(med)}."
        return mcq(f"The median of {lst(d)} is:", fmt(med), [str(d[n // 2]), f2(sum(d) / n), str(s[n // 2 - 1])], sol)

    def mode_():
        base = random.sample(range(1, 40), random.randint(5, 7))
        m = random.choice(base)
        d = base + [m, m]
        random.shuffle(d)
        s = sorted(d)
        return mcq(f"The mode of {lst(d)} is:", str(m), [str(s[len(s) // 2]), f2(sum(d) / len(d)), str(max(d))],
                   f"{m} occurs 3 times, more often than any other value, so the mode is {m}.")

    def pop_variance():
        n = random.choice([4, 5, 6])
        d = _int_mean(n, 1, 20)
        mu = sum(d) // n
        dev2 = [(x - mu) ** 2 for x in d]
        ss = sum(dev2)
        if ss == 0:
            return None
        return mcq(f"Find the population variance of the data {lst(d)}.", f2(ss / n),
                   [f2(ss / (n - 1)), f2(math.sqrt(ss / n)), str(ss)],
                   f"Mean = {sum(d)}/{n} = {mu}. Squared deviations: {lst(dev2)}. σ² = {ss}/{n} = {f2(ss / n)}.")

    def sample_sd():
        n = random.choice([4, 5, 6])
        d = _int_mean(n, 1, 25)
        m = sum(d) // n
        ss = sum((x - m) ** 2 for x in d)
        if ss == 0:
            return None
        s2 = ss / (n - 1)
        return mcq(f"The sample standard deviation of {lst(d)} is:", f2(math.sqrt(s2)),
                   [f2(math.sqrt(ss / n)), f2(s2), f2(ss / n)],
                   f"Mean = {m}; Σ(x − x̄)² = {ss}; s² = {ss}/{n - 1} = {f3(s2)}; s = √{f3(s2)} = {f2(math.sqrt(s2))}.")

    def covariance():
        n = 5
        x, y = _int_mean(n, 1, 12), _int_mean(n, 1, 15)
        xm, ym = sum(x) // n, sum(y) // n
        sp = sum((a - xm) * (b - ym) for a, b in zip(x, y))
        if sp == 0:
            return None
        sx = math.sqrt(sum((a - xm) ** 2 for a in x) / (n - 1))
        sy = math.sqrt(sum((b - ym) ** 2 for b in y) / (n - 1))
        r = sp / (n - 1) / (sx * sy) if sx and sy else 0
        return mcq(f"For the paired data x = {lst(x)} and y = {lst(y)}, the sample covariance of x and y is:",
                   f2(sp / (n - 1)), [f2(sp / n), str(sp), f3(r)],
                   f"x̄ = {xm}, ȳ = {ym}; Σ(x − x̄)(y − ȳ) = {sp}; s_xy = {sp}/{n - 1} = {f2(sp / (n - 1))}.")

    def corr_from_cov():
        sx, sy = random.choice([2, 2.5, 3, 4, 5, 6, 8, 10]), random.choice([1.5, 2, 3, 4, 5, 7, 9, 12])
        target = random.choice([-0.9, -0.75, -0.6, -0.45, -0.3, 0.25, 0.4, 0.55, 0.7, 0.8, 0.95])
        cov = round(target * sx * sy, 2)
        r = cov / (sx * sy)
        return mcq(f"Two variables have covariance {fmt(cov)} and standard deviations {fmt(sx)} and {fmt(sy)}. "
                   f"Their correlation coefficient is:", f3(r), [f3(cov / (sx + sy)), f3(cov / (sx * sx)), f3(r * r)],
                   f"r = cov/(s_x × s_y) = {fmt(cov)}/({fmt(sx)} × {fmt(sy)}) = {f3(r)}.")

    def zscore():
        mu, sd = random.choice(range(40, 81, 5)), random.choice([4, 5, 8, 10, 12, 15])
        x = mu + random.choice([-2.5, -2, -1.5, -1, -0.5, 0.5, 1, 1.5, 2, 2.5]) * sd + random.choice([0, 1, 2])
        z = (x - mu) / sd
        return mcq(f"A student scores {fmt(x)} in a test with mean {mu} and standard deviation {sd}. The z-score is:",
                   f2(z), [f2(-z), f2((x - mu) / sd ** 2), f2(x / sd)],
                   f"z = (x − μ)/σ = ({fmt(x)} − {mu})/{sd} = {f2(z)}.")

    def cv():
        m = random.choice(range(20, 201, 5))
        s = min(random.randint(2, 40), m - 1)
        c = s / m * 100
        opts = [f"{f2(c)}%", f"{f2(m / s * 100)}%", f"{f3(s / m)}%", f"{f2(s * s / m)}%"]
        if not distinct(*opts):
            return None
        return mcq(f"A data set has mean {m} and standard deviation {s}. The coefficient of variation is:",
                   opts[0], opts[1:],
                   f"CV = s/x̄ × 100 = {s}/{m} × 100 = {f2(c)}%.")

    def lin_transform():
        m, s = random.randint(10, 60), random.randint(2, 12)
        a, b = random.choice([2, 3, 4, 5, 10]), random.choice([3, 5, 10, 20, 32])
        if random.random() < 0.5:
            return mcq(f"A data set has mean {m} and standard deviation {s}. Each value is multiplied by {a} and then "
                       f"{b} is added. The new mean is:", str(a * m + b), [str(a * m), str(m + b), str(a * (m + b))],
                       f"New mean = a × mean + b = {a} × {m} + {b} = {a * m + b}.")
        return mcq(f"A data set has mean {m} and standard deviation {s}. Each value is multiplied by {a} and then "
                   f"{b} is added. The new standard deviation is:", str(a * s), [str(a * s + b), str(s), str(a * a * s)],
                   f"Adding a constant does not change the spread; new SD = a × s = {a} × {s} = {a * s}.")

    return batch([mean_, median_, mode_, pop_variance, sample_sd, covariance, corr_from_cov, zscore, cv,
                  lin_transform], 100)


def t2_conceptual():
    return [
        cq("Which measure of central tendency is most affected by extreme values?", "Mean",
           ["Median", "Mode", "Interquartile range"], "Every value enters the mean, so one extreme value pulls it."),
        cq("For a right-skewed (positively skewed) distribution, usually:", "Mean > median",
           ["Mean < median", "Mean = median", "Mean = mode"], "The long right tail pulls the mean above the median."),
        cq("The sum of the deviations of the observations from their mean is always:", "Zero",
           ["Positive", "Negative", "Equal to the variance"], "Σ(x − x̄) = Σx − n x̄ = 0."),
        cq("Variance is expressed in:", "The square of the units of the data",
           ["The same units as the data", "Percent", "No units at all"], "It averages squared deviations."),
        cq("If every observation is increased by 5, the standard deviation:", "Does not change",
           ["Increases by 5", "Increases by 25", "Is multiplied by 5"], "Adding a constant shifts the data but not its spread."),
        cq("If every observation is multiplied by 3, the variance is multiplied by:", "9", ["3", "√3", "1"],
           "Var(aX) = a² Var(X) = 9 Var(X)."),
        cq("The median of a data set is:", "The middle value when the data are ordered",
           ["The most frequent value", "The arithmetic average", "Half the range"],
           "Order the data; the median splits them into two halves."),
        cq("The mode of a data set is:", "The value that occurs most often",
           ["The middle value", "The arithmetic average", "The largest value"], "Mode = most frequent value."),
        cq("The mean of a data set is:", "The sum of the values divided by their number",
           ["The middle value of the ordered data", "The most frequent value", "The average of the largest and smallest values"],
           "Mean = arithmetic average = Σx/n."),
        cq("Covariance measures:", "How two variables vary together",
           ["How much one variable varies about its mean", "The ratio of two standard deviations", "The slope of a line through the origin"],
           "A positive covariance: the variables tend to rise together; negative: one rises as the other falls."),
        cq("A positive covariance between X and Y indicates that:", "X and Y tend to move in the same direction",
           ["X and Y move in opposite directions", "X causes Y", "X and Y are independent"],
           "Above-average X tends to go with above-average Y."),
        cq("The correlation coefficient always lies between:", "−1 and 1", ["0 and 1", "−∞ and ∞", "0 and 100"],
           "r is covariance scaled by both standard deviations, so −1 ≤ r ≤ 1."),
        cq("A correlation coefficient of r = −0.9 indicates:", "A strong negative linear relationship",
           ["A weak negative relationship", "A strong positive relationship", "No relationship"],
           "|r| near 1 means strong; the sign gives the direction."),
        cq("The correlation coefficient measures the strength of:", "The linear relationship between two variables",
           ["Any relationship, including curved ones", "Cause and effect", "The difference between two means"],
           "r captures straight-line association only."),
        cq("A correlation of 0 between X and Y means:", "There is no linear relationship (a curved one may still exist)",
           ["X and Y are certainly independent", "X causes no change in Y", "The data contain errors"],
           "Zero correlation rules out a linear pattern, not every pattern."),
        cq("Unlike covariance, the correlation coefficient:", "Has no units",
           ["Is measured in units of X times units of Y", "Is always positive", "Changes when the units of measurement change"],
           "Dividing by both standard deviations removes the units."),
        cq("The standard deviation is:", "The square root of the variance",
           ["The square of the variance", "The mean of the absolute values", "Half the range"],
           "SD = √variance, so it is in the units of the data."),
        cq("The sample variance divides by n − 1 instead of n because:", "This makes it an unbiased estimate of the population variance",
           ["One observation is always discarded", "It makes the variance larger than the range", "The sample mean is zero"],
           "Deviations from the sample mean are slightly too small; n − 1 corrects this."),
        cq("Which measure best describes the typical income in a town with a few extremely rich residents?", "Median",
           ["Mean", "Range", "Standard deviation"], "The median is not pulled by the few extreme incomes."),
    ]


# ───────────────────────── Topic 3: Data visualisation ─────────────────────────

def _quartiles(s):
    """Q1, median, Q3 as the medians of each half, excluding the overall median (n = 4k + 3)."""
    h = len(s) // 2
    lower, upper = s[:h], s[h + 1:]
    return lower[len(lower) // 2], s[h], upper[len(upper) // 2], lower, upper


def _stem_leaf():
    start = random.randint(1, 5)
    stems = list(range(start, start + random.choice([3, 4])))
    data = []
    for st in stems:
        data += [st * 10 + leaf for leaf in sorted(random.sample(range(10), random.randint(2, 5)))]
    disp = "; ".join(f"{st} | {' '.join(str(v % 10) for v in data if v // 10 == st)}" for st in stems)
    return data, disp


def t3_numerical():
    def quartile():
        n = random.choice([7, 11, 15])
        d = random.sample(range(10, 99), n)
        s = sorted(d)
        q1, med, q3, lower, upper = _quartiles(s)
        which = random.choice(["first quartile (Q1)", "third quartile (Q3)", "interquartile range"])
        ans = {"first quartile (Q1)": q1, "third quartile (Q3)": q3, "interquartile range": q3 - q1}[which]
        sol = f"Ordered: {lst(s)}. Median = {med}; lower half {lst(lower)} gives Q1 = {q1}; upper half {lst(upper)} gives Q3 = {q3}."
        if which == "interquartile range":
            sol += f" IQR = {q3} − {q1} = {q3 - q1}."
        return mcq(f"Taking the quartiles as the medians of the two halves (excluding the median), the {which} of "
                   f"{lst(d)} is:", str(ans), [str(med), str(s[-1] - s[0]), str(q3 if ans != q3 else q1)], sol)

    def fence():
        q1, iqr = random.randint(10, 60), random.choice(range(4, 31, 2))
        q3 = q1 + iqr
        if random.random() < 0.5:
            return mcq(f"A data set has Q1 = {q1} and Q3 = {q3}. By the 1.5 × IQR rule, the upper fence for outliers is:",
                       fmt(q3 + 1.5 * iqr), [str(q3 + iqr), str(q3 + 3 * iqr), fmt(q1 + 1.5 * iqr)],
                       f"IQR = {q3} − {q1} = {iqr}; upper fence = Q3 + 1.5 × IQR = {q3} + 1.5 × {iqr} = {fmt(q3 + 1.5 * iqr)}.")
        return mcq(f"A data set has Q1 = {q1} and Q3 = {q3}. By the 1.5 × IQR rule, the lower fence for outliers is:",
                   fmt(q1 - 1.5 * iqr), [str(q1 - iqr), str(q1 - 3 * iqr), fmt(q3 - 1.5 * iqr)],
                   f"IQR = {q3} − {q1} = {iqr}; lower fence = Q1 − 1.5 × IQR = {q1} − 1.5 × {iqr} = {fmt(q1 - 1.5 * iqr)}.")

    def outliers():
        core = random.sample(range(20, 60), 10)
        extra = random.choice([max(core) + random.randint(30, 60), min(core) - random.randint(15, 19)])
        d = core + [extra]
        random.shuffle(d)
        s = sorted(d)
        q1, med, q3, _, _ = _quartiles(s)
        lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        out = [x for x in s if x < lo or x > hi]
        k = len(out)
        return mcq(f"Using the 1.5 × IQR rule, with quartiles as the medians of each half (excluding the median), how "
                   f"many outliers are there in {lst(d)}?", str(k), [str(c) for c in (0, 1, 2, 3) if c != k],
                   f"Ordered: {lst(s)}. Q1 = {q1}, Q3 = {q3}, IQR = {q3 - q1}; fences {fmt(lo)} and {fmt(hi)}. "
                   f"Values outside: {lst(out) if out else 'none'}, so {k}.")

    def stem_leaf():
        data, disp = _stem_leaf()
        s = sorted(data)
        n = len(s)
        ask = random.choice(["median", "number of observations", "largest value", "range"])
        if ask == "median":
            med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
            ans, wr = fmt(med), [str(s[n // 2 - 1]), f2(sum(s) / n), str(s[-1] - s[0])]
            sol = (f"The {n} values in order are {lst(s)}; the median is the {ordinal(n // 2 + 1)} value, {fmt(med)}."
                   if n % 2 else f"The {n} values in order are {lst(s)}; median = ({s[n // 2 - 1]} + {s[n // 2]})/2 = {fmt(med)}.")
        elif ask == "number of observations":
            ans, wr = str(n), [str(len(set(v // 10 for v in s))), str(n - 1), str(n + 2)]
            sol = f"Each leaf is one observation: {n} leaves, so {n} observations."
        elif ask == "largest value":
            ans, wr = str(s[-1]), [str(s[-1] // 10 * 10 + 9), str(s[-2]), str(s[-1] % 10)]
            sol = f"The last stem and its largest leaf give {s[-1]}."
        else:
            ans, wr = str(s[-1] - s[0]), [str(s[-1]), str(s[-1] // 10 - s[0] // 10), str(s[-2] - s[1])]
            sol = f"Range = largest − smallest = {s[-1]} − {s[0]} = {s[-1] - s[0]}."
        return mcq(f"A stem-and-leaf display (key: 3 | 4 means 34) shows {disp}. The {ask} of the data is:", ans, wr, sol)

    def boxplot_read():
        mn = random.randint(10, 40)
        q1 = mn + random.randint(3, 12)
        med = q1 + random.randint(2, 10)
        q3 = med + random.randint(2, 12)
        mx = q3 + random.randint(3, 15)
        if random.random() < 0.5:
            return mcq(f"A box plot shows minimum {mn}, Q1 = {q1}, median {med}, Q3 = {q3} and maximum {mx}. The "
                       f"interquartile range is:", str(q3 - q1), [str(mx - mn), str(q3 - med), str(med - q1)],
                       f"IQR = Q3 − Q1 = {q3} − {q1} = {q3 - q1}.")
        return mcq(f"A box plot shows minimum {mn}, Q1 = {q1}, median {med}, Q3 = {q3} and maximum {mx}. The range is:",
                   str(mx - mn), [str(q3 - q1), str(mx - med), str(mx)], f"Range = maximum − minimum = {mx} − {mn} = {mx - mn}.")

    def five_number():
        n = random.choice([7, 11])
        d = random.sample(range(5, 95), n)
        s = sorted(d)
        q1, med, q3, _, _ = _quartiles(s)
        return mcq(f"The five-number summary (minimum, Q1, median, Q3, maximum) of {lst(d)} is, taking quartiles as the "
                   f"medians of each half excluding the median:", f"{s[0]}, {q1}, {med}, {q3}, {s[-1]}",
                   [f"{s[0]}, {s[1]}, {med}, {s[-2]}, {s[-1]}", f"{s[0]}, {q1}, {f2(sum(s) / n)}, {q3}, {s[-1]}",
                    f"{q1}, {s[0]}, {med}, {s[-1]}, {q3}"],
                   f"Ordered: {lst(s)}. Minimum {s[0]}, Q1 = {q1}, median {med}, Q3 = {q3}, maximum {s[-1]}.")

    return batch([quartile, fence, outliers, stem_leaf, boxplot_read, five_number], 100)


def t3_conceptual():
    return [
        cq("In a box plot, the box spans:", "From Q1 to Q3 (the middle 50% of the data)",
           ["From the minimum to the maximum", "From the mean − SD to the mean + SD", "From the median to Q3"],
           "The box is the interquartile range."),
        cq("The line inside the box of a box plot marks the:", "Median", ["Mean", "Mode", "Q3"], "It is drawn at Q2, the median."),
        cq("In a box plot, points drawn individually beyond the whiskers are:", "Potential outliers",
           ["The quartiles", "The mean and the median", "Missing values"], "Values beyond 1.5 × IQR from the box are plotted as points."),
        cq("If the median line is much closer to Q1 than to Q3, the distribution is most likely:", "Right (positively) skewed",
           ["Left (negatively) skewed", "Symmetric", "Uniform"], "The upper half is more spread out: a long right tail."),
        cq("Approximately what percentage of the data lies between Q1 and Q3?", "50%", ["25%", "75%", "100%"],
           "25% lie below Q1 and 25% above Q3."),
        cq("An advantage of a stem-and-leaf display over a histogram is that it:", "Keeps the individual data values",
           ["Works only for categorical data", "Shows the mean directly", "Needs no ordering of the data"],
           "Each leaf is an actual value, so nothing is lost by grouping."),
        cq("In a stem-and-leaf display with key 4 | 7 = 47, the leaf stands for the:", "Units digit",
           ["Tens digit", "Frequency", "Class width"], "Stem = tens, leaf = units."),
        cq("A histogram shows the distribution of:", "A quantitative variable",
           ["A categorical variable only", "Two variables together", "Observations in time order"],
           "Bars show how many values fall in each class of a numerical variable."),
        cq("A bar chart is most appropriate for:", "Categorical data",
           ["A continuous variable grouped into touching classes", "The relationship between two numerical variables", "Showing quartiles"],
           "Separate bars for separate categories."),
        cq("A pie chart shows:", "Parts of a whole as proportions",
           ["A trend over time", "The relationship between two quantitative variables", "Outliers in the data"],
           "Each slice is a category's share of the total."),
        cq("The best graph to show the relationship between two quantitative variables is a:", "Scatter plot",
           ["Pie chart", "Bar chart", "Box plot"], "Each point plots one (x, y) pair."),
        cq("Comparing the exam scores of four sections is easiest with:", "Side-by-side box plots",
           ["A pie chart", "One histogram of all the scores together", "A table of names"],
           "Box plots on one scale compare centre, spread and outliers at a glance."),
        cq("A graph of cumulative frequency against the upper class limits is called an:", "Ogive",
           ["Histogram", "Box plot", "Stem-and-leaf display"], "The ogive is the cumulative frequency curve."),
        cq("With the 1.5 × IQR rule, the whiskers of a box plot reach:", "The most extreme values within 1.5 × IQR of the box",
           ["Always the minimum and maximum", "The mean ± 2 standard deviations", "Q1 and Q3"],
           "Values beyond the fences are drawn as separate points."),
        cq("In a histogram of a continuous variable, the bars:", "Touch, because the classes are continuous",
           ["Are separated by gaps", "Can be drawn in any order", "Each stand for one category"],
           "Adjacent classes share their boundaries."),
        cq("The five-number summary consists of:", "Minimum, Q1, median, Q3, maximum",
           ["Mean, SD, median, mode, range", "Q1, Q2, Q3, mean, SD", "Minimum, mean, median, mode, maximum"],
           "These five values are exactly what a box plot draws."),
        cq("A line graph is most suitable for showing:", "How a variable changes over time",
           ["Parts of a whole", "Category frequencies with no order", "Quartiles"], "Points joined in time order show a trend."),
        cq("Two box plots have the same median, but one box is much wider. That data set has:", "A larger spread (IQR)",
           ["A larger mean", "More observations", "No outliers"], "The width of the box is the interquartile range."),
    ]


# ───────────────────────── Topic 4: Probability ─────────────────────────

def t4_numerical():
    def union():
        a, b = round(random.uniform(0.2, 0.6), 2), round(random.uniform(0.2, 0.6), 2)
        c = round(random.uniform(0.05, min(a, b) - 0.03), 2)
        if a + b - c > 1:
            return None
        return mcq(f"P(A) = {a}, P(B) = {b} and P(A ∩ B) = {c}. Find the probability P(A ∪ B).", p4(a + b - c),
                   [p4(a + b), p4(a * b), p4(1 - c)],
                   f"P(A ∪ B) = P(A) + P(B) − P(A ∩ B) = {a} + {b} − {c} = {p4(a + b - c)}.")

    def conditional():
        pb = round(random.uniform(0.3, 0.8), 2)
        pab = round(random.uniform(0.05, pb - 0.05), 2)
        return mcq(f"P(A ∩ B) = {pab} and P(B) = {pb}. The conditional probability P(A | B) is:", p4(pab / pb),
                   [p4(pab * pb), p4(pb - pab), p4(pab)],
                   f"P(A | B) = P(A ∩ B)/P(B) = {pab}/{pb} = {p4(pab / pb)}.")

    def independent():
        a, b = round(random.uniform(0.1, 0.9), 1), round(random.uniform(0.1, 0.9), 1)
        kind = random.choice(["both occur", "at least one occurs", "neither occurs"])
        if kind == "both occur":
            ans, wr, sol = a * b, [a + b - a * b, (1 - a) * (1 - b), a + b], f"P(A ∩ B) = P(A) × P(B) = {a} × {b} = {p4(a * b)}."
        elif kind == "at least one occurs":
            ans = a + b - a * b
            wr, sol = [a * b, a + b, 1 - a * b], f"P(A ∪ B) = P(A) + P(B) − P(A)P(B) = {a} + {b} − {p4(a * b)} = {p4(ans)}."
        else:
            ans = (1 - a) * (1 - b)
            wr, sol = [1 - a * b, a * b, 1 - a - b], f"P(neither) = (1 − P(A))(1 − P(B)) = {fmt(1 - a)} × {fmt(1 - b)} = {p4(ans)}."
        return mcq(f"A and B are independent events with P(A) = {a} and P(B) = {b}. The probability that {kind} is:",
                   p4(ans), [p4(w) for w in wr], sol)

    def at_least_one():
        p, n = random.choice([0.05, 0.1, 0.15, 0.2, 0.25, 0.3]), random.randint(2, 6)
        none = (1 - p) ** n
        return mcq(f"Each of {n} independent components fails with probability {p}. The probability that at least one "
                   f"fails is:", p4(1 - none), [p4(min(n * p, 0.99)), p4(p ** n), p4(none)],
                   f"P(at least one) = 1 − P(none) = 1 − {fmt(1 - p)}^{n} = 1 − {p4(none)} = {p4(1 - none)}.")

    def bayes():
        prev, sens, fpr = random.choice([0.01, 0.02, 0.05, 0.1]), random.choice([0.9, 0.95, 0.98, 0.99]), random.choice([0.02, 0.05, 0.1])
        pos = prev * sens + (1 - prev) * fpr
        post = prev * sens / pos
        return mcq(f"A disease affects {fmt(prev * 100)}% of a population. A test detects it in {fmt(sens * 100)}% of "
                   f"people who have it, and wrongly gives a positive result for {fmt(fpr * 100)}% of people who do not. "
                   f"If a person tests positive, the probability that they have the disease is:", p4(post),
                   [p4(sens), p4(pos), p4(prev)],
                   f"P(+) = {prev} × {sens} + {fmt(1 - prev)} × {fpr} = {p4(pos)}; "
                   f"P(D | +) = {prev} × {sens}/{p4(pos)} = {p4(post)}.")

    def dice():
        s = random.randint(3, 11)
        ask = random.choice(["equal to", "at least"])
        count = (6 - abs(s - 7)) if ask == "equal to" else sum(6 - abs(t - 7) for t in range(s, 13))
        return mcq(f"Two fair dice are rolled. The probability that the sum is {ask} {s} is:", p4(count / 36),
                   [p4(count / 11), p4(1 / 11), p4(min(count / 6, 0.99))],
                   f"Of the 36 equally likely outcomes, {count} give a sum {ask} {s}; P = {count}/36 = {p4(count / 36)}.")

    def cards():
        ranks = ["king", "queen", "jack", "ace", "two", "five", "seven", "ten"]
        suits = ["hearts", "spades", "diamonds", "clubs"]
        r, su = random.choice(ranks), random.choice(suits)
        return mcq(f"A card is drawn at random from a standard deck of 52. The probability that it is a {r} or a "
                   f"{su[:-1]} is:", p4(16 / 52), [p4(17 / 52), p4(4 / 52 * 13 / 52), p4(13 / 52)],
                   f"P({r} or {su[:-1]}) = 4/52 + 13/52 − 1/52 = 16/52 = {p4(16 / 52)}.")

    def a_not_b():
        a = round(random.uniform(0.3, 0.8), 2)
        ab = round(random.uniform(0.05, a - 0.05), 2)
        return mcq(f"P(A) = {a} and P(A ∩ B) = {ab}. The probability that A occurs but B does not, P(A ∩ B′), is:",
                   p4(a - ab), [p4(1 - ab), p4(a * (1 - ab)), p4(1 - a)],
                   f"P(A ∩ B′) = P(A) − P(A ∩ B) = {a} − {ab} = {p4(a - ab)}.")

    return batch([union, conditional, independent, at_least_one, bayes, dice, cards, a_not_b], 100)


def t4_conceptual():
    return [
        cq("The set of all possible outcomes of a random experiment is called the:", "Sample space",
           ["Event", "Probability", "Random variable"], "Events are subsets of the sample space."),
        cq("Two events are mutually exclusive when:", "They cannot occur together",
           ["One does not affect the probability of the other", "They have equal probabilities", "Their probabilities add to 1"],
           "Mutually exclusive: P(A ∩ B) = 0."),
        cq("Two events A and B are independent when:", "P(A ∩ B) = P(A) × P(B)",
           ["P(A ∩ B) = 0", "P(A ∪ B) = 1", "P(A) = P(B)"], "Knowing B occurred does not change the probability of A."),
        cq("If A and B are independent, P(A | B) equals:", "P(A)", ["P(B)", "P(A ∩ B)", "0"],
           "Independence means B carries no information about A."),
        cq("Two mutually exclusive events, each with positive probability, are:", "Never independent",
           ["Always independent", "Independent only if equally likely", "Complementary"],
           "If one occurs the other cannot, so knowing one changes the other's probability to 0."),
        cq("The complement rule states that P(A′) equals:", "1 − P(A)", ["P(A)", "1 + P(A)", "P(A)/2"],
           "A and A′ together make up the whole sample space."),
        cq("The conditional probability P(A | B) is defined as:", "P(A ∩ B)/P(B)", ["P(A ∩ B) × P(B)", "P(A)/P(B)", "P(B | A)"],
           "Restrict the sample space to B."),
        cq("The general multiplication rule is:", "P(A ∩ B) = P(A) × P(B | A)",
           ["P(A ∩ B) = P(A) + P(B)", "P(A ∩ B) = P(A) × P(B) always", "P(A ∩ B) = P(A | B)"],
           "It holds for any events; P(A)P(B) needs independence."),
        cq("Bayes' theorem is used to:", "Reverse a conditional probability, finding P(A | B) from P(B | A)",
           ["Add the probabilities of disjoint events", "Find the expected value", "Test a hypothesis about a mean"],
           "It updates a prior probability using new evidence."),
        cq("Any probability must lie:", "Between 0 and 1", ["Between −1 and 1", "Above 1", "Between 0 and 100 only as a whole number"],
           "Axiom: 0 ≤ P(A) ≤ 1."),
        cq("The probability of the whole sample space is:", "1", ["0", "0.5", "It depends on the experiment"],
           "Some outcome always occurs."),
        cq("De Morgan's law says the complement of (A ∪ B) is:", "A′ ∩ B′", ["A′ ∪ B′", "A ∩ B", "A ∪ B′"],
           "Not (A or B) = (not A) and (not B)."),
        cq("For mutually exclusive events A and B, P(A ∪ B) equals:", "P(A) + P(B)",
           ["P(A) + P(B) − P(A)P(B)", "P(A) × P(B)", "1"], "There is no overlap to subtract."),
        cq("The probability of an impossible event is:", "0", ["1", "0.5", "Undefined"], "It contains no outcomes."),
        cq("The classical definition of probability applies when:", "All outcomes are equally likely",
           ["The experiment is repeated many times", "There are only two outcomes", "Outcomes are dependent"],
           "Then P(A) = favourable outcomes / total outcomes."),
        cq("The relative-frequency view of probability says P(A) is:", "The long-run proportion of trials in which A occurs",
           ["A personal degree of belief", "Always 1/2 for two outcomes", "The number of outcomes in A"],
           "As trials increase, the proportion settles near P(A)."),
        cq("The law of total probability writes P(B) as:", "Σ P(B | Aᵢ) P(Aᵢ) over a partition A₁, A₂, ...",
           ["P(B | A) + P(A)", "P(A) × P(B)", "1 − P(A)"], "Split B across the parts of a partition."),
        cq("Events A₁, ..., Aₖ form a partition of the sample space when they are:", "Mutually exclusive and together cover every outcome",
           ["Independent of each other", "Equally likely", "All subsets of each other"], "Exactly one of them occurs."),
    ]


# ───────────────────────── Topic 5: Random variables ─────────────────────────

def _pmf():
    k, start = random.choice([3, 4, 5]), random.choice([0, 1])
    xs = list(range(start, start + k))
    cuts = sorted(random.sample(range(1, 20), k - 1))
    ps = [(b - a) / 20 for a, b in zip([0] + cuts, cuts + [20])]
    return xs, ps


def _pmf_text(xs, ps):
    return ", ".join(f"P(X = {x}) = {fmt(p)}" for x, p in zip(xs, ps))


def t5_numerical():
    def expectation():
        xs, ps = _pmf()
        e = sum(x * p for x, p in zip(xs, ps))
        return mcq(f"A random variable X has {_pmf_text(xs, ps)}. Its expected value E(X) is:", f3(e),
                   [f3(sum(xs) / len(xs)), f3(sum(x * x * p for x, p in zip(xs, ps))), f3(e / len(xs))],
                   f"E(X) = Σ x·P(X = x) = {' + '.join(f'{x} × {fmt(p)}' for x, p in zip(xs, ps))} = {f3(e)}.")

    def variance():
        xs, ps = _pmf()
        e = sum(x * p for x, p in zip(xs, ps))
        e2 = sum(x * x * p for x, p in zip(xs, ps))
        v = e2 - e * e
        return mcq(f"A random variable X has {_pmf_text(xs, ps)}. Its variance Var(X) is:", f3(v),
                   [f3(e2), f3(math.sqrt(max(v, 0))), f3(e * e)],
                   f"E(X) = {f3(e)}, E(X²) = {f3(e2)}; Var(X) = E(X²) − [E(X)]² = {f3(e2)} − {f3(e)}² = {f3(v)}.")

    def cdf():
        xs, ps = _pmf()
        c = random.choice(xs[:-1])
        cum = sum(p for x, p in zip(xs, ps) if x <= c)
        return mcq(f"A random variable X has {_pmf_text(xs, ps)}. P(X ≤ {c}) is:", p4(cum),
                   [p4(ps[xs.index(c)]), p4(1 - cum), p4(cum - ps[0])],
                   f"P(X ≤ {c}) = {' + '.join(fmt(p) for x, p in zip(xs, ps) if x <= c)} = {p4(cum)}.")

    def missing_p():
        xs, ps = _pmf()
        j = random.randrange(len(xs))
        given = ", ".join(f"P(X = {x}) = {fmt(p)}" for i, (x, p) in enumerate(zip(xs, ps)) if i != j)
        rest = sum(p for i, p in enumerate(ps) if i != j)
        return mcq(f"X takes the values {lst(xs)} with {given} and P(X = {xs[j]}) = k. The value of k is:",
                   p4(1 - rest), [p4(rest), p4(1 / len(xs)), p4(1 - rest / 2)],
                   f"The probabilities add to 1: k = 1 − ({' + '.join(fmt(p) for i, p in enumerate(ps) if i != j)}) = 1 − {p4(rest)} = {p4(1 - rest)}.")

    def linear():
        m, v = random.randint(2, 20), random.choice([1, 2, 4, 9, 16, 25])
        a, b = random.choice([2, 3, 4, 5, -2]), random.choice([1, 3, 5, 10])
        if random.random() < 0.5:
            return mcq(f"E(X) = {m} and Var(X) = {v}. The expected value of Y = {a}X + {b} is:", str(a * m + b),
                       [str(a * m), str(m + b), str(a * (m + b))], f"E(aX + b) = aE(X) + b = {a} × {m} + {b} = {a * m + b}.")
        return mcq(f"E(X) = {m} and Var(X) = {v}. The variance of Y = {a}X + {b} is:", str(a * a * v),
                   [str(a * v), str(a * a * v + b), str(abs(a) * v + b)],
                   f"Var(aX + b) = a² Var(X) = {a * a} × {v} = {a * a * v}; adding {b} does not change it.")

    def sum_indep():
        vx, vy = random.randint(2, 30), random.randint(2, 30)
        if random.random() < 0.5:
            return mcq(f"X and Y are independent with Var(X) = {vx} and Var(Y) = {vy}. Var(X − Y) is:", str(vx + vy),
                       [str(abs(vx - vy)), str(vx * vy), fmt(math.sqrt(vx + vy))],
                       f"For independent X and Y, Var(X − Y) = Var(X) + Var(Y) = {vx} + {vy} = {vx + vy}.")
        return mcq(f"X and Y are independent with Var(X) = {vx} and Var(Y) = {vy}. The standard deviation of X + Y is:",
                   f2(math.sqrt(vx + vy)), [str(vx + vy), f2(math.sqrt(vx) + math.sqrt(vy)), f2(math.sqrt(abs(vx - vy)))],
                   f"Var(X + Y) = {vx} + {vy} = {vx + vy}; SD = √{vx + vy} = {f2(math.sqrt(vx + vy))}.")

    def with_cov():
        vx, vy = random.randint(4, 30), random.randint(4, 30)
        cov = random.choice([-3, -2, -1, 1, 2, 3, 4, 5])
        if abs(cov) >= math.sqrt(vx * vy):
            return None
        if random.random() < 0.5:
            return mcq(f"Var(X) = {vx}, Var(Y) = {vy} and Cov(X, Y) = {cov}. Var(X + Y) is:", str(vx + vy + 2 * cov),
                       [str(vx + vy), str(vx + vy + cov), str(vx + vy - 2 * cov)],
                       f"Var(X + Y) = Var(X) + Var(Y) + 2Cov(X, Y) = {vx} + {vy} + 2 × {cov} = {vx + vy + 2 * cov}.")
        r = cov / math.sqrt(vx * vy)
        return mcq(f"Var(X) = {vx}, Var(Y) = {vy} and Cov(X, Y) = {cov}. The correlation between X and Y is:", f3(r),
                   [f3(cov / (vx * vy)), f3(cov / (vx + vy)), f3(r * r)],
                   f"ρ = Cov(X, Y)/√(Var(X) Var(Y)) = {cov}/√({vx} × {vy}) = {f3(r)}.")

    return batch([expectation, variance, cdf, missing_p, linear, sum_indep, with_cov], 100)


def t5_conceptual():
    return [
        cq("A random variable is:", "A numerical value assigned to each outcome of a random experiment",
           ["A variable that is never measured", "The probability of an event", "Any letter in a formula"],
           "It turns outcomes into numbers, e.g. the number of heads in 3 tosses."),
        cq("Which of these is a discrete random variable?", "The number of defective items in a batch of 20",
           ["The time until a bulb fails", "The height of a student", "The temperature at noon"], "It takes countable values 0, 1, ..., 20."),
        cq("A probability mass function p(x) must satisfy:", "0 ≤ p(x) ≤ 1 for every x, and Σ p(x) = 1",
           ["p(x) > 1 for some x", "Σ p(x) = 0", "p(x) is increasing in x"], "These two conditions define a valid PMF."),
        cq("The cumulative distribution function F(x) = P(X ≤ x) is always:", "Non-decreasing, from 0 up to 1",
           ["Decreasing", "Equal to the PMF", "Greater than 1 for large x"], "Adding more values can only add probability."),
        cq("The expected value E(X) can be understood as:", "The long-run average of X over many repetitions",
           ["The most likely value of X", "The middle value of X", "The largest value X can take"],
           "E(X) = Σ x p(x), the probability-weighted average."),
        cq("E(aX + b) equals:", "aE(X) + b", ["a²E(X) + b", "aE(X)", "E(X) + b only"], "Expectation is linear."),
        cq("Var(aX + b) equals:", "a² Var(X)", ["a Var(X) + b", "a² Var(X) + b", "Var(X)"],
           "Shifting by b does not change spread; scaling by a multiplies variance by a²."),
        cq("If X and Y are independent, then Cov(X, Y) is:", "0", ["1", "Var(X) Var(Y)", "Undefined"],
           "Independence implies zero covariance."),
        cq("Cov(X, Y) = 0 implies that X and Y are:", "Uncorrelated, but not necessarily independent",
           ["Always independent", "Identical", "Perfectly correlated"], "Y = X² with X symmetric about 0 has zero covariance but depends on X."),
        cq("For independent X and Y, Var(X − Y) equals:", "Var(X) + Var(Y)", ["Var(X) − Var(Y)", "0", "Var(X) Var(Y)"],
           "Variances add for independent variables, even for a difference."),
        cq("Cov(X, X) equals:", "Var(X)", ["0", "1", "E(X)²"], "The covariance of a variable with itself is its variance."),
        cq("The standard deviation of a random variable is measured in:", "The same units as the variable",
           ["Squared units", "No units", "Percent"], "SD = √Var brings the units back."),
        cq("The expected value of the score on one roll of a fair six-sided die is:", "3.5", ["3", "4", "6"],
           "(1 + 2 + 3 + 4 + 5 + 6)/6 = 3.5."),
        cq("The correlation between two random variables is the covariance divided by:", "The product of their standard deviations",
           ["The sum of their variances", "Their means", "The number of observations"], "ρ = Cov(X, Y)/(σx σy)."),
        cq("For a discrete random variable, P(X = x) is given by its:", "Probability mass function",
           ["Probability density function", "Moment", "Variance"], "PMF for discrete; density for continuous variables."),
        cq("Which of these is a continuous random variable?", "The waiting time at a bus stop",
           ["The number of heads in 5 tosses", "The number of children in a family", "The score on a die"],
           "Time can take any value in an interval."),
    ]


# ───────────────────────── Topic 6: Binomial and normal distributions ─────────────────────────

def _dec(x):
    return f"{x:.6f}".rstrip("0").rstrip(".")


def t6_numerical():
    def binom_pmf():
        n, p = random.randint(4, 10), random.choice([0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
        k = min(n, max(0, round(n * p) + random.randint(-2, 2)))
        c = math.comb(n, k)
        pr = c * p ** k * (1 - p) ** (n - k)
        if pr < 0.002:
            return None
        cum = sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))
        return mcq(f"X ~ Binomial(n = {n}, p = {p}). P(X = {k}) is:", p4(pr),
                   [p4(p ** k * (1 - p) ** (n - k)), p4(min(c * p ** k, 0.99)), p4(cum)],
                   f"P(X = {k}) = C({n}, {k}) × {p}^{k} × {fmt(1 - p)}^{n - k} = {c} × {_dec(p ** k)} × {_dec((1 - p) ** (n - k))} = {p4(pr)}.")

    def binom_moments():
        n, p = random.choice([10, 12, 15, 20, 25, 30, 40, 50, 80, 100]), random.choice([0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 0.8])
        ask = random.choice(["mean", "variance", "standard deviation"])
        m, v = n * p, n * p * (1 - p)
        if ask == "mean":
            return mcq(f"X ~ Binomial(n = {n}, p = {p}). The mean of X is:", f2(m), [f2(v), f2(n * (1 - p)), f2(math.sqrt(m))],
                       f"Mean = np = {n} × {p} = {f2(m)}.")
        if ask == "variance":
            return mcq(f"X ~ Binomial(n = {n}, p = {p}). The variance of X is:", f2(v), [f2(m), f2(math.sqrt(v)), f2(n * p * p)],
                       f"Variance = np(1 − p) = {n} × {p} × {fmt(1 - p)} = {f2(v)}.")
        return mcq(f"X ~ Binomial(n = {n}, p = {p}). The standard deviation of X is:", f2(math.sqrt(v)),
                   [f2(v), f2(math.sqrt(m)), f2(math.sqrt(n * p))],
                   f"SD = √(np(1 − p)) = √({n} × {p} × {fmt(1 - p)}) = √{f2(v)} = {f2(math.sqrt(v))}.")

    def binom_at_most_one():
        n, p = random.randint(3, 10), random.choice([0.05, 0.1, 0.15, 0.2, 0.25, 0.3])
        p0, p1 = (1 - p) ** n, n * p * (1 - p) ** (n - 1)
        return mcq(f"X ~ Binomial(n = {n}, p = {p}). P(X ≤ 1) is:", p4(p0 + p1), [p4(p0), p4(p1), p4(1 - p0)],
                   f"P(X = 0) = {fmt(1 - p)}^{n} = {p4(p0)}; P(X = 1) = {n} × {p} × {fmt(1 - p)}^{n - 1} = {p4(p1)}; "
                   f"P(X ≤ 1) = {p4(p0)} + {p4(p1)} = {p4(p0 + p1)}.")

    def normal_tail():
        mu, sd = random.choice(range(50, 201, 10)), random.choice([5, 8, 10, 12, 15, 20, 25])
        z = random.choice([-2, -1.5, -1.25, -1, -0.75, -0.5, 0.25, 0.5, 0.8, 1, 1.2, 1.5, 1.75, 2, 2.25])
        x = mu + z * sd
        below = phi(z)
        if random.random() < 0.5:
            return mcq(f"X ~ Normal(mean {mu}, standard deviation {sd}). P(X < {fmt(x)}) is:", p4(below),
                       [p4(1 - below), p4(abs(below - 0.5)), p4(phi((x - mu) / sd ** 2))],
                       f"z = ({fmt(x)} − {mu})/{sd} = {fmt(z)}; P(X < {fmt(x)}) = P(Z < {fmt(z)}) = {p4(below)}.")
        return mcq(f"X ~ Normal(mean {mu}, standard deviation {sd}). P(X > {fmt(x)}) is:", p4(1 - below),
                   [p4(below), p4(abs(below - 0.5)), p4(1 - phi((x - mu) / sd ** 2))],
                   f"z = ({fmt(x)} − {mu})/{sd} = {fmt(z)}; P(X > {fmt(x)}) = 1 − P(Z < {fmt(z)}) = 1 − {p4(below)} = {p4(1 - below)}.")

    def normal_between():
        mu, sd = random.choice(range(40, 161, 10)), random.choice([4, 5, 8, 10, 12, 15])
        z1, z2 = sorted(random.sample([-2, -1.5, -1, -0.5, 0.5, 1, 1.5, 2, 2.5], 2))
        a, b = mu + z1 * sd, mu + z2 * sd
        ans = phi(z2) - phi(z1)
        return mcq(f"X ~ Normal(mean {mu}, standard deviation {sd}). P({fmt(a)} < X < {fmt(b)}) is:", p4(ans),
                   [p4(phi(z2) + phi(z1) - 1), p4(phi(z2)), p4(1 - ans)],
                   f"z₁ = ({fmt(a)} − {mu})/{sd} = {fmt(z1)}, z₂ = ({fmt(b)} − {mu})/{sd} = {fmt(z2)}; "
                   f"P = Φ({fmt(z2)}) − Φ({fmt(z1)}) = {p4(phi(z2))} − {p4(phi(z1))} = {p4(ans)}.")

    def percentile():
        mu, sd = random.choice(range(50, 201, 5)), random.choice([4, 5, 6, 8, 10, 12, 15, 20])
        pct, z = random.choice([(80, 0.84), (90, 1.28), (95, 1.645), (97.5, 1.96), (99, 2.33), (75, 0.67)])
        x = mu + z * sd
        return mcq(f"Scores are normally distributed with mean {mu} and standard deviation {sd}. Using z = {z} for the "
                   f"{fmt(pct)}th percentile, the score at that percentile is:", f2(x),
                   [f2(mu - z * sd), f2(mu + z * sd * sd), f2(mu + pct / 100 * sd)],
                   f"x = μ + zσ = {mu} + {z} × {sd} = {f2(x)}.")

    def empirical():
        mu, sd = random.choice(range(20, 201, 10)), random.choice([2, 3, 4, 5, 8, 10, 15])
        k, share = random.choice([(1, 68), (2, 95), (3, 99.7)])
        if random.random() < 0.5:
            return mcq(f"A variable is normally distributed with mean {mu} and standard deviation {sd}. By the empirical "
                       f"(68–95–99.7) rule, about what percentage of values lie between {mu - k * sd} and {mu + k * sd}?",
                       f"{fmt(share)}%", [f"{fmt(share / 2)}%", f"{fmt(100 - share)}%", "50%"],
                       f"{mu - k * sd} to {mu + k * sd} is μ ± {k}σ, which holds about {fmt(share)}% of values.")
        return mcq(f"A variable is normally distributed with mean {mu} and standard deviation {sd}. By the empirical "
                   f"(68–95–99.7) rule, about what percentage of values lie between {mu} and {mu + k * sd}?",
                   f"{fmt(share / 2)}%", [f"{fmt(share)}%", f"{fmt(100 - share)}%", f"{fmt(50 + share / 2)}%"],
                   f"μ ± {k}σ holds about {fmt(share)}%; by symmetry μ to μ + {k}σ holds half of it, {fmt(share / 2)}%.")

    return batch([binom_pmf, binom_moments, binom_at_most_one, normal_tail, normal_between, percentile, empirical], 100)


def t6_conceptual():
    return [
        cq("Which is NOT a condition for a binomial distribution?", "The trials must have different probabilities of success",
           ["A fixed number of trials n", "Independent trials", "Two outcomes on each trial"],
           "The probability of success p must be the same on every trial."),
        cq("The mean of a Binomial(n, p) random variable is:", "np", ["np(1 − p)", "√(np(1 − p))", "p/n"], "E(X) = np."),
        cq("The variance of a Binomial(n, p) random variable is:", "np(1 − p)", ["np", "n²p", "p(1 − p)"], "Var(X) = np(1 − p)."),
        cq("A binomial distribution is symmetric when:", "p = 0.5", ["n is large", "p = 0.1", "n = 1"],
           "Successes and failures are then equally likely."),
        cq("A normal distribution is:", "Bell-shaped and symmetric about its mean",
           ["Skewed to the right", "Uniform over an interval", "Defined only for whole numbers"],
           "Most values lie near the mean, fewer further away."),
        cq("For a normal distribution:", "Mean = median = mode", ["Mean > median > mode", "Mean < median", "The mode does not exist"],
           "Symmetry puts all three at the centre."),
        cq("The total area under a normal curve is:", "1", ["0.5", "100", "It depends on σ"], "It is a probability density."),
        cq("The standard normal distribution has:", "Mean 0 and standard deviation 1",
           ["Mean 1 and standard deviation 0", "Mean 0 and variance 2", "Mean 50 and standard deviation 10"], "Z = (X − μ)/σ."),
        cq("By the empirical rule, about what share of a normal distribution lies within one standard deviation of the mean?",
           "68%", ["50%", "95%", "99.7%"], "68–95–99.7 for 1, 2 and 3 standard deviations."),
        cq("Increasing the standard deviation of a normal distribution (same mean) makes the curve:", "Flatter and wider",
           ["Taller and narrower", "Shift to the right", "Skewed"], "The same area spreads over a wider range."),
        cq("Changing the mean of a normal distribution (same SD):", "Shifts the curve without changing its shape",
           ["Makes it wider", "Makes it skewed", "Changes its total area"], "μ is the location; σ is the spread."),
        cq("For a continuous random variable X, P(X = a) for a single value a is:", "0", ["1", "f(a)", "0.5"],
           "Probabilities are areas; a single point has no width."),
        cq("A uniform distribution is one in which:", "All possible outcomes are equally likely",
           ["Values near the mean are most likely", "Only two outcomes are possible", "Probabilities decrease steadily"],
           "Example: each face of a fair die has probability 1/6."),
        cq("The normal distribution approximates the binomial well when:", "np and n(1 − p) are both at least about 10",
           ["n is less than 10", "p is close to 0 with small n", "the trials are dependent"], "Then the binomial is roughly bell-shaped."),
        cq("The points of inflection of a normal curve are at:", "μ − σ and μ + σ", ["μ − 2σ and μ + 2σ", "μ only", "0 and 1"],
           "The curve changes from concave down to up one SD from the mean."),
        cq("Many natural measurements such as heights tend to follow:", "A normal distribution",
           ["A uniform distribution", "A binomial distribution with n = 1", "No pattern at all"],
           "Sums of many small effects are approximately normal."),
    ]


# ───────────────────────── Topic 7: Sampling and the Central Limit Theorem ─────────────────────────

SQ = [16, 25, 36, 49, 64, 81, 100, 144, 225, 400]


def t7_numerical():
    def se_mean():
        sigma, n = random.choice([6, 8, 10, 12, 15, 20, 24, 30, 36, 40]), random.choice(SQ)
        se = sigma / math.sqrt(n)
        return mcq(f"A population has standard deviation {sigma}. The standard error of the mean for samples of size "
                   f"{n} is:", f3(se), [f3(sigma / n), f3(sigma ** 2 / n), f3(sigma * math.sqrt(n))],
                   f"SE = σ/√n = {sigma}/√{n} = {sigma}/{int(math.sqrt(n))} = {f3(se)}.")

    def clt_tail():
        mu, sigma, n = random.choice(range(40, 201, 10)), random.choice([8, 10, 12, 15, 20, 30]), random.choice([16, 25, 36, 64, 100])
        se = sigma / math.sqrt(n)
        c = round(mu + random.choice([0.5, 1, 1.25, 1.5, 2, 2.5]) * se, 2)
        z = round((c - mu) / se, 2)
        ans = 1 - phi(z)
        return mcq(f"A population has mean {mu} and standard deviation {sigma}. For a random sample of {n}, the "
                   f"probability that the sample mean exceeds {f2(c)} is:", p4(ans),
                   [p4(1 - phi((c - mu) / sigma)), p4(phi(z)), p4(phi(z) - 0.5)],
                   f"SE = {sigma}/√{n} = {f3(se)}; z = ({f2(c)} − {mu})/{f3(se)} = {fmt(z)}; P = 1 − {p4(phi(z))} = {p4(ans)}.")

    def clt_within():
        mu, sigma, n = random.choice(range(50, 501, 50)), random.choice([10, 12, 15, 20, 30, 40]), random.choice([16, 25, 36, 49, 64, 100])
        se = sigma / math.sqrt(n)
        a = round(random.choice([0.5, 1, 1.5, 2]) * se, 2)
        z = round(a / se, 2)
        ans = 2 * phi(z) - 1
        return mcq(f"A population has mean {mu} and standard deviation {sigma}. For samples of {n}, the probability that "
                   f"the sample mean is within {f2(a)} of {mu} is:", p4(ans),
                   [p4(phi(z)), p4(2 * phi(a / sigma) - 1), p4(1 - ans)],
                   f"SE = {f3(se)}; z = {f2(a)}/{f3(se)} = {fmt(z)}; P = 2Φ({fmt(z)}) − 1 = 2 × {p4(phi(z))} − 1 = {p4(ans)}.")

    def n_for_se():
        e, k = random.choice([0.5, 1, 2, 2.5, 3, 4, 5]), random.randint(3, 15)
        sigma = e * k
        return mcq(f"A population has standard deviation {fmt(sigma)}. What sample size gives a standard error of the "
                   f"mean of {fmt(e)}?", str(k * k), [str(k), str(2 * k), str(k ** 3)],
                   f"σ/√n = {fmt(e)}, so √n = {fmt(sigma)}/{fmt(e)} = {k} and n = {k}² = {k * k}.")

    def total():
        mu, sigma, n = random.choice([5, 10, 20, 50, 75]), random.choice([1, 2, 3, 4, 5]), random.choice([25, 36, 49, 64, 100])
        sd_t = sigma * math.sqrt(n)
        z = random.choice([0.5, 1, 1.5, 2])
        t_ = n * mu + z * sd_t
        return mcq(f"Each item's weight has mean {mu} g and standard deviation {sigma} g. A box holds {n} independent "
                   f"items. The probability that the total weight exceeds {fmt(t_)} g is:", p4(1 - phi(z)),
                   [p4(1 - phi((t_ - n * mu) / (sigma * n))), p4(phi(z)), p4(1 - phi(z / 2))],
                   f"Total: mean {n} × {mu} = {n * mu}, SD = {sigma} × √{n} = {fmt(sd_t)}; z = ({fmt(t_)} − {n * mu})/{fmt(sd_t)} = {fmt(z)}; "
                   f"P = 1 − {p4(phi(z))} = {p4(1 - phi(z))}.")

    def prop_se():
        p, n = random.choice([0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75]), random.choice([50, 100, 150, 200, 400, 500, 1000])
        se = math.sqrt(p * (1 - p) / n)
        return mcq(f"The population proportion is {p}. The standard error of the sample proportion for samples of "
                   f"{n} is:", p4(se), [p4(p * (1 - p) / n), p4(math.sqrt(p / n)), p4(p / math.sqrt(n))],
                   f"SE = √(p(1 − p)/n) = √({p} × {fmt(1 - p)}/{n}) = {p4(se)}.")

    def prop_tail():
        p, n = random.choice([0.2, 0.3, 0.4, 0.5, 0.6]), random.choice([100, 200, 400, 625, 900])
        se = math.sqrt(p * (1 - p) / n)
        c = round(p + random.choice([0.5, 1, 1.5, 2]) * se, 4)
        z = round((c - p) / se, 2)
        return mcq(f"In a large population a proportion {p} have a certain trait. In a random sample of {n}, the "
                   f"probability that the sample proportion exceeds {p4(c)} is approximately:", p4(1 - phi(z)),
                   [p4(phi(z)), p4(1 - phi(z * se)), p4(1 - c)],
                   f"SE = √({p} × {fmt(1 - p)}/{n}) = {p4(se)}; z = ({p4(c)} − {p})/{p4(se)} = {fmt(z)}; "
                   f"P = 1 − {p4(phi(z))} = {p4(1 - phi(z))}.")

    return batch([se_mean, clt_tail, clt_within, n_for_se, total, prop_se, prop_tail], 100)


def t7_conceptual():
    return [
        cq("The Central Limit Theorem says that, for large samples, the sampling distribution of the sample mean is:",
           "Approximately normal, whatever the shape of the population",
           ["Exactly the same shape as the population", "Always uniform", "Normal only if the population is normal"],
           "Averages of many independent values tend to a normal distribution."),
        cq("A common rule of thumb for 'large enough' in the Central Limit Theorem is:", "n ≥ 30",
           ["n ≥ 2", "n ≥ 1000 always", "n equal to the population size"], "Strongly skewed populations may need more."),
        cq("The mean of the sampling distribution of the sample mean equals:", "The population mean μ",
           ["μ/n", "μ/√n", "The sample standard deviation"], "x̄ is an unbiased estimator of μ."),
        cq("The standard error of the mean is:", "σ/√n", ["σ/n", "σ√n", "σ²/n²"], "Spread of x̄ shrinks with √n."),
        cq("To halve the standard error of the mean, the sample size must be multiplied by:", "4", ["2", "√2", "8"],
           "SE ∝ 1/√n, so n must increase fourfold."),
        cq("If the population itself is normal, the sample mean is normally distributed:", "For any sample size",
           ["Only for n ≥ 30", "Never", "Only for n = 1"], "Sums of normal variables are normal."),
        cq("The sampling distribution of a statistic is:", "The distribution of its values over all possible samples",
           ["The distribution of the data in one sample", "The population distribution", "A list of the sample values"],
           "It describes how the statistic varies from sample to sample."),
        cq("In a simple random sample:", "Every possible sample of size n has the same chance of being chosen",
           ["Only volunteers take part", "The population is split into groups and whole groups are taken", "Every 10th person is taken"],
           "Each member, and each sample, is equally likely."),
        cq("Dividing a population into groups by age and sampling randomly within each group is:", "Stratified sampling",
           ["Cluster sampling", "Systematic sampling", "Convenience sampling"], "Strata are sampled separately."),
        cq("Randomly choosing a few schools and surveying every student in them is:", "Cluster sampling",
           ["Stratified sampling", "Simple random sampling", "Quota sampling"], "Whole clusters are selected."),
        cq("Choosing every 20th name from a list after a random start is:", "Systematic sampling",
           ["Cluster sampling", "Stratified sampling", "Snowball sampling"], "A fixed interval after a random start."),
        cq("Sampling bias occurs when:", "The sample does not represent the population",
           ["The sample is chosen at random", "The sample size is large", "The population is normal"],
           "Example: surveying only city residents to estimate national opinion."),
        cq("Surveying only the people who walk past a shop is an example of:", "Convenience sampling, which risks bias",
           ["Stratified random sampling", "A census", "Cluster sampling"], "Those easiest to reach are not representative."),
        cq("The difference between a sample statistic and the population parameter caused by chance is the:", "Sampling error",
           ["Non-sampling error", "Measurement bias", "Response bias"], "It shrinks as the sample size grows."),
        cq("The law of large numbers says that as the sample size grows, the sample mean:", "Gets closer to the population mean",
           ["Becomes normal", "Moves away from the population mean", "Equals the median"], "Averages stabilise around μ."),
        cq("Studying every member of the population is called a:", "Census", ["Sample", "Survey of a stratum", "Pilot study"],
           "A census covers the whole population."),
        cq("Which of these reduces the standard error of the mean?", "A larger sample size",
           ["A larger population standard deviation", "A smaller sample", "Biased selection"], "SE = σ/√n."),
        cq("A population is:", "The whole group being studied", ["A small part of the group", "A list of statistics", "A sampling method"],
           "A sample is a subset taken from it."),
    ]


# ───────────────────────── Topic 8: Confidence intervals ─────────────────────────

def t8_numerical():
    def ci_mean_z():
        lvl = random.choice([90, 95, 99])
        z = Z[lvl]
        xbar, sigma, n = random.choice(range(20, 301, 5)), random.choice([4, 5, 6, 8, 10, 12, 15, 20]), random.choice(SQ[:8])
        me = z * sigma / math.sqrt(n)
        ask = random.choice(["margin of error", "lower limit", "upper limit"])
        ans = {"margin of error": me, "lower limit": xbar - me, "upper limit": xbar + me}[ask]
        wr = {"margin of error": [z * sigma / n, sigma / math.sqrt(n), 1.645 * sigma / math.sqrt(n) if lvl != 90 else 1.96 * sigma / math.sqrt(n)],
              "lower limit": [xbar - z * sigma / n, xbar - sigma / math.sqrt(n), xbar - z * sigma],
              "upper limit": [xbar + z * sigma / n, xbar + sigma / math.sqrt(n), xbar + z * sigma]}[ask]
        return mcq(f"A sample of {n} has mean {xbar}; the population standard deviation is {sigma}. For a {lvl}% "
                   f"confidence interval for the mean (z = {z}), the {ask} is:", f2(ans), [f2(w) for w in wr],
                   f"Margin of error = z × σ/√n = {z} × {sigma}/√{n} = {f2(me)}"
                   + ("." if ask == "margin of error" else
                      f"; {ask} = {xbar} {'−' if ask == 'lower limit' else '+'} {f2(me)} = {f2(ans)}."))

    def ci_mean_t():
        df = random.choice(list(T))
        n = df + 1
        lvl = random.choice([90, 95, 99])
        t = T[df][LEVEL[lvl]]
        xbar, s = random.choice(range(10, 201, 5)), random.choice([2, 3, 4, 5, 6, 8, 10, 12])
        me = t * s / math.sqrt(n)
        zv = Z[lvl]
        return mcq(f"A sample of {n} has mean {xbar} and standard deviation {s} (population standard deviation unknown). "
                   f"With t = {t} ({df} degrees of freedom), the margin of error of a {lvl}% confidence interval for the "
                   f"mean is:", f2(me), [f2(zv * s / math.sqrt(n)), f2(t * s / n), f2(t * s)],
                   f"Margin of error = t × s/√n = {t} × {s}/√{n} = {f2(me)}.")

    def ci_prop():
        lvl = random.choice([90, 95, 99])
        z = Z[lvl]
        n = random.choice([100, 150, 200, 250, 400, 500, 800, 1000])
        x = random.randint(n // 10, n * 7 // 10)
        ph = x / n
        se = math.sqrt(ph * (1 - ph) / n)
        me = z * se
        return mcq(f"In a sample of {n}, {x} say 'yes'. The margin of error of a {lvl}% confidence interval for the "
                   f"proportion (z = {z}) is:", p4(me), [p4(z * ph * (1 - ph) / n), p4(se), p4(z * math.sqrt(ph / n))],
                   f"p̂ = {x}/{n} = {p4(ph)}; SE = √({p4(ph)} × {p4(1 - ph)}/{n}) = {p4(se)}; "
                   f"margin = {z} × {p4(se)} = {p4(me)}.")

    def n_mean():
        lvl = random.choice([90, 95, 99])
        z = Z[lvl]
        sigma, e = random.choice([5, 8, 10, 12, 15, 20, 25]), random.choice([1, 2, 2.5, 3, 4, 5])
        raw = (z * sigma / e) ** 2
        n = math.ceil(raw - 1e-9)
        return mcq(f"The population standard deviation is {sigma}. The smallest sample that estimates the mean to within "
                   f"±{fmt(e)} with {lvl}% confidence (z = {z}) is:", str(n),
                   [str(math.ceil(z * sigma / e)), str(math.ceil((sigma / e) ** 2)), str(math.ceil(raw * 2))],
                   f"n = (zσ/E)² = ({z} × {sigma}/{fmt(e)})² = {f2(raw)}, rounded up to {n}.")

    def n_prop():
        lvl = random.choice([90, 95, 99])
        z = Z[lvl]
        e = random.choice([0.02, 0.025, 0.03, 0.04, 0.05])
        p = random.choice([0.5, 0.5, 0.3, 0.2, 0.4])
        raw = z * z * p * (1 - p) / (e * e)
        n = math.ceil(raw - 1e-9)
        return mcq(f"To estimate a proportion to within ±{fmt(e)} with {lvl}% confidence (z = {z}), using p = {p} as the "
                   f"planning value, the sample size needed is:", str(n),
                   [str(math.ceil(z * p * (1 - p) / e)), str(math.ceil(raw / 2)), str(math.ceil(p * (1 - p) / (e * e)))],
                   f"n = z² p(1 − p)/E² = {z}² × {p} × {fmt(1 - p)}/{fmt(e)}² = {f2(raw)}, rounded up to {n}.")

    def width_change():
        w, k = random.choice([4, 6, 8, 10, 12, 20]), random.choice([4, 9, 16, 25])
        return mcq(f"A confidence interval for a mean has width {w}. If the sample size is multiplied by {k} (everything "
                   f"else unchanged), the new width is about:", fmt(w / math.sqrt(k)), [fmt(w / k), str(w * k), fmt(w * math.sqrt(k))],
                   f"Width ∝ 1/√n, so the new width = {w}/√{k} = {fmt(w / math.sqrt(k))}.")

    return batch([ci_mean_z, ci_mean_t, ci_prop, n_mean, n_prop, width_change], 100)


def t8_conceptual():
    return [
        cq("A 95% confidence interval for μ means that:", "In repeated sampling, about 95% of such intervals contain μ",
           ["There is a 95% chance that μ lies in this particular interval", "95% of the data lie in the interval", "μ changes 95% of the time"],
           "The confidence is in the method; a computed interval either contains μ or not."),
        cq("Increasing the confidence level (same data) makes the interval:", "Wider", ["Narrower", "Unchanged", "Shift to the right"],
           "More confidence needs a larger multiplier."),
        cq("Increasing the sample size (same confidence) makes the interval:", "Narrower", ["Wider", "Unchanged", "Biased"],
           "The standard error σ/√n shrinks."),
        cq("When the population standard deviation is unknown and the sample is small, the interval for a mean uses:", "The t distribution with n − 1 degrees of freedom",
           ["The z distribution with σ = 1", "The binomial distribution", "No multiplier at all"], "s replaces σ, adding uncertainty."),
        cq("Compared with the standard normal, the t distribution has:", "Heavier tails",
           ["Lighter tails", "A different centre", "No symmetry"], "It allows for the extra uncertainty in s; it approaches z as df grows."),
        cq("The margin of error of a confidence interval is:", "Half its width", ["Its full width", "The point estimate", "The standard deviation"],
           "Interval = estimate ± margin of error."),
        cq("A single value used to estimate a parameter, such as x̄ for μ, is a:", "Point estimate",
           ["Confidence interval", "Margin of error", "Test statistic"], "An interval estimate gives a range instead."),
        cq("To halve the margin of error for a mean, the sample size must be about:", "Four times as large",
           ["Twice as large", "Half as large", "The same"], "Margin ∝ 1/√n."),
        cq("The z multiplier for a 95% confidence interval is:", "1.96", ["1.645", "2.576", "1.28"], "95% two-sided: z = 1.96."),
        cq("When planning a sample for a proportion with no prior estimate, use p = 0.5 because it:", "Gives the largest (safest) sample size",
           ["Gives the smallest sample", "Makes the interval exact", "Is the true proportion"], "p(1 − p) is largest at 0.5."),
        cq("The usual large-sample interval for a proportion needs:", "At least about 10 successes and 10 failures in the sample",
           ["A sample smaller than 30", "A known population variance", "A normal population"], "So the normal approximation holds."),
        cq("A 95% confidence interval for μ of (48, 56) means a two-sided test of H₀: μ = 60 at the 5% level would:", "Reject H₀, since 60 is outside the interval",
           ["Not reject H₀", "Give no information", "Accept H₀ as true"], "Values outside the interval are rejected at α = 1 − confidence."),
        cq("The degrees of freedom for a one-sample t interval with n observations is:", "n − 1", ["n", "n + 1", "2n"],
           "One degree of freedom is used to estimate the mean."),
        cq("A confidence interval for a mean becomes wider when:", "The data are more variable",
           ["The sample size increases", "The confidence level decreases", "The mean is larger"], "A larger s or σ gives a larger SE."),
        cq("A confidence interval for a proportion is centred at:", "The sample proportion p̂", ["0.5", "The population proportion", "The margin of error"],
           "p̂ ± z √(p̂(1 − p̂)/n)."),
        cq("Confidence intervals estimate:", "Population parameters", ["Sample statistics", "Individual data values", "Test results only"],
           "They give plausible values for μ, p, and so on."),
    ]


# ───────────────────────── Topic 9: Hypothesis testing ─────────────────────────

ZCRIT = {("two-sided", 0.10): 1.645, ("two-sided", 0.05): 1.96, ("two-sided", 0.01): 2.576,
         ("one-sided", 0.10): 1.282, ("one-sided", 0.05): 1.645, ("one-sided", 0.01): 2.326}


def t9_numerical():
    def z_stat():
        mu0, sigma, n = random.choice(range(20, 201, 10)), random.choice([4, 5, 6, 8, 10, 12, 15]), random.choice(SQ[:8])
        target = random.choice([-2.5, -2, -1.5, -1.2, -0.8, 0.6, 1.1, 1.4, 1.8, 2.2, 2.6, 3])
        xbar = round(mu0 + target * sigma / math.sqrt(n), 2)          # the mean as printed
        z = (xbar - mu0) / (sigma / math.sqrt(n))                      # the answer follows from it
        return mcq(f"H₀: μ = {mu0}. A sample of {n} has mean {f2(xbar)}; the population standard deviation is {sigma}. "
                   f"The z test statistic is:", f2(z), [f2((xbar - mu0) / sigma), f2((xbar - mu0) / (sigma / n)), f2(-z)],
                   f"z = (x̄ − μ₀)/(σ/√n) = ({f2(xbar)} − {mu0})/({sigma}/√{n}) = {f2(z)}.")

    def t_stat():
        mu0, s, n = random.choice(range(10, 151, 5)), random.choice([2, 3, 4, 5, 6, 8, 10]), random.choice([9, 16, 25, 36])
        target = random.choice([-2.8, -2.1, -1.5, -0.9, 0.7, 1.3, 1.9, 2.4, 3.1])
        xbar = round(mu0 + target * s / math.sqrt(n), 2)
        t = (xbar - mu0) / (s / math.sqrt(n))
        return mcq(f"H₀: μ = {mu0}. A sample of {n} has mean {f2(xbar)} and standard deviation {s}. The t test statistic is:",
                   f2(t), [f2((xbar - mu0) / s), f2((xbar - mu0) / (s / n)), f2(t * math.sqrt(n))],
                   f"t = (x̄ − μ₀)/(s/√n) = ({f2(xbar)} − {mu0})/({s}/√{n}) = {f2(t)}.")

    def p_value():
        z = random.choice([0.5, 0.84, 1.04, 1.28, 1.5, 1.64, 1.75, 1.96, 2.05, 2.33, 2.5, 2.81, 3])
        z = -z if random.random() < 0.3 else z
        sides = random.choice(["two-sided", "one-sided (upper-tail)"])
        upper = 1 - phi(z)
        if sides == "two-sided":
            ans = 2 * (1 - phi(abs(z)))
            sol = f"p = 2 × P(Z > |{fmt(z)}|) = 2 × (1 − {p4(phi(abs(z)))}) = {p4(ans)}."
            wr = [upper if z > 0 else phi(z), phi(abs(z)), 1 - ans]
        else:
            if z < 0:
                return None
            ans = upper
            sol = f"p = P(Z > {fmt(z)}) = 1 − {p4(phi(z))} = {p4(ans)}."
            wr = [2 * ans, phi(z), ans / 2]
        return mcq(f"A z test gives the test statistic z = {fmt(z)}. The {sides} p-value is:", p4(ans), [p4(w) for w in wr], sol)

    def critical():
        sides, alpha = random.choice(list(ZCRIT))
        cv = ZCRIT[(sides, alpha)]
        other = ZCRIT[("one-sided" if sides == "two-sided" else "two-sided", alpha)]
        return mcq(f"For a {sides} z test at significance level α = {alpha}, the critical value (magnitude) of z is:",
                   fmt(cv), [fmt(other), fmt(1 - alpha), fmt(alpha * 10)],
                   f"A {sides} test at α = {alpha} puts {'α/2 in each tail' if sides == 'two-sided' else 'all of α in one tail'}: "
                   f"z = {fmt(cv)}.")

    def decision():
        alpha = random.choice([0.05, 0.01, 0.10])
        cv = ZCRIT[("two-sided", alpha)]
        z = round(random.uniform(0.3, 3.4), 2) * random.choice([1, -1])
        if abs(abs(z) - cv) < 0.03:
            return None
        reject = abs(z) > cv
        right = "Reject H₀" if reject else "Do not reject H₀"
        wrong = ["Do not reject H₀" if reject else "Reject H₀", "Accept H₀ as proven true", "Reject H₁ and accept H₀ with certainty"]
        return mcq(f"A two-sided z test at α = {alpha} gives z = {fmt(z)}. The correct decision is:", right, wrong,
                   f"Critical value {fmt(cv)}; |z| = {fmt(abs(z))} {'>' if reject else '<'} {fmt(cv)}, so {right.lower()}.")

    def two_sample():
        m1, m2 = random.choice(range(50, 101, 2)), random.choice(range(50, 101, 2))
        if m1 == m2:
            return None
        s1, s2 = random.choice([6, 8, 10, 12]), random.choice([5, 8, 9, 12])
        n1, n2 = random.choice([36, 49, 64, 100]), random.choice([25, 36, 64, 100])
        se = math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
        z = (m1 - m2) / se
        return mcq(f"Two independent samples: n₁ = {n1}, mean {m1}, σ₁ = {s1}; n₂ = {n2}, mean {m2}, σ₂ = {s2}. The z "
                   f"statistic for H₀: μ₁ = μ₂ is:", f2(z),
                   [f2((m1 - m2) / math.sqrt(s1 ** 2 + s2 ** 2)), f2((m1 - m2) / (s1 / n1 + s2 / n2)), f2((m1 - m2) / (s1 + s2))],
                   f"SE = √({s1}²/{n1} + {s2}²/{n2}) = {f3(se)}; z = ({m1} − {m2})/{f3(se)} = {f2(z)}.")

    def power():
        beta = random.choice([round(0.05 + 0.01 * i, 2) for i in range(36)])
        return mcq(f"A test has probability of a Type II error β = {beta}. Its power is:", fmt(1 - beta),
                   [fmt(beta), fmt(1 - beta / 2), fmt(beta / 2)], f"Power = 1 − β = 1 − {beta} = {fmt(1 - beta)}.")

    return batch([z_stat, t_stat, p_value, critical, decision, two_sample, power], 100)


def t9_conceptual():
    return [
        cq("A Type I error is:", "Rejecting H₀ when H₀ is true", ["Not rejecting H₀ when H₀ is false", "Rejecting H₁ when H₁ is true", "Using the wrong test"],
           "Its probability is the significance level α."),
        cq("A Type II error is:", "Not rejecting H₀ when H₀ is false", ["Rejecting H₀ when H₀ is true", "Choosing α too large", "A computing mistake"],
           "Its probability is β."),
        cq("The significance level α is:", "The probability of a Type I error", ["The probability of a Type II error", "The power", "The p-value"],
           "It is chosen before looking at the data."),
        cq("The power of a test is:", "The probability of rejecting H₀ when it is false", ["The probability of a Type I error", "α + β", "The p-value"],
           "Power = 1 − β."),
        cq("The p-value is:", "The probability, if H₀ is true, of a result at least as extreme as the one observed",
           ["The probability that H₀ is true", "The probability that H₁ is true", "The significance level"],
           "Small p-values are evidence against H₀."),
        cq("With α = 0.05 and a p-value of 0.03, we:", "Reject H₀", ["Do not reject H₀", "Accept H₀", "Change α to 0.01"],
           "p < α leads to rejecting H₀."),
        cq("'Failing to reject H₀' means:", "The data do not give enough evidence against H₀",
           ["H₀ has been proved true", "H₁ has been proved true", "The test was done wrongly"], "Absence of evidence is not proof of H₀."),
        cq("The null hypothesis H₀ usually states:", "No effect or no difference", ["The effect the researcher hopes to show", "That the sample is biased", "The sample mean"],
           "H₁ states the effect or difference."),
        cq("A two-tailed test is used when the alternative hypothesis is:", "μ ≠ μ₀", ["μ > μ₀", "μ < μ₀", "μ = μ₀"],
           "Departures in either direction count."),
        cq("For a fixed sample size, making α smaller:", "Makes a Type II error more likely", ["Makes a Type II error less likely", "Increases power", "Has no effect on β"],
           "A stricter test rejects less often, including when H₀ is false."),
        cq("Increasing the sample size (same α) generally:", "Increases the power of the test", ["Decreases power", "Increases α", "Has no effect"],
           "A smaller standard error makes real effects easier to detect."),
        cq("A test statistic measures:", "How far the sample result is from H₀, in standard-error units",
           ["The probability that H₀ is true", "The sample size", "The population mean"], "e.g. z = (x̄ − μ₀)/(σ/√n)."),
        cq("To test a mean when σ is unknown and the sample is small, use:", "A t test with n − 1 degrees of freedom",
           ["A z test with s = 1", "A chi-square test", "No test is possible"], "s estimates σ; the t distribution allows for that."),
        cq("Measurements on the same people before and after a training programme are best compared with a:", "Paired t test",
           ["Two-sample z test on independent groups", "Test of a proportion", "Chi-square test"], "Analyse the differences within each person."),
        cq("A statistically significant result:", "May still be too small to matter in practice",
           ["Is always practically important", "Proves causation", "Means the effect is large"], "With large samples tiny effects become significant."),
        cq("The rejection (critical) region is:", "The set of test-statistic values that lead to rejecting H₀",
           ["The values that support H₀", "The confidence interval", "The sample data"], "It is fixed by α and the alternative."),
        cq("If the 95% confidence interval for μ contains μ₀, a two-sided test at α = 0.05 will:", "Not reject H₀: μ = μ₀",
           ["Reject H₀", "Reject H₀ only if n > 30", "Accept H₁"], "Tests and intervals agree."),
        cq("A one-sided test with H₁: μ > μ₀ puts the rejection region:", "In the upper tail only", ["In both tails", "In the lower tail", "In the middle"],
           "Only large values of the statistic count against H₀."),
    ]


# ───────────────────────── Topic 10: Simple linear regression ─────────────────────────

def t10_numerical():
    def slope_ss():
        sxx = random.choice([10, 20, 25, 40, 50, 64, 80, 100])
        b1 = random.choice([-2.5, -1.5, -0.8, -0.4, 0.3, 0.5, 0.75, 1.2, 1.6, 2, 2.5, 3])
        sxy = round(b1 * sxx, 2)
        syy = round(abs(sxy) * random.uniform(1.5, 4), 1)
        return mcq(f"For a set of (x, y) data, Sxx = {sxx}, Sxy = {fmt(sxy)} and Syy = {fmt(syy)}. The least-squares slope b₁ is:",
                   f3(sxy / sxx), [f3(sxx / sxy), f3(sxy / syy), f3(sxy / math.sqrt(sxx * syy))],
                   f"b₁ = Sxy/Sxx = {fmt(sxy)}/{sxx} = {f3(sxy / sxx)}.")

    def slope_r():
        r = random.choice([-0.9, -0.7, -0.5, 0.4, 0.6, 0.75, 0.85, 0.95])
        sx, sy = random.choice([2, 3, 4, 5, 8, 10]), random.choice([3, 5, 6, 9, 12, 15, 20])
        return mcq(f"The correlation between x and y is {r}, with s_x = {sx} and s_y = {sy}. The slope of the regression "
                   f"of y on x is:", f3(r * sy / sx), [f3(r * sx / sy), f3(r), f3(sy / sx)],
                   f"b₁ = r × s_y/s_x = {r} × {sy}/{sx} = {f3(r * sy / sx)}.")

    def intercept():
        xbar, ybar = random.choice(range(2, 41)), random.choice(range(10, 201, 5))
        b1 = random.choice([-3, -2, -1.5, -0.5, 0.5, 1.2, 1.5, 2, 2.5, 4])
        b0 = ybar - b1 * xbar
        return mcq(f"A regression line has slope b₁ = {fmt(b1)}; the means are x̄ = {xbar} and ȳ = {ybar}. The intercept b₀ is:",
                   f2(b0), [f2(ybar + b1 * xbar), f2(xbar - b1 * ybar), f2(ybar / xbar)],
                   f"b₀ = ȳ − b₁x̄ = {ybar} − {fmt(b1)} × {xbar} = {f2(b0)}.")

    def predict():
        b0, b1 = random.choice(range(-20, 81, 5)), random.choice([-2.5, -1.2, -0.6, 0.4, 0.8, 1.5, 2, 3.2, 4.5])
        x = random.choice(range(1, 61))
        yhat = b0 + b1 * x
        return mcq(f"The fitted line is ŷ = {b0} + {fmt(b1)}x. The predicted value of y at x = {x} is:", f2(yhat),
                   [f2(b0 * x + b1), f2(b1 * x), f2(b0 + b1 + x)], f"ŷ = {b0} + {fmt(b1)} × {x} = {f2(yhat)}.")

    def residual():
        b0, b1 = random.choice(range(0, 51, 5)), random.choice([0.5, 1.2, 1.5, 2, 2.5, 3])
        x = random.randint(2, 30)
        yhat = b0 + b1 * x
        y = round(yhat + random.choice([-6, -4.5, -3, -1.5, 1, 2.5, 4, 5.5]), 1)
        return mcq(f"The fitted line is ŷ = {b0} + {fmt(b1)}x. An observation has x = {x} and y = {fmt(y)}. Its residual is:",
                   f2(y - yhat), [f2(yhat - y), f2(yhat), f2(y - b1 * x)],
                   f"ŷ = {b0} + {fmt(b1)} × {x} = {f2(yhat)}; residual = y − ŷ = {fmt(y)} − {f2(yhat)} = {f2(y - yhat)}.")

    def r_squared():
        sst = random.choice([200, 250, 400, 500, 640, 800, 1000, 1200])
        r2 = random.choice([0.36, 0.45, 0.5, 0.64, 0.72, 0.81, 0.9])
        sse = round(sst * (1 - r2))
        if random.random() < 0.5:
            return mcq(f"In a simple regression, SST = {sst} and SSE = {sse}. The coefficient of determination R² is:",
                       f3(1 - sse / sst), [f3(sse / sst), f3(math.sqrt(1 - sse / sst)), f3((sst - sse) / sse)],
                       f"R² = 1 − SSE/SST = 1 − {sse}/{sst} = {f3(1 - sse / sst)}.")
        ssr = sst - sse
        return mcq(f"In a simple regression, SSR = {ssr} and SST = {sst}. The coefficient of determination R² is:",
                   f3(ssr / sst), [f3(sse / sst), f3(ssr / sse), f3(math.sqrt(ssr / sst))],
                   f"R² = SSR/SST = {ssr}/{sst} = {f3(ssr / sst)}.")

    def see():
        n = random.choice([10, 12, 15, 18, 20, 22, 25, 30])
        sse = random.choice([18, 32, 40, 50, 72, 98, 128, 162, 200])
        se = math.sqrt(sse / (n - 2))
        return mcq(f"A simple regression on n = {n} points has SSE = {sse}. The standard error of the estimate is:",
                   f3(se), [f3(math.sqrt(sse / n)), f3(sse / (n - 2)), f3(math.sqrt(sse / (n - 1)))],
                   f"s_e = √(SSE/(n − 2)) = √({sse}/{n - 2}) = {f3(se)}.")

    def t_slope():
        b1 = random.choice([0.42, 0.75, 1.2, 1.8, 2.4, -0.6, -1.5, 3.1])
        se = random.choice([0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8])
        return mcq(f"A fitted slope is b₁ = {fmt(b1)} with standard error {fmt(se)}. The t statistic for H₀: β₁ = 0 is:",
                   f2(b1 / se), [f2(b1 * se), f2(se / b1), f2((b1 / se) ** 2)],
                   f"t = b₁/SE(b₁) = {fmt(b1)}/{fmt(se)} = {f2(b1 / se)}.")

    def f_stat():
        n = random.choice([12, 15, 20, 22, 27, 32])
        ssr, sse = random.choice([120, 180, 240, 300, 450]), random.choice([60, 80, 100, 150, 200, 250])
        mse = sse / (n - 2)
        f = ssr / mse
        return mcq(f"A simple regression on n = {n} points has SSR = {ssr} and SSE = {sse}. The F statistic is:",
                   f2(f), [f2(ssr / sse), f2(ssr / (sse / n)), f2(sse / ssr * (n - 2))],
                   f"MSR = {ssr}/1 = {ssr}; MSE = {sse}/{n - 2} = {f3(mse)}; F = MSR/MSE = {ssr}/{f3(mse)} = {f2(f)}.")

    return batch([slope_ss, slope_r, intercept, predict, residual, r_squared, see, t_slope, f_stat], 100)


def t10_conceptual():
    return [
        cq("The least-squares regression line is chosen to minimise:", "The sum of squared residuals",
           ["The sum of the residuals", "The largest residual", "The correlation coefficient"], "It minimises Σ(y − ŷ)²."),
        cq("In ŷ = b₀ + b₁x, the slope b₁ is:", "The predicted change in y for a one-unit increase in x",
           ["The value of y when x = 0", "The correlation between x and y", "The average of y"], "Slope = rise per unit of x."),
        cq("In ŷ = b₀ + b₁x, the intercept b₀ is:", "The predicted y when x = 0", ["The change in y per unit x", "The mean of x", "The residual"],
           "It may have no practical meaning if x = 0 is outside the data."),
        cq("R² (the coefficient of determination) measures:", "The proportion of the variation in y explained by the regression",
           ["The slope of the line", "The average residual", "The probability that the model is correct"], "R² = SSR/SST."),
        cq("In simple linear regression, R² equals:", "The square of the correlation coefficient r", ["r", "√r", "1 − r"],
           "With one predictor, R² = r²."),
        cq("A residual is:", "Observed y minus predicted y", ["Predicted y minus x", "The slope times x", "The squared error of the slope"],
           "e = y − ŷ."),
        cq("A residual plot showing a funnel shape (spread growing with x) indicates:", "Non-constant variance (heteroscedasticity)",
           ["A perfect fit", "Independence of errors", "A negative slope"], "The equal-variance assumption fails."),
        cq("A curved pattern in a residual plot suggests:", "The relationship is not linear", ["The model is perfect", "The errors have constant variance", "There are no outliers"],
           "Try a transformation or a curved term."),
        cq("Using a regression line to predict far outside the range of the observed x values is called:", "Extrapolation, which is risky",
           ["Interpolation, which is safe", "Residual analysis", "Standardisation"], "The linear pattern may not continue."),
        cq("The standard error of the estimate s_e measures:", "The typical size of the residuals",
           ["The standard error of the slope only", "The correlation", "The mean of x"], "s_e = √(SSE/(n − 2))."),
        cq("The t test for the slope tests:", "H₀: β₁ = 0, i.e. no linear relationship", ["H₀: β₀ = 0 only", "H₀: R² = 1", "H₀: residuals are large"],
           "If β₁ = 0, x does not help predict y linearly."),
        cq("In simple linear regression, the F statistic for the model equals:", "The square of the t statistic for the slope",
           ["The t statistic", "R²", "1 − R²"], "With one predictor, F = t²."),
        cq("The degrees of freedom for error in simple linear regression with n points is:", "n − 2", ["n − 1", "n", "2"],
           "Two parameters, b₀ and b₁, are estimated."),
        cq("Which is NOT an assumption of simple linear regression?", "The x values must be normally distributed",
           ["The errors have constant variance", "The errors are independent", "The relationship is linear"],
           "The assumptions concern the errors, not the distribution of x."),
        cq("SST, the total sum of squares, equals:", "SSR + SSE", ["SSR − SSE", "SSR × SSE", "SSE only"],
           "Total variation = explained + unexplained."),
        cq("A strong correlation between two variables shows:", "A strong linear association, not necessarily causation",
           ["That x causes y", "That y causes x", "That the relationship is non-linear"], "Correlation does not prove cause."),
        cq("A point with an x value far from the others, which can pull the fitted line, has high:", "Leverage",
           ["Residual only", "R²", "Correlation"], "High-leverage points can be influential."),
        cq("Residual analysis is used to:", "Check whether the model's assumptions hold",
           ["Compute the slope", "Choose the sample size", "Find the mean of y"], "Patterns in residuals reveal problems."),
    ]


# ───────────────────────── Topic 11: Multiple regression ─────────────────────────

def t11_numerical():
    def predict():
        b0 = random.choice(range(-10, 51, 5))
        b1, b2 = random.choice([0.5, 1.2, 2, 3.5, -1.5, -0.8]), random.choice([0.25, 0.6, 1.5, 4, -2, -0.5])
        x1, x2 = random.randint(1, 20), random.randint(1, 30)
        y = b0 + b1 * x1 + b2 * x2
        return mcq(f"A fitted model is ŷ = {b0} + {fmt(b1)}x₁ + {fmt(b2)}x₂. The prediction at x₁ = {x1}, x₂ = {x2} is:",
                   f2(y), [f2(b0 + b1 * x2 + b2 * x1), f2(b1 * x1 + b2 * x2), f2(b0 + (b1 + b2) * (x1 + x2))],
                   f"ŷ = {b0} + {fmt(b1)} × {x1} + {fmt(b2)} × {x2} = {f2(y)}.")

    def adj_r2():
        n, k = random.choice([20, 25, 30, 40, 50, 60]), random.choice([2, 3, 4, 5])
        r2 = random.choice([0.45, 0.52, 0.6, 0.68, 0.75, 0.82, 0.9])
        adj = 1 - (1 - r2) * (n - 1) / (n - k - 1)
        return mcq(f"A model with k = {k} predictors fitted to n = {n} observations has R² = {r2}. The adjusted R² is:",
                   f3(adj), [f3(r2), f3(1 - (1 - r2) * n / (n - k)), f3(r2 * (n - 1) / (n - k - 1))],
                   f"Adjusted R² = 1 − (1 − R²)(n − 1)/(n − k − 1) = 1 − {fmt(1 - r2)} × {n - 1}/{n - k - 1} = {f3(adj)}.")

    def f_from_r2():
        n, k = random.choice([20, 25, 30, 40, 50]), random.choice([2, 3, 4])
        r2 = random.choice([0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
        f = (r2 / k) / ((1 - r2) / (n - k - 1))
        return mcq(f"A regression with k = {k} predictors on n = {n} observations has R² = {r2}. The overall F statistic is:",
                   f2(f), [f2(r2 / (1 - r2)), f2((r2 / k) / ((1 - r2) / (n - 1))), f2(r2 * (n - k - 1))],
                   f"F = (R²/k)/((1 − R²)/(n − k − 1)) = ({r2}/{k})/({fmt(1 - r2)}/{n - k - 1}) = {f2(f)}.")

    def f_from_ss():
        n, k = random.choice([24, 30, 36, 45]), random.choice([2, 3, 4])
        ssr, sse = random.choice([300, 450, 600, 900]), random.choice([200, 300, 400, 500])
        msr, mse = ssr / k, sse / (n - k - 1)
        return mcq(f"A regression with k = {k} predictors on n = {n} observations has SSR = {ssr} and SSE = {sse}. The F "
                   f"statistic is:", f2(msr / mse), [f2(ssr / sse), f2((ssr / k) / (sse / (n - 1))), f2(ssr / (sse / (n - k)))],
                   f"MSR = {ssr}/{k} = {f3(msr)}; MSE = {sse}/{n - k - 1} = {f3(mse)}; F = {f3(msr)}/{f3(mse)} = {f2(msr / mse)}.")

    def t_coef():
        b = random.choice([0.35, 0.8, 1.25, 2.4, -0.9, -1.6, 3.2])
        se = random.choice([0.1, 0.2, 0.25, 0.4, 0.5, 0.8])
        return mcq(f"In a multiple regression, a coefficient is {fmt(b)} with standard error {fmt(se)}. Its t statistic is:",
                   f2(b / se), [f2(b * se), f2(se / b), f2(b / se ** 2)], f"t = b/SE(b) = {fmt(b)}/{fmt(se)} = {f2(b / se)}.")

    def vif():
        r2j = random.choice([0.2, 0.5, 0.6, 0.75, 0.8, 0.9, 0.95])
        return mcq(f"Regressing predictor x₁ on the other predictors gives R² = {r2j}. The variance inflation factor (VIF) "
                   f"for x₁ is:", f2(1 / (1 - r2j)), [f2(1 / r2j), f2(1 - r2j), f2(r2j / (1 - r2j))],
                   f"VIF = 1/(1 − R²) = 1/(1 − {r2j}) = 1/{fmt(1 - r2j)} = {f2(1 / (1 - r2j))}.")

    def see():
        n, k = random.choice([20, 25, 30, 35]), random.choice([2, 3, 4])
        sse = random.choice([64, 100, 144, 200, 256, 324])
        se = math.sqrt(sse / (n - k - 1))
        return mcq(f"A regression with k = {k} predictors on n = {n} observations has SSE = {sse}. The standard error of the "
                   f"estimate is:", f3(se), [f3(math.sqrt(sse / (n - 2))), f3(sse / (n - k - 1)), f3(math.sqrt(sse / n))],
                   f"s_e = √(SSE/(n − k − 1)) = √({sse}/{n - k - 1}) = {f3(se)}.")

    def partial_effect():
        b = random.choice([1.5, 2.4, 3, -0.8, -2.5, 0.6, 4.2])
        dx = random.choice([2, 3, 4, 5, 10])
        return mcq(f"In a fitted model the coefficient of x₂ is {fmt(b)}. Holding the other predictors constant, if x₂ "
                   f"increases by {dx}, the predicted y changes by:", f2(b * dx), [fmt(b), f2(b + dx), f2(b / dx)],
                   f"Change in ŷ = b₂ × Δx₂ = {fmt(b)} × {dx} = {f2(b * dx)}, other predictors held fixed.")

    def df_error():
        n, k = random.choice([15, 20, 25, 30, 40, 50, 60]), random.choice([2, 3, 4, 5, 6])
        return mcq(f"A multiple regression with k = {k} predictors (plus an intercept) is fitted to n = {n} observations. "
                   f"The error degrees of freedom are:", str(n - k - 1), [str(n - k), str(n - 1), str(n - 2)],
                   f"df(error) = n − k − 1 = {n} − {k} − 1 = {n - k - 1}.")

    return batch([predict, adj_r2, f_from_r2, f_from_ss, t_coef, vif, see, partial_effect, df_error], 100)


def t11_conceptual():
    return [
        cq("In a multiple regression, the coefficient b₁ of x₁ means:", "The change in predicted y per unit increase in x₁, holding the other predictors constant",
           ["The change in y per unit x₁, ignoring the other predictors", "The correlation between x₁ and y", "The value of y when x₁ = 0"],
           "Each coefficient is a partial effect."),
        cq("Adding another predictor to a regression model always:", "Increases R² or leaves it unchanged",
           ["Decreases R²", "Increases the adjusted R²", "Reduces the number of observations"], "R² can never fall when a term is added."),
        cq("The adjusted R²:", "Penalises predictors that add little, and can fall when a useless one is added",
           ["Is always larger than R²", "Never changes when predictors are added", "Equals the F statistic"],
           "It adjusts for the number of predictors."),
        cq("The overall F test in multiple regression tests:", "Whether at least one predictor's coefficient is non-zero",
           ["Whether every coefficient is non-zero", "Whether the residuals are normal", "Whether the intercept is zero"],
           "H₀: β₁ = β₂ = ... = βₖ = 0."),
        cq("The t test for an individual coefficient tests:", "Whether that predictor adds to the model, given the others",
           ["Whether the whole model is useful", "Whether R² = 1", "Whether the predictors are independent"], "H₀: βⱼ = 0."),
        cq("Multicollinearity means:", "The predictors are strongly correlated with each other",
           ["The residuals are correlated with time", "The response is not normal", "The model has no intercept"],
           "Overlapping predictors make individual effects hard to separate."),
        cq("A symptom of multicollinearity is:", "Large standard errors and unstable coefficients, sometimes with unexpected signs",
           ["A very small R²", "Residuals in a funnel shape", "Too few observations"], "Coefficients change a lot with small data changes."),
        cq("A common rule of thumb flags serious multicollinearity when the VIF exceeds:", "10", ["1", "0.5", "2 only for small samples"],
           "VIF = 1/(1 − R²ⱼ); VIF above 10 means R²ⱼ above 0.9."),
        cq("A remedy for multicollinearity is to:", "Drop or combine highly correlated predictors",
           ["Add more correlated predictors", "Remove the intercept", "Square the response"], "Reduce the overlap between predictors."),
        cq("A categorical predictor with 4 categories is included using:", "3 dummy (indicator) variables",
           ["4 dummy variables plus the intercept", "1 numerical code 1–4", "No variables"], "One category is the baseline."),
        cq("An interaction term x₁x₂ allows:", "The effect of x₁ on y to depend on the value of x₂",
           ["x₁ and x₂ to be removed", "The intercept to change", "The errors to be correlated"], "The slope for x₁ changes with x₂."),
        cq("Taking the logarithm of y is a useful transformation when:", "The residual spread grows with the fitted values or the relationship is multiplicative",
           ["The residuals already look random", "y has negative values", "There is only one predictor"], "Logs stabilise variance and straighten curves."),
        cq("Forward selection builds a model by:", "Adding the most useful predictor one at a time",
           ["Starting with all predictors and removing them", "Choosing predictors at random", "Fitting every possible model"],
           "Backward elimination starts full and removes predictors."),
        cq("Model repair after residual analysis may include:", "Transforming variables, adding terms or removing problem points with good reason",
           ["Ignoring the residual plots", "Increasing α", "Reporting R² only"], "Fix the violated assumption, then refit."),
        cq("A residual plot against fitted values that shows no pattern suggests:", "The model's assumptions are reasonable",
           ["The model is wrong", "There is multicollinearity", "The F test failed"], "Random scatter is what we want."),
        cq("The error degrees of freedom in a model with k predictors and n observations is:", "n − k − 1", ["n − 2", "n − k", "k − 1"],
           "k slopes plus one intercept are estimated."),
        cq("Comparing the size of coefficients to judge importance is misleading when:", "The predictors are measured in different units",
           ["The sample is large", "R² is high", "The F test is significant"], "Standardised coefficients put predictors on one scale."),
        cq("Predicting y for predictor values outside the range of the data is:", "Extrapolation, and may be unreliable",
           ["Interpolation", "Always valid in multiple regression", "Required for model building"], "The fitted relationship may not hold there."),
        cq("When y grows by a roughly constant percentage for each unit of x, a useful transformation is to model:", "log(y) against x",
           ["y² against x", "y against x² only", "1/x against y"], "A log transformation turns exponential growth into a straight line."),
        cq("Adding a squared term x² to a regression model is a transformation used when:", "The relationship between x and y is curved",
           ["The predictors are perfectly uncorrelated", "The residuals are already random", "There are too many observations"],
           "A quadratic term lets the fitted relationship bend."),
    ]


TOPICS = {
    "t1": ("Topic 1 — Data summary & types of data", t1_numerical, t1_conceptual),
    "t2": ("Topic 2 — Descriptive statistics", t2_numerical, t2_conceptual),
    "t3": ("Topic 3 — Data visualisation", t3_numerical, t3_conceptual),
    "t4": ("Topic 4 — Probability", t4_numerical, t4_conceptual),
    "t5": ("Topic 5 — Random variables", t5_numerical, t5_conceptual),
    "t6": ("Topic 6 — Binomial and normal distributions", t6_numerical, t6_conceptual),
    "t7": ("Topic 7 — Sampling and the Central Limit Theorem", t7_numerical, t7_conceptual),
    "t8": ("Topic 8 — Confidence intervals", t8_numerical, t8_conceptual),
    "t9": ("Topic 9 — Hypothesis testing", t9_numerical, t9_conceptual),
    "t10": ("Topic 10 — Simple linear regression", t10_numerical, t10_conceptual),
    "t11": ("Topic 11 — Multiple regression", t11_numerical, t11_conceptual),
}
