import "server-only";
import crypto from "node:crypto";

/**
 * Razorpay (Orders API + Standard Checkout), called over its REST API.
 *
 * Flow: the server creates an order for the exact payable amount → the browser
 * opens Razorpay Checkout with that order → on success the server verifies the
 * signature before unlocking anything. The webhook (payment.captured /
 * order.paid) is the backup for a student who closes the tab after paying.
 * Without keys the app keeps the simulated checkout.
 */
export function razorpayConfig() {
  const keyId = (process.env.RAZORPAY_KEY_ID ?? "").trim();
  const keySecret = (process.env.RAZORPAY_KEY_SECRET ?? "").trim();
  const webhookSecret = (process.env.RAZORPAY_WEBHOOK_SECRET ?? "").trim();
  if (!keyId.startsWith("rzp_") || !keySecret) return null;
  return { keyId, keySecret, webhookSecret, live: keyId.startsWith("rzp_live_") };
}

export interface RazorpayOrder {
  id: string; // order_…
  amount: number; // paise
  currency: string;
  status: string;
}

export async function createRazorpayOrder(
  amountInr: number,
  receipt: string,
  notes: Record<string, string>,
): Promise<RazorpayOrder> {
  const cfg = razorpayConfig();
  if (!cfg) throw new Error("Razorpay is not configured");
  const res = await fetch("https://api.razorpay.com/v1/orders", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Basic ${Buffer.from(`${cfg.keyId}:${cfg.keySecret}`).toString("base64")}`,
    },
    body: JSON.stringify({ amount: Math.round(amountInr * 100), currency: "INR", receipt, notes }),
    cache: "no-store",
  });
  const body = await res.json();
  if (!res.ok) {
    throw new Error(`Razorpay order failed: ${body?.error?.description ?? res.status}`);
  }
  return body as RazorpayOrder;
}

function safeEqualHex(a: string, b: string) {
  const x = Buffer.from(a, "utf8");
  const y = Buffer.from(b, "utf8");
  return x.length === y.length && crypto.timingSafeEqual(x, y);
}

/** Checkout success: signature = HMAC_SHA256(order_id + "|" + payment_id, key_secret). */
export function verifyPaymentSignature(orderId: string, paymentId: string, signature: string) {
  const cfg = razorpayConfig();
  if (!cfg) return false;
  const expected = crypto.createHmac("sha256", cfg.keySecret).update(`${orderId}|${paymentId}`).digest("hex");
  return safeEqualHex(expected, signature);
}

/** Webhook: X-Razorpay-Signature = HMAC_SHA256(raw body, webhook secret). */
export function verifyWebhookSignature(rawBody: string, signature: string) {
  const cfg = razorpayConfig();
  if (!cfg?.webhookSecret || !signature) return false;
  const expected = crypto.createHmac("sha256", cfg.webhookSecret).update(rawBody).digest("hex");
  return safeEqualHex(expected, signature);
}
