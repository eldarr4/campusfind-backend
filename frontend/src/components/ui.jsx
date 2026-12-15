import { Loader2 } from "lucide-react";

const VARIANTS = {
  primary: "bg-ink text-white hover:bg-ink/90",
  secondary: "bg-white text-ink border-[1.5px] border-line hover:border-ink",
  danger: "bg-white text-danger border-[1.5px] border-danger/40 hover:border-danger",
  ghost: "text-ink hover:bg-ink/5",
};

export function Button({ variant = "primary", loading, className = "", children, ...props }) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-full px-4 py-2 text-[0.95rem] font-bold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant]} ${className}`}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading && <Loader2 size={16} className="animate-spin" />}
      {children}
    </button>
  );
}

export function Field({ label, hint, error, id, children }) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-bold">{label}</label>
      {children}
      {error ? <p className="text-sm text-danger" id={`${id}-error`}>{error}</p>
        : hint ? <p className="text-sm text-muted">{hint}</p> : null}
    </div>
  );
}

export function Spinner({ label = "Loading" }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-muted" role="status">
      <Loader2 className="animate-spin" size={20} /> {label}…
    </div>
  );
}

export function Empty({ title, children, action }) {
  return (
    <div className="rounded-2xl border-[1.5px] border-dashed border-line px-6 py-12 text-center">
      <h3 className="text-xl font-semibold">{title}</h3>
      {children && <p className="mx-auto mt-2 max-w-md text-muted">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorBox({ error }) {
  if (!error) return null;
  return <div className="rounded-xl border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger" role="alert">{error.message || String(error)}</div>;
}

const STATUS_STYLES = {
  pending: "bg-lost-soft text-ink",
  approved: "bg-found-soft text-ok",
  rejected: "bg-danger/10 text-danger",
  withdrawn: "bg-line/60 text-muted",
  resolved: "bg-ink text-white",
  active: "bg-found-soft text-ok",
};

export function StatusPill({ status, children }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold ${STATUS_STYLES[status] || "bg-line"}`}>
      {children || status[0].toUpperCase() + status.slice(1)}
    </span>
  );
}
