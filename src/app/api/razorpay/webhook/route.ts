import { NextResponse, type NextRequest } from "next/server";
import { verifyWebhookSignature } from "@/lib/server/razorpay";
import { fulfilOrder } from "@/lib/server/tests";

/**
 * Razorpay webhook (events: payment.captured, order.paid). Backup for a
 * student who pays and closes the tab before the checkout handler runs.
 * Verified with the webhook secret; fulfilment is idempotent.
 */
export async function POST(request: NextRequest) {
  const raw = await request.text();
  const signature = request.headers.get("x-razorpay-signature") ?? "";
  if (!verifyWebhookSignature(raw, signature)) {
    return NextResponse.json({ error: "invalid signature" }, { status: 400 });
  }

  let event: {
    event?: string;
    payload?: {
      payment?: { entity?: { id?: string; order_id?: string; status?: string } };
      order?: { entity?: { id?: string } };
    };
  };
  try {
    event = JSON.parse(raw);
  } catch {
    return NextResponse.json({ error: "bad json" }, { status: 400 });
  }

  if (event.event === "payment.captured" || event.event === "order.paid") {
    const payment = event.payload?.payment?.entity;
    const orderId = payment?.order_id ?? event.payload?.order?.entity?.id;
    if (orderId && payment?.id) {
      const result = await fulfilOrder(orderId, payment.id);
      return NextResponse.json({ ok: true, result });
    }
  }
  // Acknowledge everything else so Razorpay does not retry.
  return NextResponse.json({ ok: true, ignored: event.event ?? "unknown" });
}
