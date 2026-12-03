import Link from "next/link";
import { KeyRound } from "lucide-react";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/page-header";
import { ChangePasswordForm } from "@/components/auth/change-password-form";
import { requireUser } from "@/lib/server/auth";
import { getAccess, listCourses, topicTitle } from "@/lib/server/tests";

export const metadata = { title: "My account · Adhyan" };

const PLAN_LABEL = {
  full: "Full Test Series",
  part_pass: "Part Test · All-Topics Pass",
  part_topic: "Part Test",
  bundle: "Complete Bundle",
} as const;

export default async function AccountPage({
  searchParams,
}: {
  searchParams: Promise<{ reset?: string }>;
}) {
  const { reset } = await searchParams;
  const user = await requireUser();
  const purchases = (
    await Promise.all(
      listCourses().map(async (c) =>
        (await getAccess(user, c.id)).purchases.map((p) => ({ ...p, course: c.title })),
      ),
    )
  )
    .flat()
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt));

  const profile: [string, string][] = [
    ["Name", user.fullName],
    ["Email", user.email],
    ["Mobile", user.mobile || "—"],
    ["Country", user.country || "—"],
    ["I am a", user.userType || "—"],
    ["Field of study", user.field || "—"],
  ];

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader eyebrow="Account" title="My account" description="Your details, password and purchases." />

      {reset && (
        <Card className="flex items-start gap-3 border-primary/30 bg-primary-soft/50 p-4 text-sm">
          <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
          <p>You are signed in from your reset link. Set a new password below.</p>
        </Card>
      )}

      <Card className="p-6">
        <h2 className="font-semibold">Profile</h2>
        <dl className="mt-4 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[140px_1fr]">
          {profile.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="break-words">{v}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <Card className="p-6">
        <h2 className="font-semibold">Change password</h2>
        <div className="mt-4">
          <ChangePasswordForm />
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="p-6 pb-4">
          <h2 className="font-semibold">Purchases</h2>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Your receipts. Quote the payment reference if you contact support.
          </p>
        </div>
        {purchases.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-sm">
              <thead className="border-y bg-surface-muted/60 text-left text-xs text-muted-foreground">
                <tr>
                  <th className="px-6 py-2.5 font-medium">Date</th>
                  <th className="px-3 py-2.5 font-medium">Plan</th>
                  <th className="px-3 py-2.5 text-right font-medium">Amount</th>
                  <th className="px-6 py-2.5 font-medium">Payment reference</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {purchases.map((p) => (
                  <tr key={`${p.plan}-${p.topicId}-${p.reference}`}>
                    <td className="px-6 py-3 text-muted-foreground">
                      {new Date(p.createdAt).toLocaleDateString("en-IN", { dateStyle: "medium" })}
                    </td>
                    <td className="px-3 py-3">
                      {PLAN_LABEL[p.plan]}
                      {p.topicId ? ` · ${topicTitle(p.courseId, p.topicId)}` : ""}
                      <span className="block text-xs text-muted-foreground">{p.course}</span>
                    </td>
                    <td className="px-3 py-3 text-right tabular-nums">₹{p.amountInr.toLocaleString("en-IN")}</td>
                    <td className="px-6 py-3 font-mono text-xs text-muted-foreground">{p.reference}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="px-6 pb-6 text-sm text-muted-foreground">
            No purchases yet.{" "}
            <Link href="/learn" className="font-medium text-primary hover:underline">
              See plans
            </Link>
          </p>
        )}
      </Card>
    </div>
  );
}
