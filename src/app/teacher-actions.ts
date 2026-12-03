"use server";

import { revalidatePath } from "next/cache";
import { requireTeacher } from "@/lib/server/auth";
import { markWrittenAnswer } from "@/lib/server/tests";

/** The tutor marks one written answer correct or incorrect, with an optional comment for the student. */
export async function markAnswerAction(formData: FormData) {
  const user = await requireTeacher();
  const attemptId = String(formData.get("attemptId") ?? "");
  const questionId = String(formData.get("questionId") ?? "");
  const verdict = formData.get("verdict") === "correct" ? "correct" : "incorrect";
  const feedback = String(formData.get("feedback") ?? "").slice(0, 2000);
  if (!attemptId || !questionId) return;
  await markWrittenAnswer(user, attemptId, questionId, verdict, feedback);
  revalidatePath("/teacher/marking");
  revalidatePath("/teacher");
}
