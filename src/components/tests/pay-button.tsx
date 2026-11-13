"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { CircleAlert, Loader2, Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { beginPaymentAction, confirmPaymentAction, purchaseAction } from "@/app/account-actions";
import type { Plan } from "@/lib/server/repo";

type RazorpayResponse = { razorpay_payment_id: string; razorpay_order_id: string; razorpay_signature: string };
type RazorpayInstance = { open: () => void; on: (e: string, cb: (r: { error?: { description?: string } }) => void) => void };
declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => RazorpayInstance;
  }
}

function loadCheckout(): Promise<boolean> {
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve(true);
    s.onerror = () => resolve(false);
    document.body.appendChild(s);
  });
}

/**
 * "Pay ₹X": creates a Razorpay order on the server (amount computed there),
 * opens Razorpay Checkout, then has the server verify the signature before
 * unlocking. Falls back to the simulated purchase when Razorpay isn't set up.
 */
export function PayButton({
  amount,
  courseId,
  plan,
  topicId,
}: {
  amount: number;
  courseId: string;
  plan: Plan;
  topicId: string;
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pay = () => {
    setError(null);
    setBusy(true);
    startTransition(async () => {
      const r = await beginPaymentAction(courseId, plan, topicId);
      if (r.kind === "error") {
        setError(r.message);
        setBusy(false);
        return;
      }
      if (r.kind === "redirect") {
        router.push(r.to);
        return;
      }
      if (r.kind === "simulated") {
        await purchaseAction(courseId, plan, topicId); // redirects
        return;
      }
      if (!(await loadCheckout()) || !window.Razorpay) {
        setError("Could not load the payment window. Check your connection and try again.");
        setBusy(false);
        return;
      }
      const rzp = new window.Razorpay({
        key: r.keyId,
        order_id: r.orderId,
        amount: r.amountPaise,
        currency: "INR",
        name: "Adhyan",
        description: r.description,
        prefill: { name: r.name, email: r.email, contact: r.contact },
        theme: { color: "#4f46e5" },
        handler: async (resp: RazorpayResponse) => {
          const c = await confirmPaymentAction(resp.razorpay_order_id, resp.razorpay_payment_id, resp.razorpay_signature);
          if (c.ok) router.push(c.to);
          else {
            setError(c.message);
            setBusy(false);
          }
        },
        modal: { ondismiss: () => setBusy(false) },
      });
      rzp.on("payment.failed", (e) => {
        setError(e.error?.description ? `Payment failed: ${e.error.description}` : "Payment failed. Please try again.");
        setBusy(false);
      });
      rzp.open();
    });
  };

  const loading = pending || busy;
  return (
    <div>
      <Button type="button" size="lg" className="w-full" disabled={loading} onClick={pay}>
        {loading ? (
          <><Loader2 className="h-4 w-4 animate-spin" /> Processing payment…</>
        ) : (
          <><Lock className="h-4 w-4" /> Pay ₹{amount.toLocaleString("en-IN")}</>
        )}
      </Button>
      {error && (
        <p className="mt-3 flex items-start gap-2 rounded-lg bg-danger-soft px-3 py-2 text-xs text-danger">
          <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {error}
        </p>
      )}
    </div>
  );
}
