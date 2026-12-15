import { BookOpen, CircleHelp, FileScan, History, LayoutDashboard, Settings, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { apiKey, getHealth, setApiKey } from "../api";
import type { Health } from "../types";

const links = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/upload", label: "Upload Invoices", icon: Upload, end: false },
  { to: "/history", label: "Extraction History", icon: History, end: false },
  { to: "/settings", label: "Settings", icon: Settings, end: false },
  { to: "/how-to", label: "How to", icon: BookOpen, end: false },
  { to: "/help", label: "Help", icon: CircleHelp, end: false },
];

export function Shell() {
  const [health, setHealth] = useState<Health | null>(null);
  const [installedVersion, setInstalledVersion] = useState("");
  const [key, setKey] = useState(apiKey());
  const [unlocked, setUnlocked] = useState(Boolean(apiKey()));
  const [error, setError] = useState("");

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth(null));
    window.invoiceDesk
      ?.getInfo()
      .then((info) => setInstalledVersion(info.version))
      .catch(() => setInstalledVersion(""));
  }, []);

  const locked = Boolean(health?.auth_required) && !unlocked;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col bg-[#162e2a] text-[#f6f3ec]">
        <div className="flex items-center gap-3 px-5 py-6">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10">
            <FileScan size={20} />
          </span>
          <div>
            <p className="font-serif text-[1.35rem] leading-none">Extractor</p>
            <p className="mt-1 text-[11px] uppercase tracking-[0.16em] text-white/55">Invoice desk</p>
          </div>
        </div>
        <nav className="flex flex-1 flex-col gap-1 px-3">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                  isActive ? "bg-white/10 text-white" : "text-white/70 hover:bg-white/5 hover:text-white"
                }`
              }
            >
              <link.icon size={18} />
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-white/10 px-5 py-4 text-xs text-white/50">
          Internal operations tool
          <div className="mt-1">
            {installedVersion
              ? `Version ${installedVersion}`
              : health
                ? `Version ${health.version}`
                : "Connecting…"}
          </div>
        </div>
      </aside>
      <main className="min-w-0 flex-1">
        {locked ? (
          <div className="mx-auto flex min-h-screen max-w-md items-center px-6">
            <form
              className="w-full rounded-2xl border border-line bg-card p-6 shadow-sm"
              onSubmit={(event) => {
                event.preventDefault();
                setApiKey(key);
                setUnlocked(true);
                setError("");
              }}
            >
              <h1 className="font-serif text-3xl">Access key</h1>
              <p className="mt-2 text-sm text-stone-600">
                This workspace requires the server access key. It stays in this browser and is not written into the app.
              </p>
              <input
                type="password"
                value={key}
                onChange={(event) => setKey(event.target.value)}
                className="mt-5 w-full rounded-xl border border-line bg-white px-3 py-2.5"
                placeholder="Enter access key"
                autoFocus
              />
              {error && <p className="mt-3 text-sm text-rose-700">{error}</p>}
              <button type="submit" className="mt-4 w-full rounded-xl bg-pine px-4 py-2.5 font-semibold text-white">
                Continue
              </button>
            </form>
          </div>
        ) : (
          <Outlet />
        )}
      </main>
    </div>
  );
}
