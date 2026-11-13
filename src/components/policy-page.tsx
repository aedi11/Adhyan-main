import Link from "next/link";
import { Brand } from "@/components/brand";

/** Business details shown on the policy pages. Fill in before going live. */
export const BUSINESS = {
  name: "[BUSINESS NAME]",
  email: "[SUPPORT EMAIL]",
  phone: "[PHONE]",
  address: "[REGISTERED ADDRESS]",
  updated: "13 November 2026",
};

/** Plain, readable frame for Terms / Privacy / Refunds / Contact. */
export function PolicyPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-surface">
      <header className="border-b">
        <div className="mx-auto flex h-16 max-w-3xl items-center px-4 sm:px-6">
          <Brand />
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-2 text-sm text-muted-foreground">Last updated: {BUSINESS.updated}</p>
        <div className="mt-8 space-y-5 text-[15px] leading-relaxed [&_h2]:mt-8 [&_h2]:text-lg [&_h2]:font-semibold [&_li]:ml-5 [&_li]:list-disc [&_ul]:space-y-1.5">
          {children}
        </div>
      </main>
      <PolicyFooter />
    </div>
  );
}

export function PolicyFooter() {
  return (
    <footer className="border-t">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-6 text-sm text-muted-foreground sm:px-6">
        <span>© {new Date().getFullYear()} Adhyan</span>
        <Link href="/terms" className="hover:text-foreground">Terms</Link>
        <Link href="/privacy" className="hover:text-foreground">Privacy</Link>
        <Link href="/refunds" className="hover:text-foreground">Refunds</Link>
        <Link href="/contact" className="hover:text-foreground">Contact</Link>
      </div>
    </footer>
  );
}
