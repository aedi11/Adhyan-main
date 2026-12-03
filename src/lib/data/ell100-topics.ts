/**
 * Test sizes for the Introduction to Electrical Engineering course.
 *
 * The topics and their questions come from the content pipeline (see
 * `ell1000.ts`); the 66 Lecture Quiz-I questions that used to be grouped here
 * are now an imported set in content/subjects/intro-electrical-engineering/imports/.
 */

/**
 * Every test is exactly this many questions and still spans the whole syllabus:
 * each topic contributes floor(TEST_QUESTION_COUNT / topics) questions, and the
 * remainder is handed out one-per-topic on a rotation that shifts with the test
 * index, so over the set of tests every topic gets the extra equally often.
 * With 21 topics that is 4 from each topic plus a 5th from 16 of them = 100.
 */
export const TEST_QUESTION_COUNT = 100;

/** Number of tests offered for the course. */
export const ELL100_TEST_COUNT = 10;
