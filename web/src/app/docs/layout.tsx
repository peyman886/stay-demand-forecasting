import Link from "next/link";
import { listDocs } from "@/lib/docs";
import { fa } from "@/lib/format";

export default async function DocsLayout({ children }: LayoutProps<"/docs">) {
  const docs = await listDocs();
  return (
    <div className="flex flex-col gap-8 xl:flex-row-reverse xl:items-start xl:justify-end">
      <nav
        aria-label="فهرست مستندات"
        className="xl:sticky xl:top-10 xl:w-60 xl:shrink-0 rounded-2xl border border-hairline bg-panel/60 p-3"
      >
        <div className="px-2 pb-2 text-sm text-muted">فصل‌ها</div>
        <ol className="flex flex-col gap-0.5">
          {docs.map((d, i) => (
            <li key={d.slug}>
              <Link
                href={`/docs/${d.slug}/`}
                className="flex gap-2 rounded-lg px-2 py-1.5 text-sm text-ink-2 hover:bg-panel-2 hover:text-ink"
              >
                <span className="w-5 shrink-0 text-muted">{fa(i + 1)}</span>
                <span>{d.title}</span>
              </Link>
            </li>
          ))}
        </ol>
      </nav>
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
