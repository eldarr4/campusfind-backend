import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Lock, Mail, Pencil, Trash2 } from "lucide-react";
import ClaimsPanel from "../components/ClaimsPanel";
import ItemTag from "../components/ItemTag";
import MatchList from "../components/MatchList";
import { Button, Empty, ErrorBox, Field, Spinner, StatusPill } from "../components/ui";
import { api, assetUrl } from "../lib/api";
import { timeAgo } from "../lib/format";
import { useToast } from "../lib/toast";

function ClaimForm({ item, onDone }) {
  const [message, setMessage] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const fields = error?.fieldErrors?.() || {};

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api(`/items/${item.id}/claims`, { method: "POST",
        body: { message, ...(item.hasSecret ? { verificationAnswer: answer } : {}) } });
      toast(r.message);
      onDone();
    } catch (err) { setError(err); } finally { setBusy(false); }
  };

  return (
    <form onSubmit={submit} className="rounded-2xl bg-white p-5 ring-1 ring-line sm:p-6" noValidate>
      <h2 className="text-xl font-semibold">Is this yours?</h2>
      <p className="mt-1 text-sm text-muted">Send a claim to {item.owner.name}. If they approve it, you both get each other's email to arrange the handover.</p>
      <div className="mt-5 flex flex-col gap-4">
        <Field label="Tell the finder why it's yours" id="message" error={fields.message} hint="When and where you lost it, and anything that identifies it.">
          <textarea id="message" rows={3} className="field" value={message} onChange={(e) => setMessage(e.target.value)} aria-invalid={!!fields.message} maxLength={1000} />
        </Field>
        {item.hasSecret && (
          <Field label={<span className="inline-flex items-center gap-1.5"><Lock size={14} /> {item.verificationPrompt}</span>} id="answer"
            error={fields.verificationAnswer} hint="The finder kept this detail private. Only they will see your answer.">
            <input id="answer" className="field" value={answer} onChange={(e) => setAnswer(e.target.value)} aria-invalid={!!fields.verificationAnswer} maxLength={300} />
          </Field>
        )}
        {error && !Object.keys(fields).length && <ErrorBox error={error} />}
        <Button type="submit" loading={busy} className="self-start">Send claim</Button>
      </div>
    </form>
  );
}

function MyClaimStatus({ item, onChange }) {
  const [claim, setClaim] = useState(null);
  const toast = useToast();
  useEffect(() => {
    api(`/items/${item.id}/claims`).then((r) => setClaim(r.data[0] || null));
  }, [item.id, item.myClaim?.status]);
  if (!claim) return null;
  const withdraw = async () => {
    const r = await api(`/claims/${claim.id}`, { method: "PATCH", body: { status: "withdrawn" } });
    toast(r.message);
    onChange();
  };
  const text = {
    pending: `${item.owner.name} hasn't decided yet. You'll see the answer here and on your Claims page.`,
    approved: "The finder approved your claim. Get in touch to pick it up.",
    rejected: "The finder didn't approve this claim.",
    withdrawn: "You withdrew this claim.",
  }[claim.status];
  return (
    <section className="rounded-2xl bg-white p-5 ring-1 ring-line sm:p-6">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">Your claim</h2>
        <StatusPill status={claim.status} />
      </div>
      <p className="mt-2 text-muted">{text}</p>
      {claim.contact && (
        <p className="mt-4 flex items-center gap-2 rounded-lg bg-found-soft px-3 py-2">
          <Mail size={16} /> {claim.contact.name}: <a className="font-bold underline" href={`mailto:${claim.contact.email}`}>{claim.contact.email}</a>
        </p>
      )}
      {claim.status === "pending" && <Button variant="secondary" className="mt-4" onClick={withdraw}>Withdraw claim</Button>}
    </section>
  );
}

export default function ItemPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const [item, setItem] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);

  const load = useCallback(() => api(`/items/${id}`).then((r) => setItem(r.data)).catch(setError), [id]);
  useEffect(() => { setItem(null); setError(null); load(); }, [load]);

  if (error?.status === 404) {
    return <Empty title="This post isn't available" action={<Link to="/" className="font-bold underline">Back to browsing</Link>}>
      It may have been returned to its owner or deleted.</Empty>;
  }
  if (error) return <ErrorBox error={error} />;
  if (!item) return <Spinner />;

  const mine = item.isMine;
  const justPosted = Date.now() - new Date(item.createdAt).getTime() < 60000;

  const resolve = async () => {
    if (!window.confirm("Mark this item as returned? It will leave the public listings.")) return;
    setBusy("resolve");
    try { const r = await api(`/items/${item.id}/resolve`, { method: "POST" }); toast(r.message); setItem(r.data); load(); }
    catch (err) { toast(err.message, "error"); } finally { setBusy(null); }
  };
  const remove = async () => {
    if (!window.confirm("Delete this post for good? Claims and matches on it are deleted too.")) return;
    setBusy("delete");
    try { await api(`/items/${item.id}`, { method: "DELETE" }); toast("Post deleted."); navigate("/mine"); }
    catch (err) { toast(err.message, "error"); setBusy(null); }
  };

  return (
    <div>
      <button onClick={() => (location.key !== "default" ? navigate(-1) : navigate("/"))}
        className="mb-6 inline-flex items-center gap-1 text-sm font-bold text-muted hover:text-ink">
        <ArrowLeft size={16} /> Back
      </button>
      <div className="grid gap-8 lg:grid-cols-[1.15fr_1fr]">
        <div className="flex flex-col gap-5">
          <div className="tag-swing"><ItemTag item={item} size="lg" /></div>
          {item.photoUrl && <img src={assetUrl(item.photoUrl)} alt={item.title} className="max-h-[420px] w-full rounded-2xl object-cover ring-1 ring-line" />}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted">
            <span>Posted by <b className="text-ink">{mine ? "you" : item.owner.name}</b> {timeAgo(item.createdAt)}</span>
            {item.status === "resolved" && <StatusPill status="resolved">Returned {timeAgo(item.resolvedAt)}</StatusPill>}
          </div>
          {mine && item.secretDetail && (
            <p className="flex items-start gap-2 rounded-xl bg-white px-4 py-3 text-sm ring-1 ring-line">
              <Lock size={16} className="mt-0.5 shrink-0" />
              <span>Only you can see this: <b>{item.secretDetail}</b>. Claimants are asked “{item.verificationPrompt}”</span>
            </p>
          )}
          {mine && (
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => navigate(`/items/${item.id}/edit`)}><Pencil size={16} /> Edit</Button>
              {item.status === "active" && (
                <Button variant="secondary" onClick={resolve} loading={busy === "resolve"}><CheckCircle2 size={16} /> Mark as returned</Button>
              )}
              <Button variant="danger" onClick={remove} loading={busy === "delete"}><Trash2 size={16} /> Delete</Button>
            </div>
          )}
        </div>

        <div className="flex flex-col gap-5">
          {mine && item.type === "found" && <ClaimsPanel item={item} onChange={load} />}
          {mine && <MatchList item={item} justPosted={justPosted} />}
          {!mine && item.type === "found" && item.myClaim && <MyClaimStatus item={item} onChange={load} />}
          {!mine && item.type === "found" && item.status === "active" && (!item.myClaim || ["rejected", "withdrawn"].includes(item.myClaim.status)) && (
            <ClaimForm item={item} onDone={load} />
          )}
          {!mine && item.type === "lost" && (
            <section className="rounded-2xl bg-white p-5 ring-1 ring-line sm:p-6">
              <h2 className="text-xl font-semibold">Did you find this?</h2>
              <p className="mt-2 text-muted">
                Post it as a found item. {item.owner.name} will see it in their matches and can claim it from you.
              </p>
              <Link to="/post" className="mt-4 inline-flex rounded-full bg-ink px-4 py-2 font-bold text-white hover:bg-ink/90">Post a found item</Link>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
