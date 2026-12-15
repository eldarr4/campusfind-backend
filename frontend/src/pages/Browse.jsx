import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Search, SlidersHorizontal, X } from "lucide-react";
import ItemTag from "../components/ItemTag";
import { Button, Empty, ErrorBox, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { CATEGORY_LABELS } from "../lib/format";
import { useMeta } from "../lib/meta";

const FILTER_KEYS = ["type", "category", "locationId", "dateFrom", "dateTo"];

export default function Browse() {
  const meta = useMeta();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState(params.get("search") || "");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [showFilters, setShowFilters] = useState(false);
  const page = Number(params.get("page") || 1);

  useEffect(() => {
    setError(null);
    const query = Object.fromEntries(params.entries());
    api("/items", { query: { perPage: 12, ...query } })
      .then(setResult)
      .catch(setError);
  }, [params]);

  // Debounced search box
  useEffect(() => {
    const t = setTimeout(() => {
      if ((params.get("search") || "") !== search) update({ search });
    }, 350);
    return () => clearTimeout(t);
  }, [search]); // eslint-disable-line react-hooks/exhaustive-deps

  function update(changes) {
    const next = new URLSearchParams(params);
    Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    if (!("page" in changes)) next.delete("page");
    setParams(next, { replace: true });
  }

  const active = FILTER_KEYS.filter((k) => params.get(k));
  const total = result?.meta.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / 12));

  const filters = (
    <div className="flex flex-col gap-6">
      <fieldset>
        <legend className="mb-2 text-sm font-bold">Show</legend>
        <div className="grid grid-cols-3 gap-1 rounded-full bg-white p-1 ring-1 ring-line">
          {[["", "All"], ["lost", "Lost"], ["found", "Found"]].map(([v, label]) => (
            <button key={label} onClick={() => update({ type: v })} aria-pressed={(params.get("type") || "") === v}
              className={`rounded-full py-1.5 text-sm font-bold ${(params.get("type") || "") === v
                ? v === "lost" ? "bg-lost" : v === "found" ? "bg-found" : "bg-ink text-white" : "hover:bg-ink/5"}`}>
              {label}
            </button>
          ))}
        </div>
      </fieldset>
      <label className="flex flex-col gap-1.5 text-sm font-bold">Category
        <select className="field font-normal" value={params.get("category") || ""} onChange={(e) => update({ category: e.target.value })}>
          <option value="">Any category</option>
          {meta.categories.map((c) => <option key={c} value={c}>{CATEGORY_LABELS[c]}</option>)}
        </select>
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-bold">Where
        <select className="field font-normal" value={params.get("locationId") || ""} onChange={(e) => update({ locationId: e.target.value })}>
          <option value="">Anywhere on campus</option>
          {meta.locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
        </select>
      </label>
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-1.5 text-sm font-bold">When</legend>
        <label className="flex items-center justify-between gap-3 text-sm text-muted">From
          <input type="date" className="field max-w-[11rem]" value={params.get("dateFrom") || ""} onChange={(e) => update({ dateFrom: e.target.value })} />
        </label>
        <label className="flex items-center justify-between gap-3 text-sm text-muted">To
          <input type="date" className="field max-w-[11rem]" value={params.get("dateTo") || ""} onChange={(e) => update({ dateTo: e.target.value })} />
        </label>
      </fieldset>
      {active.length > 0 && (
        <Button variant="ghost" className="self-start px-0" onClick={() => update(Object.fromEntries(FILTER_KEYS.map((k) => [k, ""])))}>
          <X size={16} /> Clear filters
        </Button>
      )}
    </div>
  );

  return (
    <div>
      <section className="mb-10">
        <h1 className="text-4xl font-semibold leading-tight sm:text-5xl">What are you looking for?</h1>
        <div className="relative mt-5 max-w-3xl">
          <Search className="pointer-events-none absolute left-5 top-1/2 -translate-y-1/2 text-muted" size={22} />
          <input
            type="search" value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="Try “headphones”, “student ID” or “umbrella”"
            aria-label="Search lost and found items"
            className="w-full rounded-full border-2 border-ink bg-white py-4 pl-14 pr-5 text-lg shadow-[4px_4px_0_var(--color-ink)] outline-none focus:shadow-[2px_2px_0_var(--color-ink)]"
          />
        </div>
      </section>

      <div className="grid gap-8 lg:grid-cols-[240px_1fr]">
        <aside className="hidden lg:block" aria-label="Filters">{filters}</aside>
        <div>
          <div className="mb-4 flex items-center justify-between gap-3">
            <p className="text-muted">
              {result ? `${total} active ${total === 1 ? "post" : "posts"}` : " "}
            </p>
            <Button variant="secondary" className="lg:hidden" onClick={() => setShowFilters(!showFilters)} aria-expanded={showFilters}>
              <SlidersHorizontal size={16} /> Filters{active.length ? ` (${active.length})` : ""}
            </Button>
          </div>
          {showFilters && <div className="mb-6 rounded-2xl bg-white p-5 ring-1 ring-line lg:hidden">{filters}</div>}

          <ErrorBox error={error} />
          {!result && !error && <Spinner />}
          {result && result.data.length === 0 && (
            <Empty title="Nothing matches yet"
              action={<Link to="/post" className="font-bold underline underline-offset-4">Post what you lost or found</Link>}>
              Try fewer filters or other words. If it isn't here, post it, and we'll tell you when a match shows up.
            </Empty>
          )}
          {result && result.data.length > 0 && (
            <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
              {result.data.map((item) => (
                <li key={item.id}><ItemTag item={item} to={`/items/${item.id}`}
                  footer={item.isMine && <span className="mt-3 self-start rounded-full bg-white/70 px-2 py-0.5 text-xs font-bold">Your post</span>} /></li>
              ))}
            </ul>
          )}
          {pages > 1 && (
            <nav className="mt-8 flex items-center justify-center gap-3" aria-label="Pages">
              <Button variant="secondary" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>Previous</Button>
              <span className="text-muted">Page {page} of {pages}</span>
              <Button variant="secondary" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}>Next</Button>
            </nav>
          )}
        </div>
      </div>
    </div>
  );
}
