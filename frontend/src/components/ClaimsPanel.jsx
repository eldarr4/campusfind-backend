import { useEffect, useState } from "react";
import { Check, Lock, Mail, X } from "lucide-react";
import { api } from "../lib/api";
import { timeAgo } from "../lib/format";
import { useToast } from "../lib/toast";
import { Button, ErrorBox, StatusPill } from "./ui";

// The finder's view of claims on one item, with each answer beside the private detail.
export default function ClaimsPanel({ item, onChange }) {
  const toast = useToast();
  const [claims, setClaims] = useState(null);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);

  const load = () => api(`/items/${item.id}/claims`).then((r) => setClaims(r.data)).catch(setError);
  useEffect(() => { load(); }, [item.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const decide = async (claim, status) => {
    if (status === "approved" && !window.confirm(`Give the item to ${claim.claimant.name}? This marks it as returned and closes other claims.`)) return;
    setBusy(claim.id + status);
    try {
      const r = await api(`/claims/${claim.id}`, { method: "PATCH", body: { status } });
      toast(r.message);
      await load();
      onChange?.();
    } catch (err) { setError(err); } finally { setBusy(null); }
  };

  return (
    <section className="rounded-2xl bg-white p-5 ring-1 ring-line sm:p-6" aria-labelledby="claims-h">
      <h2 id="claims-h" className="text-xl font-semibold">Claims</h2>
      <p className="mt-1 text-sm text-muted">Students who say this is theirs. Compare their answer with your private detail.</p>
      <ErrorBox error={error} />
      {claims?.length === 0 && <p className="mt-4 rounded-xl bg-paper px-4 py-4 text-muted">No claims yet.</p>}
      <ul className="mt-4 flex flex-col gap-4">
        {claims?.map((c) => (
          <li key={c.id} className="rounded-xl border border-line p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-bold">{c.claimant.name}</p>
              <span className="flex items-center gap-2 text-sm text-muted">{timeAgo(c.createdAt)} <StatusPill status={c.status} /></span>
            </div>
            <p className="mt-2">{c.message}</p>
            {item.hasSecret && (
              <dl className="mt-3 grid gap-2 rounded-lg bg-paper p-3 text-sm sm:grid-cols-2">
                <div><dt className="text-muted">Their answer</dt><dd className="font-bold">{c.verificationAnswer || "No answer"}</dd></div>
                <div><dt className="flex items-center gap-1 text-muted"><Lock size={13} /> Your private detail</dt><dd className="font-bold">{c.secretDetail}</dd></div>
              </dl>
            )}
            {c.contact && (
              <p className="mt-3 flex items-center gap-2 rounded-lg bg-found-soft px-3 py-2 text-sm">
                <Mail size={15} /> Arrange the handover: <a className="font-bold underline" href={`mailto:${c.contact.email}`}>{c.contact.email}</a>
              </p>
            )}
            {c.status === "pending" && item.status === "active" && (
              <div className="mt-3 flex gap-2">
                <Button onClick={() => decide(c, "approved")} loading={busy === c.id + "approved"}><Check size={16} /> Approve</Button>
                <Button variant="danger" onClick={() => decide(c, "rejected")} loading={busy === c.id + "rejected"}><X size={16} /> Reject</Button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
