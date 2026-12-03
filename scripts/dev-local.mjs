// Run the Adhyan dev server against the LOCAL file store (.data/), never the live Supabase project or Razorpay.
//   node scripts/dev-local.mjs        (or the "adhyan-local" entry in .claude/launch.json) -> http://localhost:3005
// Next.js does not override variables that already exist in the environment, even empty ones, so the keys in
// .env.local are ignored. With no teacher list every local account is a teacher, and the local test account is
// made admin so every test is unlocked: one login can take a test and then mark it in Teacher Studio.
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const env = {
  ...process.env,
  NEXT_PUBLIC_SUPABASE_URL: "",
  NEXT_PUBLIC_SUPABASE_ANON_KEY: "",
  SUPABASE_SERVICE_ROLE_KEY: "",
  RAZORPAY_KEY_ID: "",
  RAZORPAY_KEY_SECRET: "",
  RAZORPAY_WEBHOOK_SECRET: "",
  TEACHER_EMAILS: "",
  ADMIN_EMAILS: "test.student@example.test",
};
const child = spawn(process.execPath, [join(root, "node_modules/next/dist/bin/next"), "dev", "-p", "3005"], {
  cwd: root,
  env,
  stdio: "inherit",
});
child.on("exit", (code) => process.exit(code ?? 0));
