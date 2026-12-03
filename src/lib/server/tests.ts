import "server-only";
import { cache } from "react";
import crypto from "node:crypto";
import type { PublicVariant } from "@/lib/domain/types";
import { generateVariant, hashSeed, toPublicVariant } from "@/lib/domain/transform";
import { gradeAnswer, isTutorMarked, type SubmittedAnswer } from "@/lib/domain/grading";
import {
  answerKeyToText,
  ELL100_ID,
  getQuestion,
  seededShuffle,
  selectFullTestQuestions,
  submittedToText,
} from "@/lib/data/store";
import { COURSE_BANKS, courseBank, topicTitleOf, type BankTopic, type CourseBank } from "@/lib/data/courses";
import { repo, type Plan, type Purchase, type QuestionOutcome, type TestAttempt, type TestKind } from "./repo";
import type { SessionUser } from "./auth";
import { createRazorpayOrder, razorpayConfig } from "./razorpay";

// ───────────────────────── Course offer ─────────────────────────

export interface PlanPrices {
  full: number; // Full Test Series (10 full tests)
  partTopic: number; // one topic's Part Test
  partPass: number; // all topics' Part Tests
  bundle: number; // Full + all Part Tests
}

export interface CourseOffer {
  id: string;
  title: string;
  subtitle: string;
  description: string;
  subject: string;
  questionBank: number;
  topicCount: number;
  testCount: number;
  questionsPerTest: number;
  durationSec: number;
  partQuestions: number; // questions per Part Test (one topic)
  partDurationSec: number;
  prices: PlanPrices;
  trialTests: number; // how many Full Tests have a free trial paper
  trialQuestions: number; // questions in each free trial paper
  trialDurationSec: number;
  passCreditDays: number; // single-topic spend counts towards the Pass within this window
  /** "draft" courses are visible only to teachers and admins. */
  status: "published" | "draft";
}

/** A course's offer, from the manifest its pipeline build wrote. */
function offerFor(b: CourseBank): CourseOffer {
  const m = b.manifest;
  const t = m.tests;
  const secPerQ = (t.full_test_minutes * 60) / t.questions_per_full_test; // same pace in every paper
  return {
    id: b.id,
    title: m.title,
    subtitle: m.subtitle ?? "",
    description: m.description ?? "",
    subject: m.subject ?? "",
    questionBank: b.questions.length,
    topicCount: b.topics.length,
    testCount: t.full_tests,
    questionsPerTest: t.questions_per_full_test,
    durationSec: t.full_test_minutes * 60,
    partQuestions: t.part_test_questions,
    partDurationSec: Math.round(secPerQ * t.part_test_questions),
    prices: { full: m.prices.full, partTopic: m.prices.part_topic, partPass: m.prices.part_pass, bundle: m.prices.bundle },
    trialTests: t.trial_tests,
    trialQuestions: t.trial_questions,
    trialDurationSec: Math.round(secPerQ * t.trial_questions),
    passCreditDays: m.prices.pass_credit_days,
    status: m.status === "published" ? "published" : "draft",
  };
}

const OFFERS = COURSE_BANKS.map(offerFor);

export const ELL_OFFER: CourseOffer = OFFERS.find((o) => o.id === ELL100_ID)!;

/** Published courses for everyone; drafts only for teachers and admins, to check them first. */
export const canSeeCourse = (o: CourseOffer, user?: SessionUser | null) =>
  o.status === "published" || !!(user?.isAdmin || user?.isTeacher);

export function listCourses(user?: SessionUser | null): CourseOffer[] {
  return OFFERS.filter((o) => canSeeCourse(o, user));
}

export function getCourseOffer(courseId: string, user?: SessionUser | null): CourseOffer | undefined {
  const o = OFFERS.find((c) => c.id === courseId);
  return o && canSeeCourse(o, user) ? o : undefined;
}

/** The course a student is working on: the one of their latest attempt, else the first course they can see. */
export async function defaultCourseFor(user: SessionUser): Promise<string> {
  const visible = listCourses(user);
  const latest = (await repo().listAttempts(user.id))
    .sort((a, b) => b.startedAt - a.startedAt)
    .find((a) => visible.some((c) => c.id === a.courseId));
  return latest?.courseId ?? (visible.find((c) => c.id === ELL_OFFER.id) ?? visible[0] ?? ELL_OFFER).id;
}

const TOPIC_OF = new Map<string, string>();
for (const b of COURSE_BANKS) for (const [qid, tid] of b.topicOf) TOPIC_OF.set(qid, tid);
/** A topic's title within its course (every course has its own "t1"). */
export const topicTitle = (courseId: string, topicId: string) => topicTitleOf(courseId, topicId);
const topicsOf = (courseId: string): BankTopic[] => courseBank(courseId)?.topics ?? [];

// ───────────────────────── Access & plans ─────────────────────────

// One read per request: the dashboard needs attempts and purchases in several
// places, so memoise them for the duration of a server render.
const attemptsOf = cache((userId: string, courseId: string) => repo().listAttempts(userId, courseId));
const purchasesOf = cache((userId: string, courseId: string) => repo().listUserPurchases(userId, courseId));

export interface Access {
  full: boolean; // all 10 Full Tests
  partAll: boolean; // every topic's Part Test
  topics: Set<string>; // single topics bought
  purchases: Purchase[];
}

/** What a student owns for a course. Admins own everything. */
export async function getAccess(user: SessionUser, courseId: string): Promise<Access> {
  const purchases = await purchasesOf(user.id, courseId);
  const has = (p: Plan) => purchases.some((x) => x.plan === p);
  return {
    full: user.isAdmin || has("full") || has("bundle"),
    partAll: user.isAdmin || has("part_pass") || has("bundle"),
    topics: new Set(purchases.filter((x) => x.plan === "part_topic").map((x) => x.topicId)),
    purchases,
  };
}

export const canTakePart = (a: Access, topicId: string) => a.partAll || a.topics.has(topicId);

export interface Quote {
  plan: Plan;
  topicId: string;
  name: string;
  price: number;
  credit: number; // earlier spend counted towards this plan
  payable: number;
  owned: boolean;
}

/**
 * Price of a plan for this student, after upgrade credits:
 *  - single topics bought in the last 30 days count towards the All-Topics Pass;
 *  - everything already paid for the course counts towards the Bundle.
 */
export function quote(offer: CourseOffer, access: Access, plan: Plan, topicId = ""): Quote {
  const paid = (p: Plan, since = 0) =>
    access.purchases
      .filter((x) => x.plan === p && Date.parse(x.createdAt) >= since)
      .reduce((s, x) => s + x.amountInr, 0);
  const { prices } = offer;
  const make = (name: string, price: number, credit: number, owned: boolean): Quote => ({
    plan,
    topicId,
    name,
    price,
    credit: Math.min(credit, price),
    payable: Math.max(0, price - credit),
    owned,
  });
  switch (plan) {
    case "full":
      return make("Full Test Series", prices.full, 0, access.full);
    case "part_topic":
      return make(
        `Part Test: ${topicTitle(offer.id, topicId)}`,
        prices.partTopic,
        0,
        canTakePart(access, topicId),
      );
    case "part_pass":
      return make(
        "Part Test: All-Topics Pass",
        prices.partPass,
        paid("part_topic", Date.now() - offer.passCreditDays * 86400_000),
        access.partAll,
      );
    case "bundle":
      return make(
        "Complete Bundle",
        prices.bundle,
        paid("full") + paid("part_pass") + paid("part_topic"),
        access.full && access.partAll,
      );
  }
}

/** Simulated checkout — records the purchase. Swap for Razorpay verification later. */
export async function completeSimulatedPurchase(
  user: SessionUser,
  courseId: string,
  plan: Plan,
  topicId = "",
) {
  const offer = getCourseOffer(courseId);
  if (!offer) throw new Error("Course not found");
  if (plan === "part_topic" && !topicsOf(courseId).some((t) => t.id === topicId)) throw new Error("Topic not found");
  const q = quote(offer, await getAccess(user, courseId), plan, plan === "part_topic" ? topicId : "");
  if (q.owned) return;
  await repo().addPurchase({
    userId: user.id,
    courseId,
    plan,
    topicId: q.topicId,
    amountInr: q.payable,
    reference: `SIM-${crypto.randomBytes(5).toString("hex").toUpperCase()}`,
    createdAt: new Date().toISOString(),
  });
}

export type StartPayment =
  | { kind: "owned" }
  | { kind: "free" } // nothing to pay after credits: recorded directly
  | { kind: "razorpay"; orderId: string; amountPaise: number; keyId: string; description: string }
  | { kind: "simulated" }; // no Razorpay keys configured (local dev)

/**
 * Begin paying for a plan. The amount is always recomputed here from the
 * plan, the student's purchases and credits — never taken from the browser.
 */
export async function startPayment(
  user: SessionUser,
  courseId: string,
  plan: Plan,
  topicId = "",
): Promise<StartPayment> {
  const offer = getCourseOffer(courseId);
  if (!offer) throw new Error("Course not found");
  if (plan === "part_topic" && !topicsOf(courseId).some((t) => t.id === topicId)) throw new Error("Topic not found");
  const q = quote(offer, await getAccess(user, courseId), plan, plan === "part_topic" ? topicId : "");
  if (q.owned) return { kind: "owned" };
  if (q.payable <= 0) {
    await completeSimulatedPurchase(user, courseId, plan, q.topicId);
    return { kind: "free" };
  }
  const cfg = razorpayConfig();
  if (!cfg) return { kind: "simulated" };

  const order = await createRazorpayOrder(q.payable, `adh_${Date.now().toString(36)}`, {
    user_id: user.id,
    course_id: courseId,
    plan,
    topic_id: q.topicId,
  });
  await repo().createOrder({
    orderId: order.id,
    userId: user.id,
    courseId,
    plan,
    topicId: q.topicId,
    amountInr: q.payable,
    status: "created",
    createdAt: new Date().toISOString(),
  });
  return {
    kind: "razorpay",
    orderId: order.id,
    amountPaise: order.amount,
    keyId: cfg.keyId,
    description: plan === "part_topic" ? `Part Test: ${topicTitle(courseId, q.topicId)}` : q.name,
  };
}

/**
 * Unlock what a paid Razorpay order bought. Idempotent: the checkout handler
 * and the webhook may both call it; only the first one records the purchase.
 */
export async function fulfilOrder(orderId: string, paymentId: string): Promise<"done" | "already" | "unknown"> {
  const order = await repo().getOrder(orderId);
  if (!order) return "unknown";
  if (!(await repo().markOrderPaid(orderId, paymentId))) return "already";
  await repo().addPurchase({
    userId: order.userId,
    courseId: order.courseId,
    plan: order.plan,
    topicId: order.topicId,
    amountInr: order.amountInr,
    reference: paymentId,
    createdAt: new Date().toISOString(),
  });
  return "done";
}

export type TestStatus = "not_started" | "in_progress" | "completed";

export interface TestCard {
  kind: TestKind;
  index: number; // test number (full) or topic index (part)
  topicId?: string;
  title: string;
  locked: boolean;
  trial: boolean; // would start as the free 10-question paper
  questionCount: number;
  durationSec: number;
  status: TestStatus;
  attempts: number;
  bestPercent: number | null;
  lastPercent: number | null;
  inProgressId?: string;
  lastResultId?: string;
}

const isLive = (a: TestAttempt) => a.status === "in_progress" && Date.now() <= a.deadline + 2000;
const pct = (a: TestAttempt) => Math.round(((a.correct ?? 0) / a.total) * 100);

function card(
  attempts: TestAttempt[],
  base: Omit<TestCard, "status" | "attempts" | "bestPercent" | "lastPercent">,
): TestCard {
  // Only count attempts of the paper the student currently has access to.
  const mine = attempts.filter(
    (a) => a.kind === base.kind && a.testIndex === base.index && a.trial === base.trial,
  );
  const done = mine.filter((a) => a.status === "submitted");
  const live = mine.find(isLive);
  return {
    ...base,
    status: live ? "in_progress" : done.length ? "completed" : "not_started",
    attempts: done.length,
    bestPercent: done.length ? Math.max(...done.map(pct)) : null,
    lastPercent: done.length ? pct(done[done.length - 1]) : null,
    inProgressId: live?.id,
    lastResultId: done[done.length - 1]?.id,
  };
}

export async function listTests(user: SessionUser, courseId: string) {
  const offer = getCourseOffer(courseId, user);
  if (!offer) return null;
  const [access, attempts] = await Promise.all([
    getAccess(user, courseId),
    attemptsOf(user.id, courseId),
  ]);

  const tests: TestCard[] = Array.from({ length: offer.testCount }, (_, index) => {
    const trial = !access.full && index < offer.trialTests;
    return card(attempts, {
      kind: "full",
      index,
      title: `Test ${index + 1}`,
      locked: !access.full && !trial,
      trial,
      questionCount: trial ? offer.trialQuestions : offer.questionsPerTest,
      durationSec: trial ? offer.trialDurationSec : offer.durationSec,
    });
  });

  const parts: TestCard[] = topicsOf(courseId).map((t, index) => {
    const owned = canTakePart(access, t.id);
    const trial = !owned && index === 0; // Topic 1 is the free Part Test trial
    return card(attempts, {
      kind: "part",
      index,
      topicId: t.id,
      title: t.title,
      locked: !owned && !trial,
      trial,
      questionCount: trial ? offer.trialQuestions : Math.min(offer.partQuestions, t.questionIds.length),
      durationSec: trial ? offer.trialDurationSec : offer.partDurationSec,
    });
  });

  // `paid` = owns the Full Test Series (kept for existing callers).
  return { offer, access, paid: access.full, tests, parts };
}

// ───────────────────────── Starting & taking a test ─────────────────────────

/** Free trial paper: one question from each of `count` topics, seeded per attempt. */
function selectTrialQuestions(all: BankTopic[], attemptId: string, testIndex: number, count: number): string[] {
  const topics = seededShuffle(all, hashSeed(attemptId, "trial-topics", testIndex))
    .slice(0, count)
    .sort((a, b) => all.indexOf(a) - all.indexOf(b));
  return topics.map((t) => seededShuffle(t.questionIds, hashSeed(attemptId, t.id, testIndex))[0]);
}

/** Part Test paper: `count` questions from one topic, a fresh draw per attempt. */
function selectTopicQuestions(all: BankTopic[], attemptId: string, topicIndex: number, count: number): string[] {
  const t = all[topicIndex];
  return seededShuffle(t.questionIds, hashSeed(attemptId, "part", t.id)).slice(0, count);
}

export async function startTest(
  user: SessionUser,
  courseId: string,
  kind: TestKind,
  testIndex: number,
): Promise<{ ok: true; attemptId: string } | { ok: false; reason: "locked" | "not_found" }> {
  const listing = await listTests(user, courseId);
  const c = listing ? (kind === "part" ? listing.parts : listing.tests)[testIndex] : undefined;
  if (!listing || !c) return { ok: false, reason: "not_found" };
  if (c.locked) return { ok: false, reason: "locked" };
  if (c.inProgressId) return { ok: true, attemptId: c.inProgressId }; // resume

  const id = crypto.randomUUID();
  const topics = topicsOf(courseId);
  const qids =
    kind === "part"
      ? selectTopicQuestions(topics, id, testIndex, c.questionCount)
      : c.trial
        ? selectTrialQuestions(topics, id, testIndex, c.questionCount)
        : selectFullTestQuestions(topics, id, testIndex, listing.offer.questionsPerTest);
  const variants = qids.map((qid) => generateVariant(getQuestion(qid)!, hashSeed(id, qid)));
  const now = Date.now();
  const title = kind === "part" ? `Part Test · ${c.title}` : c.title;
  await repo().createAttempt({
    id,
    userId: user.id,
    courseId,
    kind,
    testIndex,
    title: c.trial ? `${title} · Free trial` : title,
    trial: c.trial,
    startedAt: now,
    deadline: now + c.durationSec * 1000,
    durationSec: c.durationSec,
    variants,
    status: "in_progress",
    answers: {},
    total: variants.length,
  });
  return { ok: true, attemptId: id };
}

export interface PlayerView {
  attemptId: string;
  courseId: string;
  title: string;
  remainingSec: number;
  variants: PublicVariant[];
  answers: Record<string, SubmittedAnswer>;
}

async function ownedAttempt(user: SessionUser, attemptId: string) {
  const a = await repo().getAttempt(attemptId);
  return a && a.userId === user.id ? a : null;
}

/** Player view, or "submitted" if the attempt is over (expired ones get finalised). */
export async function getPlayerView(
  user: SessionUser,
  attemptId: string,
): Promise<PlayerView | "submitted" | null> {
  const a = await ownedAttempt(user, attemptId);
  if (!a) return null;
  if (a.status === "submitted") return "submitted";
  if (Date.now() > a.deadline + 2000) {
    await finalize(a, a.answers ?? {}, {});
    return "submitted";
  }
  return {
    attemptId: a.id,
    courseId: a.courseId,
    title: a.title,
    remainingSec: Math.max(0, Math.round((a.deadline - Date.now()) / 1000)),
    variants: a.variants.map(toPublicVariant),
    answers: a.answers ?? {},
  };
}

/** Autosave answers mid-test (refresh-safe). Ignored once the time is up. */
export async function saveAnswers(
  user: SessionUser,
  attemptId: string,
  answers: Record<string, SubmittedAnswer>,
) {
  const a = await ownedAttempt(user, attemptId);
  if (!a || a.status !== "in_progress" || Date.now() > a.deadline) return;
  a.answers = answers;
  await repo().updateAttempt(a);
}

export async function submitTest(
  user: SessionUser,
  attemptId: string,
  answers: Record<string, SubmittedAnswer>,
  timeSpent: Record<string, number>,
) {
  const a = await ownedAttempt(user, attemptId);
  if (!a) throw new Error("Attempt not found");
  if (a.status === "submitted") return; // idempotent
  // Answers that arrive after the deadline don't count; keep the last autosave.
  const late = Date.now() > a.deadline + 5000;
  await finalize(a, late ? (a.answers ?? {}) : answers, timeSpent);
}

function isAnswered(ans: SubmittedAnswer | undefined): ans is SubmittedAnswer {
  if (!ans) return false;
  return ans.kind === "options" ? ans.optionIds.length > 0 : ans.value.trim() !== "";
}

async function finalize(
  a: TestAttempt,
  answers: Record<string, SubmittedAnswer>,
  timeSpent: Record<string, number>,
) {
  const outcomes: QuestionOutcome[] = a.variants.map((v) => {
    const ans = answers[v.questionId];
    const answered = isAnswered(ans);
    return {
      questionId: v.questionId,
      topicId: TOPIC_OF.get(v.questionId) ?? "other",
      // A written answer waits for the tutor; everything else is marked now.
      status: !answered ? "skipped" : isTutorMarked(v) ? "pending" : gradeAnswer(v, ans) ? "correct" : "incorrect",
      timeSec: Math.max(0, Math.round(timeSpent[v.questionId] ?? 0)),
      yourAnswer: answered ? submittedToText(v, ans) : "—",
      correctAnswer: answerKeyToText(v),
    };
  });
  const now = Date.now();
  a.status = "submitted";
  a.submittedAt = now;
  a.answers = answers;
  a.outcomes = outcomes;
  a.correct = outcomes.filter((o) => o.status === "correct").length;
  a.attempted = outcomes.filter((o) => o.status !== "skipped").length;
  a.timeTakenSec = Math.min(a.durationSec, Math.round((now - a.startedAt) / 1000));
  await repo().updateAttempt(a);
}

// ───────────────────────── Analysis ─────────────────────────
// Standard mock-test performance analysis (as used by CBT test-prep
// platforms): score, accuracy, attempt rate, speed, percentile rank and
// topic-wise strength classification. Written answers waiting for the tutor
// ("pending") count as attempted but are left out of accuracy until marked.

export type Proficiency = "Strong" | "Average" | "Weak" | "Not attempted";

export function proficiency(accuracy: number | null, attempted: number): Proficiency {
  if (!attempted || accuracy === null) return "Not attempted";
  if (accuracy >= 75) return "Strong";
  if (accuracy >= 50) return "Average";
  return "Weak";
}

export interface TopicStat {
  topicId: string;
  title: string;
  total: number;
  attempted: number;
  correct: number;
  accuracy: number | null; // correct / marked
  avgTimeSec: number | null;
  level: Proficiency;
}

const isMarked = (o: QuestionOutcome) => o.status === "correct" || o.status === "incorrect";

function topicStats(courseId: string, outcomes: QuestionOutcome[]): TopicStat[] {
  const by = new Map<string, QuestionOutcome[]>();
  for (const o of outcomes) by.set(o.topicId, [...(by.get(o.topicId) ?? []), o]);
  const order = topicsOf(courseId).map((t) => t.id);
  return [...by.entries()]
    .sort(([x], [y]) => order.indexOf(x) - order.indexOf(y))
    .map(([topicId, list]) => {
      const marked = list.filter(isMarked);
      const correct = list.filter((o) => o.status === "correct").length;
      const accuracy = marked.length ? Math.round((correct / marked.length) * 100) : null;
      const time = marked.reduce((s, o) => s + o.timeSec, 0);
      return {
        topicId,
        title: topicTitle(courseId, topicId),
        total: list.length,
        attempted: marked.length,
        correct,
        accuracy,
        avgTimeSec: marked.length ? Math.round(time / marked.length) : null,
        level: proficiency(accuracy, marked.length),
      };
    });
}

/** Percentile rank = (B + 0.5·E) / N × 100 over each user's first full attempt. */
async function percentileFor(a: TestAttempt) {
  if (a.trial) return null;
  const scores = await repo().peerScores(a.courseId, a.kind, a.testIndex);
  const firstByUser = new Map<string, number>();
  for (const s of scores) if (!firstByUser.has(s.userId)) firstByUser.set(s.userId, s.correct);
  firstByUser.set(a.userId, firstByUser.get(a.userId) ?? a.correct ?? 0);
  const all = [...firstByUser.values()];
  const mine = a.correct ?? 0;
  const below = all.filter((s) => s < mine).length;
  const equal = all.filter((s) => s === mine).length;
  return {
    percentile: Math.round(((below + 0.5 * equal) / all.length) * 1000) / 10,
    rank: all.filter((s) => s > mine).length + 1,
    candidates: all.length,
  };
}

export interface ReviewItem {
  number: number;
  prompt: string;
  type: string;
  media?: string;
  options?: { id: string; text: string }[];
  unit?: string;
  status: "incorrect" | "skipped" | "pending";
  yourAnswer: string;
  correctAnswer: string;
  explanation?: string;
  feedback?: string; // the tutor's comment on a written answer
  topic: string;
}

export interface TestReport {
  attemptId: string;
  courseId: string;
  kind: TestKind;
  title: string;
  trial: boolean;
  submittedAt: number;
  total: number;
  correct: number;
  incorrect: number;
  skipped: number;
  pending: number; // written answers the tutor has not marked yet
  scorePercent: number;
  accuracy: number; // correct / marked
  attemptRate: number; // attempted / total
  timeTakenSec: number;
  durationSec: number;
  avgTimePerQuestionSec: number;
  percentile: { percentile: number; rank: number; candidates: number } | null;
  grid: { number: number; status: QuestionOutcome["status"] }[];
  topics: TopicStat[];
  review: ReviewItem[]; // incorrect, skipped and awaiting review — correct ones stay hidden
}

export async function getTestReport(user: SessionUser, attemptId: string): Promise<TestReport | null> {
  const a = await ownedAttempt(user, attemptId);
  if (!a || a.status !== "submitted" || !a.outcomes) return null;
  const o = a.outcomes;
  const correct = o.filter((x) => x.status === "correct").length;
  const incorrect = o.filter((x) => x.status === "incorrect").length;
  const pending = o.filter((x) => x.status === "pending").length;
  const skipped = o.length - correct - incorrect - pending;
  const marked = correct + incorrect;
  const attempted = marked + pending;
  const spent = o.filter(isMarked).reduce((s, x) => s + x.timeSec, 0);

  const review: ReviewItem[] = [];
  o.forEach((x, i) => {
    if (x.status === "correct") return;
    const v = a.variants[i];
    review.push({
      number: i + 1,
      prompt: v.prompt,
      type: v.renderedType,
      media: v.media,
      options: v.options,
      unit: v.unit,
      status: x.status === "pending" ? "pending" : x.status === "incorrect" ? "incorrect" : "skipped",
      yourAnswer: x.yourAnswer,
      correctAnswer: x.correctAnswer,
      explanation: v.explanation,
      feedback: x.feedback,
      topic: topicTitle(a.courseId, x.topicId),
    });
  });

  return {
    attemptId: a.id,
    courseId: a.courseId,
    kind: a.kind,
    title: a.title,
    trial: a.trial,
    submittedAt: a.submittedAt ?? a.startedAt,
    total: o.length,
    correct,
    incorrect,
    skipped,
    pending,
    scorePercent: Math.round((correct / o.length) * 100),
    accuracy: marked ? Math.round((correct / marked) * 100) : 0,
    attemptRate: Math.round((attempted / o.length) * 100),
    timeTakenSec: a.timeTakenSec ?? 0,
    durationSec: a.durationSec,
    avgTimePerQuestionSec: marked ? Math.round(spent / marked) : 0,
    percentile: await percentileFor(a),
    grid: o.map((x, i) => ({ number: i + 1, status: x.status })),
    topics: topicStats(a.courseId, o),
    review,
  };
}

export interface PerformanceSummary {
  completedTests: number; // distinct tests completed
  totalTests: number;
  inProgress: number;
  attemptsTaken: number;
  avgScore: number | null;
  bestScore: number | null;
  accuracy: number | null;
  attemptRate: number | null;
  avgTimePerQuestionSec: number | null;
  questionsSolved: number;
  trend: { label: string; title: string; score: number; accuracy: number; date: number; attemptId: string }[];
  best: { title: string; score: number; accuracy: number; level: Proficiency; attemptId: string }[];
  topics: TopicStat[];
  strengths: TopicStat[];
  weaknesses: TopicStat[];
}

export async function getPerformance(user: SessionUser, courseId: string): Promise<PerformanceSummary> {
  const offer = OFFERS.find((c) => c.id === courseId)!;
  const all = await attemptsOf(user.id, courseId);
  const done = all.filter((a) => a.status === "submitted" && a.outcomes);
  const outcomes = done.flatMap((a) => a.outcomes!);
  const attempted = outcomes.filter((o) => o.status !== "skipped");
  const marked = outcomes.filter(isMarked);
  const correct = outcomes.filter((o) => o.status === "correct").length;
  const pct = (a: TestAttempt) => Math.round(((a.correct ?? 0) / a.total) * 100);
  const acc = (a: TestAttempt) => {
    const m = (a.outcomes ?? []).filter(isMarked).length;
    return m ? Math.round(((a.correct ?? 0) / m) * 100) : 0;
  };

  const topics = topicStats(courseId, outcomes);
  const ranked = topics.filter((t) => t.accuracy !== null);
  return {
    completedTests: new Set(done.filter((a) => a.kind === "full").map((a) => `${a.testIndex}:${a.trial}`)).size,
    totalTests: offer.testCount,
    inProgress: all.filter(isLive).length,
    attemptsTaken: done.length,
    avgScore: done.length ? Math.round(done.reduce((s, a) => s + pct(a), 0) / done.length) : null,
    bestScore: done.length ? Math.max(...done.map(pct)) : null,
    accuracy: marked.length ? Math.round((correct / marked.length) * 100) : null,
    attemptRate: outcomes.length ? Math.round((attempted.length / outcomes.length) * 100) : null,
    avgTimePerQuestionSec: marked.length
      ? Math.round(marked.reduce((s, o) => s + o.timeSec, 0) / marked.length)
      : null,
    questionsSolved: correct,
    trend: done.map((a) => ({
      label: `${a.kind === "part" ? "P" : "T"}${a.testIndex + 1}${a.trial ? " (trial)" : ""}`,
      title: a.title,
      score: pct(a),
      accuracy: acc(a),
      date: a.submittedAt ?? a.startedAt,
      attemptId: a.id,
    })),
    best: [...done]
      .sort((x, y) => pct(y) - pct(x))
      .slice(0, 4)
      .map((a) => ({
        title: a.title,
        score: pct(a),
        accuracy: acc(a),
        level: proficiency(pct(a), a.total),
        attemptId: a.id,
      })),
    topics,
    strengths: [...ranked].sort((x, y) => y.accuracy! - x.accuracy!).filter((t) => t.level === "Strong").slice(0, 5),
    weaknesses: [...ranked].sort((x, y) => x.accuracy! - y.accuracy!).filter((t) => t.level === "Weak").slice(0, 5),
  };
}

// ───────────────────────── Tutor marking ─────────────────────────
// Written answers are never marked automatically: they wait in the tutor's
// queue (Teacher Studio → To mark). Marking one updates the student's score.

export interface PendingAnswer {
  attemptId: string;
  courseId: string;
  courseTitle: string;
  testTitle: string;
  submittedAt: number;
  student: string;
  number: number; // question number in the paper
  questionId: string;
  topic: string;
  prompt: string;
  media?: string;
  answer: string;
  modelAnswer: string;
}

const isStaff = (u: SessionUser) => u.isTeacher || u.isAdmin;

export async function listPendingAnswers(user: SessionUser): Promise<PendingAnswer[]> {
  if (!isStaff(user)) return [];
  const attempts = await repo().listPendingReviews();
  const names = new Map<string, string>();
  const out: PendingAnswer[] = [];
  for (const a of attempts) {
    if (!names.has(a.userId)) {
      const p = await repo().getProfile(a.userId);
      names.set(a.userId, p?.fullName || p?.email || "Student");
    }
    (a.outcomes ?? []).forEach((o, i) => {
      if (o.status !== "pending") return;
      const v = a.variants[i];
      out.push({
        attemptId: a.id,
        courseId: a.courseId,
        courseTitle: OFFERS.find((c) => c.id === a.courseId)?.title ?? a.courseId,
        testTitle: a.title,
        submittedAt: a.submittedAt ?? a.startedAt,
        student: names.get(a.userId)!,
        number: i + 1,
        questionId: o.questionId,
        topic: topicTitle(a.courseId, o.topicId),
        prompt: v.prompt,
        media: v.media,
        answer: o.yourAnswer,
        modelAnswer: v.explanation ?? "",
      });
    });
  }
  return out.sort((x, y) => x.submittedAt - y.submittedAt);
}

/** The tutor's verdict on one written answer. Returns false if it was not waiting for marking. */
export async function markWrittenAnswer(
  user: SessionUser,
  attemptId: string,
  questionId: string,
  verdict: "correct" | "incorrect",
  feedback: string,
): Promise<boolean> {
  if (!isStaff(user)) return false;
  const a = await repo().getAttempt(attemptId);
  const o = a?.outcomes?.find((x) => x.questionId === questionId);
  if (!a || !o || o.status !== "pending") return false;
  o.status = verdict;
  o.feedback = feedback.trim() || undefined;
  o.markedBy = user.email;
  o.markedAt = Date.now();
  a.correct = a.outcomes!.filter((x) => x.status === "correct").length;
  await repo().updateAttempt(a);
  return true;
}
