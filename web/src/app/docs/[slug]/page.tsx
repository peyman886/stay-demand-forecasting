import Link from "next/link";
import { listDocs, renderDoc } from "@/lib/docs";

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
  const [{ html }, docs] = await Promise.all([renderDoc(slug), listDocs()]);
  const i = docs.findIndex((d) => d.slug === slug);
  const prev = docs[i - 1];
  const next = docs[i + 1];
  return (
    <article>
      <div className="prose-doc" dangerouslySetInnerHTML={{ __html: html }} />
      <div className="mt-16 flex max-w-[46rem] justify-between gap-4 border-t border-hairline pt-6 text-sm">
        {prev ? (
          <Link href={`/docs/${prev.slug}/`} className="text-ink-2 hover:text-ink">
            <div className="text-muted">فصل قبل</div>
            {prev.title}
          </Link>
        ) : (
          <span />
        )}
        {next ? (
          <Link href={`/docs/${next.slug}/`} className="text-left text-ink-2 hover:text-ink">
            <div className="text-muted">فصل بعد</div>
            {next.title}
          </Link>
        ) : null}
      </div>
    </article>
  );
}
