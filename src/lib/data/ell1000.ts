/**
 * Introduction to Electrical Engineering, from the course registry
 * (`./courses`). These names are kept for the code that predates the
 * registry; new code should use `courseBank(id)` instead.
 */
import { courseBank, type BankTopic } from "./courses";

export type { BankTopic };

const ee = courseBank("intro-electrical-engineering")!;

export const ELL1000_COURSE_TITLE: string = ee.manifest.title;
export const ELL1000_COURSE_SUBTITLE: string = ee.manifest.subtitle ?? "";

/** Every question in the bank. */
export const ELL1000_QUESTIONS = ee.questions;

/** The topics, each with its question ids in bank order. */
export const ELL1000_TOPICS: BankTopic[] = ee.topics;

/** Fast id → question lookup (built once). */
export const ELL1000_BY_ID = ee.byId;

export const ELL1000_TOTAL = ELL1000_QUESTIONS.length;
