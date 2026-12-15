import { AlertTriangle, CheckCircle2, Clock3, Files, ArrowRight } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getStats } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { formatWhen } from "../format";
import type { Stats } from "../types";

export function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let stop = false;
    const load = () => {
      getStats()
        .then((next) => {
          if (!stop) setStats(next);
        })
        .catch((reason: Error) => {
          if (!stop) setError(reason.message);
        });
    };
    load();
    const timer = window.setInterval(load, 5000);
    return () => {
      stop = true;
      window.clearInterval(timer);
    };
  }, []);

  const cards = [
    { label: "Total invoices processed", value: stats?.total_processed ?? "—", icon: Files, href: "/history", tone: "text-pine bg-emerald-50" },
    { label: "Successful extractions", value: stats?.successful ?? "—", icon: CheckCircle2, href: "/review?status=success", tone: "text-emerald-700 bg-emerald-50" },
    { label: "Failed extractions", value: stats?.failed ?? "—", icon: AlertTriangle, href: "/history?status=failed", tone: "text-rose-700 bg-rose-50" },
    { label: "Completed with warnings", value: stats?.needs_review ?? "—", icon: Clock3, href: "/review?status=completed_with_warnings", tone: "text-amber-800 bg-amber-50" },
  ];

  return (
    <div className="px-8 py-7">
      <div className="flex items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Overview</p>
          <h1 className="mt-1 font-serif text-4xl">Dashboard</h1>
        </div>
        <Link to="/upload" className="rounded-xl bg-pine px-4 py-2.5 text-sm font-semibold text-white">
          Upload invoices
        </Link>
      </div>
      {error && <p className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}
      <section className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => (
          <Link key={card.label} to={card.href} className="rounded-2xl border border-line bg-card p-5 shadow-sm transition hover:-translate-y-0.5">
            <div className="flex items-center justify-between">
              <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${card.tone}`}>
                <card.icon size={18} />
              </span>
              <ArrowRight size={16} className="text-stone-400" />
            </div>
            <p className="mt-5 text-sm text-stone-500">{card.label}</p>
            <p className="tabular mt-1 text-3xl font-semibold">{card.value}</p>
          </Link>
        ))}
      </section>
      <section className="mt-6 grid gap-4 xl:grid-cols-[1.3fr_0.7fr]">
        <div className="rounded-2xl border border-line bg-card p-5">
          <h2 className="text-lg font-semibold">Recent processing</h2>
          <div className="mt-4 divide-y divide-line">
            {(stats?.recent ?? []).length === 0 && <p className="py-8 text-sm text-stone-500">No invoices have been processed yet.</p>}
            {stats?.recent.map((item) => (
              <div key={item.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate font-medium">{item.filename}{(item.page_count ?? 0) > 1 ? ` · page ${item.page_number}` : ""}</p>
                  <p className="text-sm text-stone-500">
                    {item.order_no || "No order number"} · {formatWhen(item.processed_at || item.upload_date)}
                  </p>
                </div>
                <StatusBadge status={item.extraction_status === "pending" ? item.processing_status : item.extraction_status} />
              </div>
            ))}
          </div>
        </div>
        <div className="space-y-4">
          <div className="rounded-2xl border border-line bg-card p-5">
            <h2 className="text-lg font-semibold">Processing statistics</h2>
            <p className="mt-4 text-sm text-stone-500">Success rate</p>
            <p className="tabular text-3xl font-semibold">{stats ? `${stats.success_rate}%` : "—"}</p>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-stone-200">
              <div className="h-full rounded-full bg-moss" style={{ width: `${stats?.success_rate ?? 0}%` }} />
            </div>
            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between"><dt className="text-stone-500">Average items per invoice</dt><dd className="tabular font-medium">{stats?.average_items ?? "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-stone-500">Still processing</dt><dd className="tabular font-medium">{stats?.pending ?? "—"}</dd></div>
              {Object.entries(stats?.sources ?? {}).map(([source, count]) => (
                <div key={source} className="flex justify-between">
                  <dt className="text-stone-500">Read with {source}</dt>
                  <dd className="tabular font-medium">{count}</dd>
                </div>
              ))}
            </dl>
          </div>
          <div className="rounded-2xl border border-line bg-card p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Latest batches</h2>
              <Link to="/history" className="text-sm font-medium text-moss">History</Link>
            </div>
            <div className="mt-3 space-y-3">
              {(stats?.batches ?? []).length === 0 && <p className="text-sm text-stone-500">No batches yet.</p>}
              {stats?.batches.map((batch) => (
                <Link key={batch.id} to={`/review?batch=${batch.id}`} className="block rounded-xl border border-line px-3 py-3 hover:bg-stone-50">
                  <div className="flex items-center justify-between">
                    <p className="font-medium">Batch {batch.id}</p>
                    <StatusBadge status={batch.status} />
                  </div>
                  <p className="mt-1 text-sm text-stone-500">
                    {batch.file_count} files · {batch.success_count} success · {batch.review_count} review · {batch.failed_count} failed
                  </p>
                </Link>
              ))}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
