/** Sticky row of in-page section links for the long pages. */
export function SectionNav({ sections }: { sections: { id: string; label: string }[] }) {
  return (
    <nav aria-label="بخش‌های این صفحه" className="sticky top-0 z-20 -mx-4 border-b border-hairline bg-night/85 px-4 py-2 backdrop-blur sm:-mx-8 sm:px-8 lg:-mx-10 lg:px-10">
      <ul className="flex gap-1 overflow-x-auto text-sm">
        {sections.map((s) => (
          <li key={s.id} className="shrink-0">
            <a href={`#${s.id}`} className="block rounded-lg px-3 py-1.5 text-ink-2 hover:bg-panel-2 hover:text-ink">
              {s.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
