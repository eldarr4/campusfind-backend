import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ImagePlus, Lock, Sparkles } from "lucide-react";
import { Button, ErrorBox, Field, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY_LABELS, todayISO } from "../lib/format";
import { useMeta } from "../lib/meta";
import { useToast } from "../lib/toast";

const EMPTY = { type: "lost", title: "", description: "", category: "", locationId: "", locationDetail: "",
  date: todayISO(), secretDetail: "", verificationPrompt: "" };

export default function PostItem({ edit }) {
  const { id } = useParams();
  const meta = useMeta();
  const navigate = useNavigate();
  const toast = useToast();
  const [step, setStep] = useState(edit ? "form" : "describe");
  const [rough, setRough] = useState("");
  const [form, setForm] = useState(EMPTY);
  const [status, setStatus] = useState("active");
  const [photo, setPhoto] = useState(null);
  const [aiNote, setAiNote] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(!!edit);

  useEffect(() => {
    if (!edit) return;
    api(`/items/${id}`).then(({ data }) => {
      setForm({ type: data.type, title: data.title, description: data.description, category: data.category,
        locationId: String(data.location.id), locationDetail: data.locationDetail || "", date: data.date,
        secretDetail: data.secretDetail || "", verificationPrompt: data.hasSecret ? data.verificationPrompt : "" });
      setStatus(data.status);
    }).catch(setError).finally(() => setLoading(false));
  }, [edit, id]);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const fields = error?.fieldErrors?.() || {};

  async function tidy() {
    setBusy(true);
    setError(null);
    try {
      const { data } = await api("/ai/cleanup", { method: "POST", body: { text: rough, type: form.type } });
      setForm({ ...form, title: data.title, description: data.description, category: data.category,
        locationId: data.location ? String(data.location.id) : form.locationId, date: data.date || form.date });
      setAiNote(data.source === "gemini"
        ? "Gemini filled in the form from your note. Check every field before you post."
        : "We filled in the form from your note (the AI service is offline, so this is a simpler guess). Check every field.");
      setStep("form");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const body = {
      type: form.type, title: form.title, description: form.description, category: form.category || undefined,
      locationId: form.locationId ? Number(form.locationId) : undefined, date: form.date,
      locationDetail: form.locationDetail || undefined,
    };
    if (form.type === "found" && form.secretDetail.trim()) {
      body.secretDetail = form.secretDetail;
      if (form.verificationPrompt.trim()) body.verificationPrompt = form.verificationPrompt;
    }
    if (edit) body.status = status === "resolved" ? "active" : status;
    try {
      const { data } = edit
        ? await api(`/items/${id}`, { method: "PUT", body })
        : await api("/items", { method: "POST", body });
      if (photo) {
        const fd = new FormData();
        fd.append("file", photo);
        await api(`/items/${data.id}/photo`, { method: "POST", form: fd }).catch((err) =>
          toast(`Saved, but the photo was not uploaded: ${err.message}`, "error"));
      }
      toast(edit ? "Changes saved." : "Posted. We're checking for matches now.");
      navigate(`/items/${data.id}`);
    } catch (err) {
      setError(err);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <Spinner />;

  const typeToggle = (
    <div className="grid max-w-sm grid-cols-2 gap-1 rounded-full bg-white p-1 ring-1 ring-line" role="radiogroup" aria-label="Lost or found">
      {[["lost", "I lost something"], ["found", "I found something"]].map(([v, label]) => (
        <button type="button" key={v} role="radio" aria-checked={form.type === v} onClick={() => setForm({ ...form, type: v })}
          className={`rounded-full py-2 text-sm font-bold ${form.type === v ? (v === "lost" ? "bg-lost" : "bg-found") : "hover:bg-ink/5"}`}>
          {label}
        </button>
      ))}
    </div>
  );

  if (step === "describe") {
    return (
      <div className="mx-auto max-w-2xl">
        <h1 className="text-4xl font-semibold">Post an item</h1>
        <p className="mt-2 text-lg text-muted">Write it the way you'd text a friend. We'll turn it into a clear post for you to check.</p>
        <div className="mt-8 flex flex-col gap-5">
          {typeToggle}
          <label htmlFor="rough" className="sr-only">Describe the item</label>
          <textarea id="rough" rows={5} className="field text-lg leading-relaxed" value={rough} onChange={(e) => setRough(e.target.value)}
            placeholder={form.type === "lost"
              ? "e.g. lost my black jbl earbuds at the cafeteria yesterday around lunch, the case has a small crack"
              : "e.g. found a blue water bottle with a uni sticker near the bleachers in the sports hall"} />
          <ErrorBox error={error} />
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={tidy} loading={busy} disabled={rough.trim().length < 5}>
              <Sparkles size={17} /> Turn into a post
            </Button>
            <Button variant="ghost" onClick={() => setStep("form")}>Fill in the form myself</Button>
          </div>
          <p className="text-sm text-muted">
            {meta.aiEnabled ? "Uses Google Gemini. Nothing is posted until you confirm." : "Nothing is posted until you confirm."}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      {!edit && (
        <button onClick={() => setStep("describe")} className="mb-4 inline-flex items-center gap-1 text-sm font-bold text-muted hover:text-ink">
          <ArrowLeft size={16} /> Back to your note
        </button>
      )}
      <h1 className="text-4xl font-semibold">{edit ? "Edit your post" : "Check your post"}</h1>
      {edit && status === "resolved" && (
        <p className="mt-4 rounded-xl bg-lost-soft px-4 py-3 text-sm">This item is marked as returned. Saving your changes puts it back in the listings.</p>
      )}
      {aiNote && <p className="mt-4 flex gap-2 rounded-xl bg-white px-4 py-3 text-sm ring-1 ring-line"><Sparkles size={17} className="shrink-0" />{aiNote}</p>}
      <form onSubmit={submit} className="mt-8 flex flex-col gap-5" noValidate>
        {typeToggle}
        {error && !Object.keys(fields).length && <ErrorBox error={error} />}
        <Field label="Title" id="title" error={fields.title} hint="What is it? Include color or brand.">
          <input id="title" className="field" value={form.title} onChange={set("title")} maxLength={100} aria-invalid={!!fields.title} />
        </Field>
        <Field label="Description" id="description" error={fields.description} hint="Details that help someone recognize it.">
          <textarea id="description" rows={4} className="field" value={form.description} onChange={set("description")} maxLength={1000} />
        </Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Category" id="category" error={fields.category}>
            <select id="category" className="field" value={form.category} onChange={set("category")} aria-invalid={!!fields.category}>
              <option value="">Choose a category</option>
              {meta.categories.map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
            </select>
          </Field>
          <Field label={form.type === "lost" ? "Date you lost it" : "Date you found it"} id="date" error={fields.date}>
            <input id="date" type="date" className="field" value={form.date} max={todayISO()} onChange={set("date")} aria-invalid={!!fields.date} />
          </Field>
          <Field label="Where" id="locationId" error={fields.locationId}>
            <select id="locationId" className="field" value={form.locationId} onChange={set("locationId")} aria-invalid={!!fields.locationId}>
              <option value="">Choose a place</option>
              {meta.locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
            </select>
          </Field>
          <Field label="Exact spot (optional)" id="locationDetail" error={fields.locationDetail}>
            <input id="locationDetail" className="field" value={form.locationDetail} onChange={set("locationDetail")} placeholder="e.g. 2nd floor, by the printers" maxLength={120} />
          </Field>
        </div>

        {form.type === "found" && (
          <fieldset className="rounded-2xl bg-found-soft p-5">
            <legend className="sr-only">Private verification detail</legend>
            <p className="flex items-center gap-2 font-display text-lg font-semibold"><Lock size={18} /> Keep one detail private</p>
            <p className="mt-1 text-sm text-ink/80">
              Leave something out of the description, like a sticker or engraving. Anyone who claims the item has to describe it, and only you see their answer.
            </p>
            <div className="mt-4 flex flex-col gap-4">
              <Field label="The private detail" id="secretDetail" error={fields.secretDetail}>
                <input id="secretDetail" className="field" value={form.secretDetail} onChange={set("secretDetail")} placeholder="e.g. a cat sticker on the back" maxLength={200} />
              </Field>
              <Field label="Question for the owner" id="verificationPrompt" error={fields.verificationPrompt}>
                <input id="verificationPrompt" className="field" value={form.verificationPrompt} onChange={set("verificationPrompt")} placeholder="e.g. What is on the back of the card?" maxLength={200} disabled={!form.secretDetail.trim()} />
              </Field>
            </div>
          </fieldset>
        )}

        <Field label="Photo (optional)" id="photo" hint="JPEG, PNG or WebP, up to 5 MB.">
          <label htmlFor="photo" className="flex cursor-pointer items-center gap-3 rounded-xl border-[1.5px] border-dashed border-line bg-white px-4 py-3 hover:border-ink">
            <ImagePlus size={20} /> <span>{photo ? photo.name : edit ? "Replace the photo" : "Add a photo"}</span>
            <input id="photo" type="file" accept="image/jpeg,image/png,image/webp,image/gif" className="sr-only" onChange={(e) => setPhoto(e.target.files[0] || null)} />
          </label>
        </Field>

        <div className="flex gap-3 pt-2">
          <Button type="submit" loading={busy} className="px-6 py-2.5">{edit ? "Save changes" : "Post item"}</Button>
          <Button type="button" variant="ghost" onClick={() => navigate(-1)}>Cancel</Button>
        </div>
      </form>
    </div>
  );
}
