"use client"; // Error boundaries must be Client Components

import { useEffect } from "react";

/** Last-resort fallback when the root layout itself fails. Must render <html>/<body>. */
export default function GlobalError({
  error,
  unstable_retry,
}: {
  error: Error & { digest?: string };
  unstable_retry: () => void;
}) {
  useEffect(() => {
    console.error("Global error", error.digest ?? "", error);
  }, [error]);

  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", background: "#f5f6fb", color: "#161a33" }}>
        <div style={{ minHeight: "100dvh", display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }}>
          <div style={{ maxWidth: 420, textAlign: "center" }}>
            <h1 style={{ fontSize: 20, fontWeight: 600 }}>Adhyan is having trouble loading</h1>
            <p style={{ marginTop: 8, fontSize: 14, color: "#646b85" }}>
              Please try again in a moment. Your answers and purchases are safe.
            </p>
            <button
              onClick={() => unstable_retry()}
              style={{ marginTop: 20, padding: "10px 18px", borderRadius: 8, border: 0, background: "#4f46e5", color: "#fff", fontWeight: 600, cursor: "pointer" }}
            >
              Try again
            </button>
          </div>
        </div>
      </body>
    </html>
  );
}
