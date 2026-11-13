import { BUSINESS, PolicyPage } from "@/components/policy-page";

export const metadata = { title: "Terms of Use · Adhyan" };

export default function TermsPage() {
  return (
    <PolicyPage title="Terms of Use">
      <p>
        These terms govern your use of Adhyan (adhyaan.ai), an online test-series platform operated by{" "}
        {BUSINESS.name}. By creating an account or making a purchase you agree to them.
      </p>
      <h2>Accounts</h2>
      <ul>
        <li>You must give accurate registration details and keep your password private.</li>
        <li>An account is for one person. Sharing accounts or test content is not allowed.</li>
        <li>We may suspend accounts that misuse the service, including copying or redistributing questions.</li>
      </ul>
      <h2>Purchases and access</h2>
      <ul>
        <li>Prices are shown in Indian Rupees (₹) and include applicable taxes.</li>
        <li>Each plan (Full Test Series, a single Part Test topic, the All-Topics Pass or the Complete Bundle) is a one-time payment that unlocks the tests it describes for 12 months from purchase.</li>
        <li>Payments are processed securely by Razorpay. We do not store your card or bank details.</li>
        <li>All sales are final; see the Refund Policy.</li>
      </ul>
      <h2>Content</h2>
      <p>
        All questions, solutions and analysis on Adhyan are our intellectual property and are licensed to you for
        personal study only. You may not copy, record, publish or resell them.
      </p>
      <h2>Limitation of liability</h2>
      <p>
        Adhyan is a practice and assessment tool. Scores and percentiles are indicative and are not a guarantee of
        results in any examination.
      </p>
      <h2>Contact</h2>
      <p>Questions about these terms: {BUSINESS.email}.</p>
    </PolicyPage>
  );
}
