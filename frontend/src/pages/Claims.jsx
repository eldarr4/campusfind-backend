import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Mail } from "lucide-react";
import { Empty, ErrorBox, Spinner, StatusPill } from "../components/ui";
import { api } from "../lib/api";
import { timeAgo } from "../lib/format";

export default function Claims() {
  const [role, setRole] = useState("received");
  const [claims, setClaims] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setClaims(null);
    api("/claims", { query: { role } }).then((r) => setClaims(r.data)).catch(setError);
  }, [role]);

  return (
    <div className="max-w-3xl">
      <h1 className="text-4xl font-semibold">Claims</h1>
      <div className="mt-6 flex gap-1" role="tablist">
        {[["received", "On items I found"], ["sent", "Claims I made"]].map(([v, label]) => (
          <button key={v} role="tab" aria-selected={role === v} onClick={() => setRole(v)}
            className={`rounded-full px-4 py-1.5 font-bold ${role === v ? "bg-ink text-white" : "hover:bg-ink/5"}`}>{label}</button>
        ))}
      </div>
      <div className="mt-6">
        <ErrorBox error={error} />
        {!claims && !error && <Spinner />}
        {claims?.length === 0 && (
          <Empty title="No claims here">
            {role === "received" ? "When someone claims an item you found, you'll review it here." : "Found your item in the listings? Open it and send a claim."}
          </Empty>
        )}
        <ul className="flex flex-col gap-3">
          {claims?.map((c) => (
            <li key={c.id}>
              <Link to={`/items/${c.item.id}`} className="flex gap-4 rounded-2xl bg-white p-4 ring-1 ring-line hover:ring-ink">
                <span className={`w-2 shrink-0 rounded-full ${c.item.type === "lost" ? "bg-lost" : "bg-found"}`} aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-display text-lg font-semibold">{c.item.title}</p>
                    <StatusPill status={c.status} />
                  </div>
                  <p className="text-sm text-muted">
                    {role === "received" ? `${c.claimant.name} claimed it` : `Found by ${c.item.owner.name}`}, {timeAgo(c.createdAt)}
                  </p>
                  <p className="mt-2 line-clamp-2">{c.message}</p>
                  {c.contact && (
                    <p className="mt-2 inline-flex items-center gap-2 rounded-lg bg-found-soft px-3 py-1.5 text-sm">
                      <Mail size={14} /> {c.contact.name}: <b>{c.contact.email}</b>
                    </p>
                  )}
                  {role === "received" && c.status === "pending" && <p className="mt-2 text-sm font-bold">Open to approve or reject</p>}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
