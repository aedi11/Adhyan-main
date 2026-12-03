/**
 * Server-side grading. The browser never sees the answer key; it submits a
 * raw answer and the server compares against the variant's answerKey.
 */
import type { QuestionVariant } from "./types";

export type SubmittedAnswer =
  | { kind: "options"; optionIds: string[] }
  | { kind: "value"; value: string };

/**
 * A typed word or phrase, compared fairly: case, spacing, punctuation and a
 * leading article are ignored, so "The Median." matches "median" and "t-test"
 * matches "t test". Decimal points inside numbers are kept.
 */
export function normalizeAnswer(s: string): string {
  return s
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}.]+/gu, " ")
    .replace(/(^|\s)\.+|\.+(?=\s|$)/g, " ")
    .trim()
    .replace(/^(the|a|an)\s+/, "")
    .replace(/\s+/g, " ");
}

/** Written answers are marked by the tutor, never automatically. */
export const isTutorMarked = (v: QuestionVariant) => v.answerKey.manual === true;

/** Grade a submitted answer against a (server-only) variant. Returns correctness. */
export function gradeAnswer(variant: QuestionVariant, answer: SubmittedAnswer): boolean {
  const key = variant.answerKey;
  if (key.manual) return false; // decided by the tutor

  // Value-based answers (integer / fill_blank)
  if (key.value !== undefined) {
    if (answer.kind !== "value") return false;
    const given = answer.value;
    if (typeof key.value === "number") {
      const n = parseFloat(given.replace(/,/g, ""));
      if (Number.isNaN(n)) return false;
      // An authored tolerance (a typed-answer question, "±0.3") wins. Otherwise
      // a precision-based match: the answer must agree with the key to the
      // key's own decimal places (±half a unit in the last place). So 194
      // accepts 194 but not 195, and 16.67 accepts 16.67 or 16.667. A
      // percentage tolerance is unsafe: some distractors are only ±1 apart.
      const decimals = (String(key.value).split(".")[1] ?? "").length;
      const tol = key.tolerance ?? 0.5 * 10 ** -decimals;
      return Math.abs(n - key.value) <= tol + 1e-9;
    }
    // A short answer: any accepted wording counts.
    const accepted = key.accepted?.length ? key.accepted : [String(key.value)];
    const g = normalizeAnswer(given);
    return g !== "" && accepted.some((a) => normalizeAnswer(a) === g);
  }

  // Choice-based answers (single / multiple / true_false)
  if (key.optionIds) {
    if (answer.kind !== "options") return false;
    const correct = new Set(key.optionIds);
    const given = new Set(answer.optionIds);
    if (correct.size !== given.size) return false;
    for (const id of correct) if (!given.has(id)) return false;
    return true;
  }

  return false;
}
