import Link from "next/link";
import { DocEnhancer } from "@/components/DocEnhancer";
import { FigureView } from "@/components/Figure";
import { OnThisPage } from "@/components/OnThisPage";
import { listDocs, renderDoc } from "@/lib/docs";
import { FIGURES, isFigureId, loadAll } from "@/lib/figures";
import { fa } from "@/lib/format";
import { locate, type SitePage } from "@/lib/sitemap";

export const dynamicParams = false;

export async function generateStaticParams() {
  return (await listDocs()).map((d) => ({ slug: d.slug }));
}

export async function generateMetadata({ params }: PageProps<"/[slug]">) {
  const { slug } = await params;
  const { title } = await renderDoc(slug);
  return { title };
}

function Neighbour({ page, dir }: { page?: SitePage; dir: "prev" | "next" }) {
  if (!page) return <span />;
  return (
    <Link
      href={page.href}
      className={`group flex max-w-[48%] flex-col gap-1 rounded-2xl border border-hairline bg-panel/50 px-4 py-3 transition-colors hover:bg-panel ${dir === "next" ? "text-left" : ""}`}
    >
      <span className="text-xs text-muted">{dir === "prev" ? "→ قبلی" : "بعدی ←"}</span>
      <span className="font-medium text-ink">{page.title}</span>
      <span className="hidden text-xs leading-6 text-muted sm:block">{page.summary}</span>
    </Link>
  );
}

export default async function DocPage({ params }: PageProps<"/[slug]">) {
  const { slug } = await params;
  const doc = await renderDoc(slug);
  const where = locate(`/${slug}/`);
  const hasFigures = doc.blocks.some((b) => b.kind === "figure");
  const data = hasFigures ? await loadAll() : null;
  // figure numbers restart in every chapter: "شکل ۲" = second figure of this chapter
  const figureNo = doc.blocks.reduce<number[]>((acc, b) => [...acc, (acc.at(-1) ?? 0) + (b.kind === "figure" ? 1 : 0)], []);
  const chapterNo = where?.section.numbered ? where.index + 1 : null;

  return (
    <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_13rem] xl:gap-14">
      <article className="min-w-0">
        <header className="max-w-[46rem]">
          <nav aria-label="مسیر" className="flex flex-wrap gap-x-2 text-sm text-muted">
            <Link href="/" className="hover:text-ink">
              خانه
            </Link>
            <span aria-hidden>/</span>
            <span>{where?.section.title}</span>
            {chapterNo ? (
              <>
                <span aria-hidden>/</span>
                <span>
                  فصل {fa(chapterNo)} از {fa(where!.section.pages.length)}
                </span>
              </>
            ) : null}
          </nav>
          <h1 className="mt-3 font-serif text-[2.4rem] font-bold leading-tight text-ink sm:text-[2.8rem]">{doc.title}</h1>
          <p className="mt-2 text-sm text-muted">حدود {fa(doc.minutes)} دقیقه مطالعه</p>
          {doc.headings.length > 2 ? (
            <details className="mt-5 rounded-2xl border border-hairline bg-panel/60 px-4 py-3 xl:hidden">
              <summary className="cursor-pointer text-sm text-ink-2">در این فصل ({fa(doc.headings.length)} بخش)</summary>
              <ol className="mt-3 flex flex-col gap-1.5 text-sm">
                {doc.headings.map((h) => (
                  <li key={h.id}>
                    <a href={`#${h.id}`} className="text-ink-2 hover:text-ink">
                      {h.text}
                    </a>
                  </li>
                ))}
              </ol>
            </details>
          ) : null}
        </header>

        <div className="doc-body mt-8">
          {doc.blocks.map((b, k) => {
            if (b.kind === "html") return <div key={k} className="prose-doc" dangerouslySetInnerHTML={{ __html: b.html }} />;
            if (!isFigureId(b.id) || !data) return <p key={k} className="text-pomegranate-text">شکل ناشناخته: {b.id}</p>;
            const spec = FIGURES[b.id];
            return (
              <figure key={k} className="doc-figure rounded-3xl border border-hairline bg-panel/70 p-4 shadow-[var(--shadow)] sm:p-5">
                <div className="mb-2 font-serif text-xl font-bold text-ink">
                  <span className="text-muted">شکل {fa(figureNo[k])}.</span> {spec.title}
                </div>
                <FigureView id={b.id} data={spec.select(data)} />
                <figcaption className="mt-3 max-w-3xl text-sm leading-7 text-muted">{spec.caption}</figcaption>
              </figure>
            );
          })}
        </div>
        <DocEnhancer key={slug} />

        <nav aria-label="صفحه‌ی قبل و بعد" className="mt-16 flex max-w-[46rem] justify-between gap-4 border-t border-hairline pt-6 text-sm">
          <Neighbour page={where?.prev} dir="prev" />
          <Neighbour page={where?.next} dir="next" />
        </nav>
      </article>
      <aside className="hidden xl:block">
        <OnThisPage headings={doc.headings} />
      </aside>
    </div>
  );
}
