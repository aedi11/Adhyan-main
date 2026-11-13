import { BUSINESS, PolicyPage } from "@/components/policy-page";

export const metadata = { title: "Refund Policy · Adhyan" };

export default function RefundsPage() {
  return (
    <PolicyPage title="Refund and Cancellation Policy">
      <p>
        <strong>All sales are final.</strong> Purchases on Adhyan are one-time payments for digital test content
        that is unlocked immediately, so we do not offer refunds or cancellations once a payment is complete.
      </p>
      <p>
        Every course includes free trial papers so you can try the tests before buying. Please use them to decide
        whether a plan is right for you.
      </p>
      <h2>Payment problems</h2>
      <ul>
        <li>
          If money was deducted but your tests were not unlocked, the payment is usually confirmed automatically
          within a few minutes. If it is not, write to {BUSINESS.email} with your registered email and the payment
          reference, and we will unlock your purchase or return the amount.
        </li>
        <li>Duplicate charges for the same purchase are refunded in full to the original payment method.</li>
        <li>Approved returns are processed within 5–7 working days through Razorpay.</li>
      </ul>
    </PolicyPage>
  );
}
