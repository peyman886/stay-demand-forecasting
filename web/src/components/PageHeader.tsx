import Link from "next/link";
import { locate } from "@/lib/sitemap";

/** Breadcrumb, title and intro of a non-chapter page (map, cities); same look as the chapter header. */
export function PageHeader({ href, title, children }: { href: string; title: string; children?: React.ReactNode }) {
  const where = locate(href);
  return (
    <header className="max-w-3xl">
      <nav aria-label="مسیر" className="flex flex-wrap gap-x-2 text-sm text-muted">
        <Link href="/" className="hover:text-ink">
          خانه
        </Link>
        <span aria-hidden>/</span>
        <span>{where?.section.title}</span>
      </nav>
      <h1 className="mt-3 font-serif text-[2.4rem] font-bold leading-tight text-ink sm:text-[2.8rem]">{title}</h1>
      {children ? <div className="mt-3 flex flex-col gap-2 leading-8 text-ink-2">{children}</div> : null}
    </header>
  );
}
