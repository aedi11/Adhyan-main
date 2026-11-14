import { AuthFrame } from "@/components/auth/auth-frame";
import { ForgotForm } from "@/components/auth/forgot-form";

export const metadata = { title: "Reset password · Adhyan" };

export default function ForgotPasswordPage() {
  return (
    <AuthFrame>
      <h1 className="text-2xl font-semibold tracking-tight">Reset your password</h1>
      <p className="mt-1.5 text-sm text-muted-foreground">
        Enter the email you registered with and we will send you a link to set a new password.
      </p>
      <div className="mt-8">
        <ForgotForm />
      </div>
    </AuthFrame>
  );
}
