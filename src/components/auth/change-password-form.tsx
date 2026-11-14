"use client";

import { useActionState } from "react";
import { CheckCircle2, CircleAlert, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { changePasswordAction, type FormState } from "@/app/account-actions";
import { Field, inputClass } from "./fields";

export function ChangePasswordForm() {
  const [state, action, pending] = useActionState<FormState, FormData>(changePasswordAction, {});
  const e = state.fieldErrors ?? {};
  return (
    <form action={action} className="space-y-4">
      {state.notice && (
        <p className="flex items-center gap-2 rounded-lg border border-success/30 bg-success-soft px-3.5 py-3 text-sm text-success">
          <CheckCircle2 className="h-4 w-4 shrink-0" /> {state.notice}
        </p>
      )}
      {state.error && (
        <p className="flex items-start gap-2 rounded-lg border border-danger/30 bg-danger-soft px-3.5 py-3 text-sm text-danger">
          <CircleAlert className="mt-0.5 h-4 w-4 shrink-0" /> {state.error}
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="New password" htmlFor="password" error={e.password} hint="At least 8 characters.">
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            className={inputClass}
            aria-invalid={e.password ? true : undefined}
          />
        </Field>
        <Field label="Confirm new password" htmlFor="confirm" error={e.confirm}>
          <input
            id="confirm"
            name="confirm"
            type="password"
            autoComplete="new-password"
            className={inputClass}
            aria-invalid={e.confirm ? true : undefined}
          />
        </Field>
      </div>
      <Button type="submit" disabled={pending}>
        {pending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" /> Saving…
          </>
        ) : (
          "Update password"
        )}
      </Button>
    </form>
  );
}
