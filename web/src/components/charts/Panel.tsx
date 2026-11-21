import Link from "next/link";

type Props = {
  title: string;
  note?: React.ReactNode;
  /** anchor for in-page navigation */
  id?: string;
  /** "read the reasoning" link, usually into the docs */
  more?: { href: string; label: string };
  children: React.ReactNode;
  className?: string;
};

/** A titled card around one chart or table. */
export function Panel({ title, note, id, more, children, className = "" }: Props) {
  return (
    <section id={id} className={`scroll-mt-24 rounded-3xl border border-hairline bg-panel/70 p-4 shadow-[var(--shadow)] sm:p-6 ${className}`}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="font-serif text-2xl font-bold text-ink">{title}</h2>
        {more ? (
          <Link href={more.href} className="text-sm text-muted underline decoration-hairline underline-offset-4 hover:text-ink">
            {more.label}
          </Link>
        ) : null}
      </div>
      {note ? <p className="mb-3 max-w-3xl text-sm leading-7 text-muted">{note}</p> : null}
      {children}
    </section>
  );
}

/** Small segmented control used by interactive charts (metric / fold switches). */
export function Segmented<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: readonly (readonly [T, string])[];
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap gap-1 rounded-xl border border-hairline bg-panel-2/60 p-1 text-xs">
      {options.map(([key, text]) => (
        <button
          key={key}
          type="button"
          role="radio"
          aria-checked={value === key}
          onClick={() => onChange(key)}
          className={`rounded-lg px-2.5 py-1.5 transition-colors ${value === key ? "bg-panel text-ink shadow-sm" : "text-muted hover:text-ink"}`}
        >
          {text}
        </button>
      ))}
    </div>
  );
}
