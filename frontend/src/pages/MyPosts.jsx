import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ItemTag from "../components/ItemTag";
import { Empty, ErrorBox, Spinner } from "../components/ui";
import { api } from "../lib/api";

export default function MyPosts() {
  const [tab, setTab] = useState("active");
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setItems(null);
    api("/items", { query: { mine: "true", status: tab, perPage: 100 } }).then((r) => setItems(r.data)).catch(setError);
  }, [tab]);

  return (
    <div>
      <h1 className="text-4xl font-semibold">My posts</h1>
      <p className="mt-2 text-muted">Open a post to see its matches and any claims.</p>
      <div className="mt-6 flex gap-1" role="tablist">
        {[["active", "Still open"], ["resolved", "Returned"]].map(([v, label]) => (
          <button key={v} role="tab" aria-selected={tab === v} onClick={() => setTab(v)}
            className={`rounded-full px-4 py-1.5 font-bold ${tab === v ? "bg-ink text-white" : "hover:bg-ink/5"}`}>{label}</button>
        ))}
      </div>
      <div className="mt-6">
        <ErrorBox error={error} />
        {!items && !error && <Spinner />}
        {items?.length === 0 && (
          <Empty title={tab === "active" ? "You have no open posts" : "Nothing returned yet"}
            action={tab === "active" && <Link to="/post" className="font-bold underline underline-offset-4">Post an item</Link>}>
            {tab === "active" ? "When you lose or find something, post it here." : "Items you mark as returned end up here."}
          </Empty>
        )}
        <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {items?.map((item) => (
            <li key={item.id}>
              <ItemTag item={item} to={`/items/${item.id}`} footer={
                (item.matchCount > 0 || item.pendingClaims > 0) && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {item.matchCount > 0 && <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-bold">{item.matchCount} possible {item.matchCount === 1 ? "match" : "matches"}</span>}
                    {item.pendingClaims > 0 && <span className="rounded-full bg-ink px-2.5 py-0.5 text-xs font-bold text-white">{item.pendingClaims} {item.pendingClaims === 1 ? "claim" : "claims"} to review</span>}
                  </div>
                )} />
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
