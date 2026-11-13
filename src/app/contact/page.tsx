import { BUSINESS, PolicyPage } from "@/components/policy-page";

export const metadata = { title: "Contact Us · Adhyan" };

export default function ContactPage() {
  return (
    <PolicyPage title="Contact Us">
      <p>We usually reply within one working day.</p>
      <dl className="grid gap-4 sm:grid-cols-[160px_1fr]">
        <dt className="font-medium">Business name</dt>
        <dd>{BUSINESS.name}</dd>
        <dt className="font-medium">Email</dt>
        <dd>{BUSINESS.email}</dd>
        <dt className="font-medium">Phone</dt>
        <dd>{BUSINESS.phone}</dd>
        <dt className="font-medium">Address</dt>
        <dd>{BUSINESS.address}</dd>
      </dl>
    </PolicyPage>
  );
}
