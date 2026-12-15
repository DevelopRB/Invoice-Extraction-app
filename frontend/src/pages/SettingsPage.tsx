import { useEffect, useState, type FormEvent } from "react";
import { apiKey, getSettings, saveSettings, setApiKey } from "../api";
import type { AppSettings } from "../types";

function lines(value: string) {
  return value.split(/\n|,/).map((item) => item.trim()).filter(Boolean);
}

export function SettingsPage() {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [key, setKey] = useState(apiKey());
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    getSettings().then(setSettings).catch((reason: Error) => setError(reason.message));
  }, []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!settings) return;
    setApiKey(key);
    try {
      const saved = await saveSettings({
        day_first: settings.day_first,
        ocr_enabled: settings.ocr_enabled,
        extra_order_total_labels: settings.extra_order_total_labels,
        extra_ship_date_labels: settings.extra_ship_date_labels,
        extra_purchase_date_labels: settings.extra_purchase_date_labels,
        extra_website_labels: settings.extra_website_labels,
      });
      setSettings(saved);
      setMessage("Settings saved.");
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save settings.");
    }
  }

  return (
    <div className="px-8 py-7">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Workspace</p>
      <h1 className="mt-1 font-serif text-4xl">Settings</h1>
      <p className="mt-2 max-w-2xl text-sm text-stone-600">
        Extraction uses labels rather than a fixed invoice template. Add phrases here when a new supplier words a total or a date differently.
      </p>
      {message && <p className="mt-4 rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-900">{message}</p>}
      {error && <p className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}
      <form onSubmit={onSubmit} className="mt-6 grid max-w-3xl gap-5">
        <section className="rounded-2xl border border-line bg-card p-5">
          <h2 className="font-semibold">Access</h2>
          <p className="mt-1 text-sm text-stone-600">
            {settings?.auth_required
              ? "The API requires an access key. Store it in this browser only."
              : "The API is open while it is bound to this computer. Set API_KEY in the backend environment before exposing it."}
          </p>
          <input
            type="password"
            value={key}
            onChange={(event) => setKey(event.target.value)}
            placeholder="Access key"
            className="mt-3 w-full rounded-xl border border-line px-3 py-2.5"
          />
        </section>
        <section className="rounded-2xl border border-line bg-card p-5">
          <h2 className="font-semibold">Reading PDFs</h2>
          <p className="mt-1 text-sm text-stone-600">
            Uploads are limited to {settings?.max_upload_mb ?? 25} MB and {settings?.max_files ?? 40} files.
            Tesseract OCR is {settings?.ocr_available ? "available" : "not installed"}.
          </p>
          <label className="mt-4 flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              checked={settings?.ocr_enabled ?? true}
              onChange={(event) => setSettings((current) => current && { ...current, ocr_enabled: event.target.checked })}
            />
            Use OCR when a PDF has no text layer
          </label>
          <label className="mt-3 flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              checked={settings?.day_first ?? true}
              onChange={(event) => setSettings((current) => current && { ...current, day_first: event.target.checked })}
            />
            Read numeric dates as day/month/year
          </label>
        </section>
        <LabelField
          title="Extra order-total labels"
          help="Purchase price is taken only from these totals, never from item total or subtotal."
          value={(settings?.extra_order_total_labels ?? []).join("\n")}
          onChange={(value) => setSettings((current) => current && { ...current, extra_order_total_labels: lines(value) })}
        />
        <LabelField
          title="Extra purchase-date labels"
          value={(settings?.extra_purchase_date_labels ?? []).join("\n")}
          onChange={(value) => setSettings((current) => current && { ...current, extra_purchase_date_labels: lines(value) })}
        />
        <LabelField
          title="Extra ship-date labels"
          help='“Scheduled to dispatch by” is already recognised.'
          value={(settings?.extra_ship_date_labels ?? []).join("\n")}
          onChange={(value) => setSettings((current) => current && { ...current, extra_ship_date_labels: lines(value) })}
        />
        <LabelField
          title="Extra website labels"
          value={(settings?.extra_website_labels ?? []).join("\n")}
          onChange={(value) => setSettings((current) => current && { ...current, extra_website_labels: lines(value) })}
        />
        <button type="submit" className="w-fit rounded-xl bg-pine px-4 py-2.5 font-semibold text-white">Save settings</button>
      </form>
    </div>
  );
}

function LabelField({
  title,
  help,
  value,
  onChange,
}: {
  title: string;
  help?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <section className="rounded-2xl border border-line bg-card p-5">
      <h2 className="font-semibold">{title}</h2>
      {help && <p className="mt-1 text-sm text-stone-600">{help}</p>}
      <textarea value={value} onChange={(event) => onChange(event.target.value)} rows={4} className="mt-3 w-full rounded-xl border border-line px-3 py-2.5" placeholder="One phrase per line" />
    </section>
  );
}
