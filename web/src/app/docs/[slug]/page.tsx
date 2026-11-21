import Link from "next/link";
import { DocEnhancer } from "@/components/DocEnhancer";
import { FigureView } from "@/components/Figure";
import { listDocs, renderDoc } from "@/lib/docs";
import { FIGURES, isFigureId, loadAll } from "@/lib/figures";
import { fa } from "@/lib/format";

export const dynamicParams = false;

export async function generateStaticParams() {
  return (await listDocs()).map((d) => ({ slug: d.slug }));
}

export async function generateMetadata({ params }: PageProps<"/docs/[slug]">) {
  const { slug } = await params;
  const { title } = await renderDoc(slug);
  return { title: `${title} | مستندات` };
}

export default async function DocPage({ params }: PageProps<"/docs/[slug]">) {
  const { slug } = await params;
  const [doc, docs] = await Promise.all([renderDoc(slug), listDocs()]);
  const hasFigures = doc.blocks.some((b) => b.kind === "figure");
  const data = hasFigures ? await loadAll() : null;
  const i = docs.findIndex((d) => d.slug === slug);
  const prev = docs[i - 1];
  const next = docs[i + 1];
  // running figure number per block: "شکل ۲٫۳" = third figure of chapter 2
  const figureNo = doc.blocks.reduce<number[]>((acc, b) => [...acc, (acc.at(-1) ?? 0) + (b.kind === "figure" ? 1 : 0)], []);

  return (
    <article>
      <header className="max-w-[46rem]">
        <div className="text-sm text-muted">
          فصل {fa(i + 1)} از {fa(docs.length)} · حدود {fa(doc.minutes)} دقیقه مطالعه
        </div>
        <h1 className="mt-2 font-serif text-[2.6rem] font-bold leading-tight text-ink">{doc.title}</h1>
        {doc.headings.length > 2 ? (
          <nav aria-label="در این فصل" className="mt-5 rounded-2xl border border-hairline bg-panel/60 p-4">
            <div className="mb-2 text-sm text-muted">در این فصل</div>
            <ol className="flex flex-wrap gap-x-1 gap-y-1.5 text-sm">
              {doc.headings.map((h) => (
                <li key={h.id}>
                  <a href={`#${h.id}`} className="block rounded-lg px-2.5 py-1 text-ink-2 hover:bg-panel-2 hover:text-ink">
                    {h.text}
                  </a>
                </li>
              ))}
            </ol>
          </nav>
        ) : null}
      </header>

      <div className="mt-8">
        {doc.blocks.map((b, k) => {
          if (b.kind === "html") return <div key={k} className="prose-doc" dangerouslySetInnerHTML={{ __html: b.html }} />;
          if (!isFigureId(b.id) || !data) return <p key={k} className="text-pomegranate-text">شکل ناشناخته: {b.id}</p>;
          const spec = FIGURES[b.id];
          return (
            <figure key={k} className="doc-figure rounded-3xl border border-hairline bg-panel/70 p-4 shadow-[var(--shadow)] sm:p-5">
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <div className="font-serif text-xl font-bold text-ink">
                  <span className="text-muted">شکل {fa(i + 1)}٫{fa(figureNo[k])}</span> {spec.title}
                </div>
                {spec.page ? (
                  <Link href={spec.page.href} className="text-xs text-muted underline decoration-hairline underline-offset-4 hover:text-ink">
                    {spec.page.label}
                  </Link>
                ) : null}
              </div>
              <FigureView id={b.id} data={spec.select(data)} />
              <figcaption className="mt-3 max-w-3xl text-sm leading-7 text-muted">{spec.caption}</figcaption>
            </figure>
          );
        })}
      </div>
      <DocEnhancer key={slug} />

      <div className="mt-16 flex max-w-[46rem] justify-between gap-4 border-t border-hairline pt-6 text-sm">
        {prev ? (
          <Link href={`/docs/${prev.slug}/`} className="text-ink-2 hover:text-ink">
            <div className="text-muted">→ فصل قبل</div>
            {prev.title}
          </Link>
        ) : (
          <span />
        )}
        {next ? (
          <Link href={`/docs/${next.slug}/`} className="text-left text-ink-2 hover:text-ink">
            <div className="text-muted">فصل بعد ←</div>
            {next.title}
          </Link>
        ) : null}
      </div>
    </article>
  );
}
