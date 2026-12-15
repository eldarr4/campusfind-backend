export default function Logo({ className = "" }) {
  return (
    <span className={`inline-flex items-center gap-2 font-display text-xl font-bold tracking-tight ${className}`}>
      <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M10 4h16a2 2 0 0 1 2 2v20a2 2 0 0 1-2 2H10L4 20V12z" fill="#F2C230" stroke="#1B2230" strokeWidth="2" strokeLinejoin="round" />
        <circle cx="10" cy="16" r="2.5" fill="#EDF0F4" stroke="#1B2230" strokeWidth="1.5" />
      </svg>
      CampusFind
    </span>
  );
}
