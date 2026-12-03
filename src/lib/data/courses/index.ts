/**
 * Every course the app serves, as written by the content pipeline
 * (`python scripts/qbank/pipeline.py build <course>`). To add a course, build
 * it and add its JSON file to FILES below.
 *
 * A course whose manifest status is "draft" is shown only to teachers and
 * admins, so it can be checked before students see it.
 */
import type { AuthoredQuestion, QuestionInstance } from "@/lib/domain/types";
import { choiceTransforms } from "@/lib/domain/transform";
import electrical from "./intro-electrical-engineering.json";
import statistics from "./statistics-data-analysis.json";

export interface BankTopic {
  id: string;
  title: string;
  blurb: string;
  questionIds: string[];
}

export interface CourseManifest {
  id: string;
  title: string;
  subtitle?: string;
  subject?: string;
  description?: string;
  status: string; // "published" | "draft"
  version?: string;
  tests: {
    full_tests: number;
    questions_per_full_test: number;
    full_test_minutes: number;
    part_test_questions: number;
    trial_tests: number;
    trial_questions: number;
  };
  prices: { full: number; part_topic: number; part_pass: number; bundle: number; pass_credit_days: number };
  contentHash?: string;
  verification?: string;
}

/** One question as the pipeline exports it. */
interface BankQuestion {
  id: string;
  prompt: string;
  options: { id: string; text: string; correct: boolean }[];
  explanation?: string;
  instances?: QuestionInstance[];
  media?: string;
  /** Absent for single choice; otherwise multiple | true_false | numeric | short | written. */
  format?: string;
  answer?: { value?: number | null; unit?: string; tolerance?: number | null; accepted?: string[] };
}

interface CourseFile {
  manifest: CourseManifest;
  topics: BankTopic[];
  questions: BankQuestion[];
}

export interface CourseBank {
  id: string;
  manifest: CourseManifest;
  topics: BankTopic[];
  questions: AuthoredQuestion[];
  byId: Map<string, AuthoredQuestion>;
  topicOf: Map<string, string>; // question id -> topic id
}

/** A pipeline question as the variant engine's AuthoredQuestion. */
export function toAuthored(q: BankQuestion): AuthoredQuestion {
  const base = {
    id: q.id,
    levelId: "",
    prompt: q.prompt,
    difficulty: 1 as const,
    explanation: q.explanation || undefined,
    media: q.media,
  };
  switch (q.format) {
    case "numeric":
      if (q.answer?.value !== undefined && q.answer.value !== null) {
        return {
          ...base,
          baseType: "integer",
          allowedTransforms: ["integer"],
          answerValue: q.answer.value,
          answerUnit: q.answer.unit || undefined,
          tolerance: q.answer.tolerance ?? undefined,
        };
      }
      break;
    case "short":
      return {
        ...base,
        baseType: "fill_blank",
        allowedTransforms: ["fill_blank"],
        answerValue: q.answer?.accepted?.[0] ?? "",
        acceptedAnswers: q.answer?.accepted ?? [],
      };
    case "written":
      return { ...base, baseType: "written", allowedTransforms: ["written"] };
    case "true_false":
      return { ...base, baseType: "true_false", allowedTransforms: ["true_false"], options: q.options };
    case "multiple":
      return { ...base, baseType: "multiple", allowedTransforms: ["multiple"], options: q.options };
  }
  return {
    id: q.id,
    levelId: "",
    prompt: q.prompt,
    baseType: "single",
    difficulty: 1,
    // Every format the options support (single choice, true/false, typed numeric answer).
    allowedTransforms: choiceTransforms(q.options, q.prompt),
    options: q.options,
    explanation: q.explanation || undefined,
    instances: q.instances,
    media: q.media,
  };
}

function build(f: CourseFile): CourseBank {
  const questions = f.questions.map(toAuthored);
  const topicOf = new Map<string, string>();
  for (const t of f.topics) for (const id of t.questionIds) topicOf.set(id, t.id);
  return {
    id: f.manifest.id,
    manifest: f.manifest,
    topics: f.topics,
    questions,
    byId: new Map(questions.map((q) => [q.id, q])),
    topicOf,
  };
}

const FILES = [electrical, statistics] as unknown as CourseFile[];

export const COURSE_BANKS: CourseBank[] = FILES.map(build);

const BANK_BY_ID = new Map(COURSE_BANKS.map((b) => [b.id, b]));

export const courseBank = (id: string) => BANK_BY_ID.get(id);

/** A question from any course (question ids are unique across courses). */
export function findQuestion(qid: string): AuthoredQuestion | undefined {
  for (const b of COURSE_BANKS) {
    const q = b.byId.get(qid);
    if (q) return q;
  }
  return undefined;
}

/** Topic titles are per course: every course has its own "t1". */
export function topicTitleOf(courseId: string, topicId: string): string {
  return courseBank(courseId)?.topics.find((t) => t.id === topicId)?.title ?? "Other";
}
