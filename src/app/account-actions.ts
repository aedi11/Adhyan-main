"use server";

import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
import { z } from "zod";
import { changePassword, requestPasswordReset, requireUser, signIn, signOut, signUp } from "@/lib/server/auth";
import { razorpayConfig, verifyPaymentSignature } from "@/lib/server/razorpay";
import {
  completeSimulatedPurchase,
  fulfilOrder,
  startPayment,
  getCourseOffer,
  saveAnswers,
  startTest,
  submitTest,
} from "@/lib/server/tests";
import type { SubmittedAnswer } from "@/lib/domain/grading";
import type { Plan, TestKind } from "@/lib/server/repo";
import { COUNTRIES, FIELDS, USER_TYPES } from "@/lib/profile-options";

export interface FormState {
  error?: string;
  fieldErrors?: Record<string, string>;
  notice?: string;
  values?: Record<string, string>;
}

/** Only allow same-site relative paths as post-login destinations. */
function safeNext(raw: FormDataEntryValue | null): string {
  const s = typeof raw === "string" ? raw : "";
  return s.startsWith("/") && !s.startsWith("//") ? s : "/dashboard";
}

const registerSchema = z
  .object({
    fullName: z.string().trim().min(2, "Enter your full name."),
    email: z.string().trim().email("Enter a valid email address."),
    mobile: z
      .string()
      .trim()
      .regex(/^\+?[0-9][0-9\s-]{7,15}$/, "Enter a valid mobile number."),
    country: z.enum(COUNTRIES, { message: "Select your country." }),
    userType: z.enum(USER_TYPES, { message: "Select what describes you." }),
    field: z.enum(FIELDS, { message: "Select your field of study." }),
    password: z.string().min(8, "Use at least 8 characters."),
    confirm: z.string(),
    terms: z.literal("on", { message: "Please accept the terms to continue." }),
  })
  .refine((v) => v.password === v.confirm, {
    path: ["confirm"],
    message: "Passwords do not match.",
  });

export async function registerAction(_prev: FormState, form: FormData): Promise<FormState> {
  const raw = Object.fromEntries(
    ["fullName", "email", "mobile", "country", "userType", "field", "password", "confirm", "terms"].map(
      (k) => [k, String(form.get(k) ?? "")],
    ),
  );
  const { password: _p, confirm: _c, ...values } = raw;
  void _p;
  void _c;
  const parsed = registerSchema.safeParse(raw);
  if (!parsed.success) {
    const fieldErrors: Record<string, string> = {};
    for (const issue of parsed.error.issues) {
      const key = String(issue.path[0]);
      fieldErrors[key] ??= issue.message;
    }
    return { fieldErrors, values };
  }

  let res: Awaited<ReturnType<typeof signUp>>;
  try {
    res = await signUp(parsed.data);
  } catch (e) {
    console.error("registerAction failed", e);
    return { error: `Registration failed on the server: ${e instanceof Error ? e.message : String(e)}`, values };
  }
  if (!res.ok) return { error: res.error, values };
  if (res.needsConfirmation) {
    return {
      notice: `We've sent a confirmation link to ${parsed.data.email}. Open it to activate your account, then log in.`,
    };
  }
  redirect(safeNext(form.get("next")));
}

export async function loginAction(_prev: FormState, form: FormData): Promise<FormState> {
  const email = String(form.get("email") ?? "");
  const password = String(form.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password.", values: { email } };
  let res: Awaited<ReturnType<typeof signIn>>;
  try {
    res = await signIn(email, password);
  } catch (e) {
    console.error("loginAction failed", e);
    return { error: `Login failed on the server: ${e instanceof Error ? e.message : String(e)}`, values: { email } };
  }
  if (!res.ok) return { error: res.error, values: { email } };
  redirect(safeNext(form.get("next")));
}

export async function forgotPasswordAction(_prev: FormState, form: FormData): Promise<FormState> {
  const email = String(form.get("email") ?? "").trim();
  if (!z.string().email().safeParse(email).success) {
    return { error: "Enter the email address you registered with.", values: { email } };
  }
  const res = await requestPasswordReset(email);
  if (!res.ok) return { error: res.error, values: { email } };
  return {
    notice: `If an account exists for ${email}, we've emailed a link to reset the password. Check your inbox and spam folder.`,
  };
}

export async function changePasswordAction(_prev: FormState, form: FormData): Promise<FormState> {
  const user = await requireUser();
  const password = String(form.get("password") ?? "");
  const confirm = String(form.get("confirm") ?? "");
  if (password.length < 8) return { fieldErrors: { password: "Use at least 8 characters." } };
  if (password !== confirm) return { fieldErrors: { confirm: "Passwords do not match." } };
  const res = await changePassword(user.id, password);
  if (!res.ok) return { error: res.error };
  return { notice: "Your password has been updated." };
}

export async function logoutAction() {
  await signOut();
  redirect("/");
}

// ───────────────────────── Tests ─────────────────────────

export async function startTestAction(courseId: string, kind: TestKind, testIndex: number) {
  const user = await requireUser();
  const res = await startTest(user, courseId, kind === "part" ? "part" : "full", testIndex);
  if (!res.ok) {
    redirect(res.reason === "locked" ? `/checkout/${courseId}` : `/learn/${courseId}`);
  }
  redirect(`/quiz/${res.attemptId}`);
}

export async function saveAnswersAction(attemptId: string, answers: Record<string, SubmittedAnswer>) {
  const user = await requireUser();
  await saveAnswers(user, attemptId, answers);
}

export async function submitTestAction(
  attemptId: string,
  answers: Record<string, SubmittedAnswer>,
  timeSpent: Record<string, number>,
) {
  const user = await requireUser();
  await submitTest(user, attemptId, answers, timeSpent);
  revalidatePath("/dashboard");
  revalidatePath("/analytics");
  redirect(`/results/${attemptId}`);
}

const PLANS: Plan[] = ["full", "part_pass", "part_topic", "bundle"];

/** Simulated payment for one plan (and topic, for a single Part Test). */
export async function purchaseAction(courseId: string, plan: Plan, topicId: string) {
  const user = await requireUser();
  if (!getCourseOffer(courseId) || !PLANS.includes(plan)) redirect("/learn");
  // With real payments configured, nothing may unlock without a verified payment.
  if (razorpayConfig()) redirect(`/checkout/${courseId}?plan=${plan}`);
  await completeSimulatedPurchase(user, courseId, plan, topicId);
  revalidatePath(`/learn/${courseId}`);
  const mode = plan === "part_pass" || plan === "part_topic" ? "part" : "full";
  redirect(`/learn/${courseId}?mode=${mode}&purchased=${plan}`);
}

// ───────────────────────── Razorpay ─────────────────────────

export type BeginPaymentResult =
  | { kind: "redirect"; to: string }
  | { kind: "razorpay"; orderId: string; amountPaise: number; keyId: string; description: string; name: string; email: string; contact: string }
  | { kind: "simulated" }
  | { kind: "error"; message: string };

const testsHref = (courseId: string, plan: Plan) =>
  `/learn/${courseId}?mode=${plan === "part_pass" || plan === "part_topic" ? "part" : "full"}&purchased=${plan}`;

/** Step 1: create a Razorpay order for the server-computed amount. */
export async function beginPaymentAction(courseId: string, plan: Plan, topicId: string): Promise<BeginPaymentResult> {
  const user = await requireUser();
  if (!getCourseOffer(courseId) || !PLANS.includes(plan)) return { kind: "error", message: "Unknown plan." };
  try {
    const r = await startPayment(user, courseId, plan, topicId);
    if (r.kind === "owned" || r.kind === "free") {
      revalidatePath(`/learn/${courseId}`);
      return { kind: "redirect", to: testsHref(courseId, plan) };
    }
    if (r.kind === "simulated") return { kind: "simulated" };
    return { ...r, name: user.fullName, email: user.email, contact: user.mobile };
  } catch (e) {
    console.error("beginPaymentAction failed", e);
    return { kind: "error", message: "Could not start the payment. Please try again." };
  }
}

/** Step 2: Razorpay Checkout succeeded — verify the signature, then unlock. */
export async function confirmPaymentAction(
  orderId: string,
  paymentId: string,
  signature: string,
): Promise<{ ok: true; to: string } | { ok: false; message: string }> {
  const user = await requireUser();
  if (!verifyPaymentSignature(orderId, paymentId, signature)) {
    return { ok: false, message: "Payment could not be verified. If money was deducted, it will be confirmed automatically within a few minutes." };
  }
  const { repo } = await import("@/lib/server/repo");
  const order = await repo().getOrder(orderId);
  if (!order || order.userId !== user.id) return { ok: false, message: "Order not found." };
  await fulfilOrder(orderId, paymentId);
  revalidatePath(`/learn/${order.courseId}`);
  revalidatePath("/dashboard");
  return { ok: true, to: testsHref(order.courseId, order.plan) };
}
