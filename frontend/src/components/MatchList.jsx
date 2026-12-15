import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, Sparkles } from "lucide-react";
import { api } from "../lib/api";
import { relativeDay } from "../lib/format";
import { Button, ErrorBox } from "./ui";

function ScoreMeter({ score }) {
  const label = score >= 75 ? "Strong match" : score >= 55 ? "Possible match" : "Weak match";
  return (
    <div className="flex items-center gap-2" title={`${score} out of 100`}>
      <div className="h-2 w-20 overflow-hidden rounded-full bg-line" role="meter" aria-valuenow={score} aria-valuemin={0} aria-valuemax={100} aria-label="Match score">
        <div className="h-full rounded-full bg-ink" style={{ width: `${score}%` }} />
      </div>
      <span className="text-sm font-bold">{score}</span>
      <span className="text-sm text-muted">{label}</span>
    </div>
  );
}

export default function MatchList({ item, justPosted }) {
  const [matches, setMatches] = useState(null);
  const [aiEnabled, setAiEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    const load = () => api(`/items/${item.id}/matches`).then((r) => {
      if (!cancelled) { setMatches(r.data); setAiEnabled(r.meta.aiEnabled); }
      return r.data;
    }).catch(setError);
    // Matching runs in the background after posting, so look again shortly after.
    load().then((data) => { if (justPosted && data && data.length === 0) setTimeout(load, 2500); });
    return () => { cancelled = true; };
  }, [item.id, justPosted]);

  const refresh = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await api(`/items/${item.id}/matches/refresh`, { method: "POST" });
      setMatches(r.data);
    } catch (err) { setError(err); } finally { setBusy(false); }
  };

  const other = item.type === "lost" ? "found" : "lost";
  return (
    <section className="rounded-2xl bg-white p-5 ring-1 ring-line sm:p-6" aria-labelledby="matches-h">
      <div className="flex items-center justify-between gap-3">
        <h2 id="matches-h" className="flex items-center gap-2 text-xl font-semibold"><Sparkles size={19} /> Possible matches</h2>
        <Button variant="ghost" onClick={refresh} loading={busy} className="text-sm" disabled={item.status !== "active"}>
          {!busy && <RefreshCw size={15} />} Check again
        </Button>
      </div>
      <p className="mt-1 text-sm text-muted">
        {other === "found" ? "Found items" : "Lost items"} that look like yours, scored by {aiEnabled ? "Gemini" : "our matching helper"}.
      </p>
      <ErrorBox error={error} />
      {matches === null ? <p className="py-6 text-muted">Looking…</p>
        : matches.length === 0 ? (
          <p className="mt-4 rounded-xl bg-paper px-4 py-4 text-muted">
            No likely matches yet. When someone posts a {other} item like this, it shows up here.
          </p>
        ) : (
          <ul className="mt-4 flex flex-col divide-y divide-line">
            {matches.map((m) => (
              <li key={m.id} className="py-4 first:pt-0 last:pb-0">
                <div className="flex items-start gap-3">
                  <span className={`mt-1 h-8 w-2 shrink-0 rounded-full ${m.item.type === "lost" ? "bg-lost" : "bg-found"}`} aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <Link to={`/items/${m.item.id}`} className="font-display text-lg font-semibold hover:underline">{m.item.title}</Link>
                    <p className="text-sm text-muted">{m.item.location.name} · {m.item.type} {relativeDay(m.item.date)} · by {m.item.owner.name}</p>
                    <div className="mt-2"><ScoreMeter score={m.score} /></div>
                    <p className="mt-1.5 text-[0.95rem]">{m.reason}</p>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
    </section>
  );
}
