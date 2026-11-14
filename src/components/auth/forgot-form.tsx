"use client";

import { useActionState } from "react";
import Link from "next/link";
import { CircleAlert, Loader2, MailCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { forgotPasswordAction, type FormState } from "@/app/account-actions";
import { Field, inputClass } from "./fields";

export function ForgotForm() {
  const [state, action, pending] = useActionState<FormState, FormData>(forgotPasswordAction, {});

  if (state.notice) {
    return (
      <div className="rounded-xl border bg-surface p-6 text-center">
        <MailCheck className="mx-auto h-10 w-10 text-success" />
        <h2 className="mt-3 text-lg font-semibold">Check your email</h2>
        <p className="mt-2 text-sm text-muted-foreground">{state.notice}</p>
        <Button asChild className="mt-6 w-full" variant="outline">
          <Link href="/login">Back to log in</Link>
        </Button>
      </div>
    );
  }

  return (
    <form action={action} className="space-y-5">
      {state.error && (
        <p className="flex items-start gap-2 rounded-lg border border-danger/30 bg-danger-soft px-3.5 py-3 text-sm text-danger">
          <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" /> {state.error}
        </p>
      )}
      <Field label="Email address" htmlFor="email">
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          required
          defaultValue={state.values?.email}
          placeholder="you@example.com"
          className={inputClass}
        />
      </Field>
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" /> Sending link…
          </>
        ) : (
          "Email me a reset link"
        )}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        Remembered it?{" "}
        <Link href="/login" className="font-medium text-primary hover:underline">
          Log in
        </Link>
      </p>
    </form>
  );
}
