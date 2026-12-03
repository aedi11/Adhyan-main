import { CheckCircle2, XCircle } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/page-header";
import { requireTeacher } from "@/lib/server/auth";
import { listPendingAnswers } from "@/lib/server/tests";
import { markAnswerAction } from "@/app/teacher-actions";

export const metadata = { title: "Written answers to mark · Adhyan" };

export default async function MarkingPage() {
  const user = await requireTeacher();
  const items = await listPendingAnswers(user);

  return (
    <div className="space-y-8">
      <PageHeader
        back={{ href: "/teacher", label: "Teacher Studio" }}
        eyebrow="Teacher Studio"
        title="Written answers to mark"
        description="Written answers are never marked automatically. Compare each one with the model answer, mark it, and add a comment if it helps; the student's score updates at once."
      />

      {items.length === 0 ? (
        <Card className="p-6 text-sm text-muted-foreground">
          Nothing to mark. New written answers appear here as soon as a student submits a test.
        </Card>
      ) : (
        <div className="space-y-5">
          <p className="text-sm text-muted-foreground">
            {items.length} answer{items.length === 1 ? "" : "s"} waiting, oldest first.
          </p>
          {items.map((it) => (
            <Card key={`${it.attemptId}:${it.questionId}`} className="p-6">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
                <span className="font-semibold text-foreground">{it.student}</span>
                <span>· {it.courseTitle}</span>
                <span>· {it.testTitle}, question {it.number}</span>
                <span>· {it.topic}</span>
                <span className="ml-auto">
                  {new Date(it.submittedAt).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                </span>
              </div>
              <p className="prompt-text mt-3 text-[15px] leading-relaxed">{it.prompt}</p>
              {it.media && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={it.media} alt="Figure" className="mt-4 max-h-64 rounded-lg border bg-white p-2" />
              )}
              <div className="mt-4 grid gap-3 text-sm md:grid-cols-2">
                <div className="rounded-lg border px-4 py-3">
                  <p className="text-xs text-muted-foreground">Student&apos;s answer</p>
                  <p className="mt-1 whitespace-pre-wrap">{it.answer}</p>
                </div>
                <div className="rounded-lg border border-success/40 bg-success-soft px-4 py-3">
                  <p className="text-xs text-muted-foreground">Model answer</p>
                  <p className="mt-1 whitespace-pre-wrap">{it.modelAnswer || "No model answer was given for this question."}</p>
                </div>
              </div>
              <form action={markAnswerAction} className="mt-4 space-y-3">
                <input type="hidden" name="attemptId" value={it.attemptId} />
                <input type="hidden" name="questionId" value={it.questionId} />
                <label className="block text-xs text-muted-foreground" htmlFor={`fb-${it.attemptId}-${it.questionId}`}>
                  Comment for the student (optional)
                </label>
                <textarea
                  id={`fb-${it.attemptId}-${it.questionId}`}
                  name="feedback"
                  rows={2}
                  className="w-full resize-y rounded-lg border bg-surface px-3 py-2 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/15"
                />
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" name="verdict" value="correct">
                    <CheckCircle2 className="h-4 w-4" /> Mark correct
                  </Button>
                  <Button type="submit" name="verdict" value="incorrect" variant="outline">
                    <XCircle className="h-4 w-4" /> Mark incorrect
                  </Button>
                </div>
              </form>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
