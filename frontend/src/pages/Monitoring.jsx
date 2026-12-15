import { useCallback, useEffect, useState } from "react";
import { BellRing, Bug, Play } from "lucide-react";
import { Button, ErrorBox, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { timeAgo } from "../lib/format";
import { useToast } from "../lib/toast";

function Stat({ label, value, warn }) {
  return (
    <div className={`rounded-2xl p-4 ring-1 ${warn ? "bg-danger/5 ring-danger/40" : "bg-white ring-line"}`}>
      <p className="text-sm text-muted">{label}</p>
      <p className={`mt-1 font-display text-3xl font-semibold ${warn ? "text-danger" : ""}`}>{value}</p>
    </div>
  );
}

function Timeline({ points }) {
  const max = Math.max(1, ...points.map((p) => p.requests));
  return (
    <figure className="rounded-2xl bg-white p-5 ring-1 ring-line">
      <figcaption className="flex items-center justify-between gap-2">
        <span className="font-display text-lg font-semibold">Requests per minute</span>
        <span className="flex items-center gap-3 text-sm text-muted">
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-sm bg-ink" />OK</span>
          <span className="inline-flex items-center gap-1"><i className="h-2.5 w-2.5 rounded-sm bg-danger" />Server errors</span>
        </span>
      </figcaption>
      <div className="mt-4 flex h-36 items-end gap-1.5" role="img" aria-label="Requests and server errors over the last 15 minutes">
        {points.map((p) => (
          <div key={p.minutesAgo} className="flex h-full flex-1 flex-col justify-end" title={`${p.minutesAgo} min ago: ${p.requests} requests, ${p.errors} errors, avg ${p.avgMs} ms`}>
            <div className="rounded-t-sm bg-danger" style={{ height: `${(p.errors / max) * 100}%` }} />
            <div className={`bg-ink ${p.errors ? "" : "rounded-t-sm"}`} style={{ height: `${((p.requests - p.errors) / max) * 100}%`, minHeight: p.requests ? 2 : 0 }} />
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between text-xs text-muted"><span>15 min ago</span><span>now</span></div>
    </figure>
  );
}

export default function Monitoring() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);

  const load = useCallback(() => api("/admin/metrics").then((r) => setData(r.data)).catch(setError), []);
  useEffect(() => {
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, [load]);

  const act = async (key, path, label) => {
    setBusy(key);
    try {
      const r = await api(path, { method: "POST" });
      toast(r.message);
    } catch (err) {
      toast(label || err.message, err.status === 500 ? "ok" : "error");
    } finally { setBusy(null); load(); }
  };

  if (error) return <ErrorBox error={error} />;
  if (!data) return <Spinner />;
  const m5 = data.last5Minutes;
  const ai = data.ai10Minutes;

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-semibold">Monitoring</h1>
          <p className="mt-2 text-muted">
            Database {data.lastDatabaseOk === false ? "unreachable" : "up"}, AI via {data.ai === "gemini" ? "Gemini" : "offline helper"},
            Telegram {data.telegram ? "connected" : "not configured"}. Refreshes every 10 seconds.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => act("run", "/admin/monitor/run")} loading={busy === "run"}><Play size={16} /> Run checks now</Button>
          <Button variant="secondary" onClick={() => act("test", "/admin/alerts/test")} loading={busy === "test"}><BellRing size={16} /> Send test alert</Button>
          <Button variant="danger" onClick={() => act("err", "/admin/simulate-error", "Simulated a server error. Five in five minutes trigger an alert.")} loading={busy === "err"}>
            <Bug size={16} /> Simulate error
          </Button>
        </div>
      </div>

      <div className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Requests, last 5 min" value={m5.requests} />
        <Stat label="Server errors, last 5 min" value={m5.serverErrors} warn={m5.serverErrors >= 5} />
        <Stat label="Avg response time" value={`${m5.avgResponseMs} ms`} warn={m5.avgResponseMs > 5000} />
        <Stat label="AI failures, last 10 min" value={`${ai.failures} / ${ai.calls}`} warn={ai.calls >= 5 && ai.failures / ai.calls > 0.2} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="flex flex-col gap-6">
          <Timeline points={data.timeline} />
          <section className="rounded-2xl bg-white p-5 ring-1 ring-line">
            <h2 className="text-lg font-semibold">Alert rules</h2>
            <ul className="mt-3 grid gap-2 text-sm sm:grid-cols-2">
              {Object.entries({ "Server errors": data.rules.serverErrors, "AI failures": data.rules.aiFailures,
                "AI rate limit": data.rules.aiRateLimit, "Slow responses": data.rules.slow, "Database": data.rules.database,
                "Backend down": "3 failed health checks in a row (watchdog)" }).map(([k, v]) => (
                <li key={k} className="rounded-lg bg-paper px-3 py-2"><b>{k}</b><br /><span className="text-muted">{v}</span></li>
              ))}
            </ul>
          </section>
          <section className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {Object.entries({ Users: data.counts.users, "Open posts": data.counts.activeItems, Returned: data.counts.resolvedItems,
              "Pending claims": data.counts.pendingClaims, Matches: data.counts.matches }).map(([k, v]) => (
              <div key={k} className="rounded-xl bg-white px-3 py-2 ring-1 ring-line"><p className="text-xs text-muted">{k}</p><p className="font-display text-xl font-semibold">{v}</p></div>
            ))}
          </section>
        </div>
        <section className="rounded-2xl bg-white p-5 ring-1 ring-line" aria-labelledby="alerts-h">
          <h2 id="alerts-h" className="text-lg font-semibold">Recent alerts</h2>
          {data.alerts.length === 0 ? <p className="mt-3 text-muted">No alerts. Everything has been quiet.</p> : (
            <ul className="mt-3 flex flex-col divide-y divide-line">
              {data.alerts.map((a) => (
                <li key={a.id} className="py-3">
                  <div className="flex items-center justify-between gap-2 text-sm">
                    <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${a.level === "ALERT" ? "bg-danger text-white" : a.level === "WARNING" ? "bg-lost" : "bg-line"}`}>{a.level}</span>
                    <span className="text-muted">{timeAgo(a.createdAt)} {a.delivered ? "· sent to Telegram" : "· logged only"}</span>
                  </div>
                  <p className="mt-1.5">{a.message}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
