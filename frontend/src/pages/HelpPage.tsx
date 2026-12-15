import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getHealth } from "../api";

interface DeskInfo {
  version: string;
  packaged: boolean;
  logDirectory: string;
}

interface UpdateCheck {
  status: string;
  version: string;
  message: string;
}

export function HelpPage() {
  const [desk, setDesk] = useState<DeskInfo | null>(null);
  const [apiVersion, setApiVersion] = useState("");
  const [message, setMessage] = useState("");
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    getHealth()
      .then((health) => setApiVersion(health.version))
      .catch(() => setApiVersion(""));
    window.invoiceDesk
      ?.getInfo()
      .then(setDesk)
      .catch(() => setDesk(null));
  }, []);

  const installed = desk?.version || apiVersion;

  async function checkForUpdates() {
    if (!window.invoiceDesk) {
      setMessage("Update checks are available in the installed desktop app. This browser copy does not contact GitHub.");
      return;
    }
    setChecking(true);
    setMessage("");
    try {
      const result: UpdateCheck = await window.invoiceDesk.checkForUpdates();
      setMessage(result.message);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not check for updates.");
    } finally {
      setChecking(false);
    }
  }

  async function openLogs() {
    if (!window.invoiceDesk) {
      setMessage("Logs are written when the desktop app is running.");
      return;
    }
    const result = await window.invoiceDesk.openLogs();
    if (!result.ok) setMessage(result.message || "Could not open the log folder.");
  }

  return (
    <div className="px-8 py-7">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Support</p>
      <h1 className="mt-1 font-serif text-4xl">Help</h1>
      <p className="mt-2 max-w-2xl text-sm text-stone-600">
        This computer is running the installed copy below. Check for a newer version when one does not appear on its own.
        New to the desk? Open <Link to="/how-to" className="font-semibold text-pine">How to</Link>.
      </p>

      <section className="mt-6 max-w-3xl rounded-2xl border border-line bg-card p-5">
        <h2 className="font-semibold">Installed version</h2>
        <p className="mt-2 font-serif text-3xl">{installed ? `Version ${installed}` : "Connecting…"}</p>
        <p className="mt-2 text-sm text-stone-600">
          {desk?.packaged
            ? "This is the version installed on this computer."
            : "The desktop installer shows the version published with that release."}
        </p>
        <button
          type="button"
          onClick={checkForUpdates}
          disabled={checking}
          className="mt-4 rounded-xl bg-pine px-4 py-2.5 font-semibold text-white disabled:opacity-60"
        >
          {checking ? "Checking…" : "Check for updates"}
        </button>
        {message && <p className="mt-4 text-sm text-stone-700">{message}</p>}
      </section>

      <section className="mt-5 max-w-3xl rounded-2xl border border-line bg-card p-5">
        <h2 className="font-semibold">If the app closes or stops</h2>
        <p className="mt-2 text-sm text-stone-600">
          Crash details are saved on this computer in <span className="font-medium">app.log</span>,{" "}
          <span className="font-medium">crash.log</span>, <span className="font-medium">backend.log</span>, and{" "}
          <span className="font-medium">backend-crash.log</span>. Those files record the error and the service output.
          They do not include invoice amounts or buyer details.
        </p>
        <button
          type="button"
          onClick={openLogs}
          className="mt-4 rounded-xl border border-line bg-white px-4 py-2.5 font-semibold"
        >
          Open log folder
        </button>
      </section>
    </div>
  );
}
