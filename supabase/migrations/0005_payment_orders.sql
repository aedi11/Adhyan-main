-- Adhyan — Razorpay payment orders. Run in Supabase → SQL Editor after 0004.
-- One row per Razorpay order. Written only by the server (service role):
-- RLS on, no client policies.
create table if not exists public.payment_orders (
  order_id text primary key,                 -- Razorpay order_…
  user_id uuid not null references auth.users (id) on delete cascade,
  course_id text not null,
  plan text not null check (plan in ('full', 'part_pass', 'part_topic', 'bundle')),
  topic_id text not null default '',
  amount_inr integer not null,
  status text not null default 'created' check (status in ('created', 'paid')),
  payment_id text,
  created_at timestamptz not null default now(),
  paid_at timestamptz
);
create index if not exists payment_orders_user_idx on public.payment_orders (user_id);
alter table public.payment_orders enable row level security;
