import { BUSINESS, PolicyPage } from "@/components/policy-page";

export const metadata = { title: "Privacy Policy · Adhyan" };

export default function PrivacyPage() {
  return (
    <PolicyPage title="Privacy Policy">
      <p>This policy explains what {BUSINESS.name} collects when you use Adhyan and how it is used.</p>
      <h2>What we collect</h2>
      <ul>
        <li>Registration details: name, email address, mobile number, country, and field of study.</li>
        <li>Your test attempts, answers, scores and time taken, used to produce your analysis.</li>
        <li>Purchase records (plan, amount, payment reference). Card, UPI and bank details are handled by Razorpay and never reach us.</li>
      </ul>
      <h2>How we use it</h2>
      <ul>
        <li>To run your account, deliver tests and show your results and analytics.</li>
        <li>To compute anonymous percentiles across students who took the same test.</li>
        <li>To send account emails such as sign-up confirmation.</li>
      </ul>
      <h2>Sharing</h2>
      <p>
        We do not sell your data. It is stored with our infrastructure providers (Supabase for the database, Vercel
        for hosting) and Razorpay for payments, only as needed to provide the service.
      </p>
      <h2>Your choices</h2>
      <p>You can ask us to correct or delete your account and data by writing to {BUSINESS.email}.</p>
    </PolicyPage>
  );
}
