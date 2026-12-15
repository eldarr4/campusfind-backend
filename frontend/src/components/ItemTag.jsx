import { Link } from "react-router-dom";
import { MapPin, CalendarDays, Lock } from "lucide-react";
import { assetUrl } from "../lib/api";
import { CATEGORY_LABELS, relativeDay } from "../lib/format";

// A lost-or-found post drawn as a paper luggage tag. Yellow = lost, sage = found.
export default function ItemTag({ item, to, footer, size = "md" }) {
  const lost = item.type === "lost";
  const body = (
    <div className={`tag-shape flex h-full flex-col ${lost ? "bg-lost" : "bg-found"} ${size === "lg" ? "pl-12 pr-7 py-7" : "pl-10 pr-5 py-5"} ${item.status === "resolved" ? "opacity-70 saturate-50" : ""}`}>
      <span className="tag-hole" aria-hidden="true" />
      <div className="flex items-center justify-between gap-3 text-sm">
        <span className="font-bold">{lost ? "Lost" : "Found"} · {CATEGORY_LABELS[item.category]}</span>
        {item.hasSecret && <Lock size={15} aria-label="Has a verification question" />}
      </div>
      <div className="mt-2 flex items-start justify-between gap-3">
        <h3 className={`font-semibold leading-tight ${size === "lg" ? "text-3xl sm:text-4xl" : "text-xl"}`}>{item.title}</h3>
        {item.photoUrl && size !== "lg" && (
          <img src={assetUrl(item.photoUrl)} alt="" className="h-14 w-14 shrink-0 rounded-lg object-cover ring-2 ring-white/70" loading="lazy" />
        )}
      </div>
      {size === "lg" ? (
        item.description && <p className="mt-3 max-w-prose text-[1.05rem] leading-relaxed">{item.description}</p>
      ) : (
        item.description && <p className="mt-1.5 line-clamp-2 text-[0.95rem] text-ink/80">{item.description}</p>
      )}
      <div className="mt-auto flex flex-wrap gap-x-4 gap-y-1 pt-4 text-sm text-ink/80">
        <span className="inline-flex items-center gap-1"><MapPin size={14} />{item.location.name}{size === "lg" && item.locationDetail ? `, ${item.locationDetail}` : ""}</span>
        <span className="inline-flex items-center gap-1"><CalendarDays size={14} />{lost ? "Lost" : "Found"} {relativeDay(item.date)}</span>
      </div>
      {footer}
    </div>
  );
  if (!to) return body;
  return (
    <Link to={to} className="group block h-full rounded-[10px_28px_28px_10px] transition-transform hover:-translate-y-0.5 focus-visible:outline-offset-4">
      {body}
    </Link>
  );
}
