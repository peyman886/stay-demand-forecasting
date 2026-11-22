import { promises as fs } from "node:fs";
import path from "node:path";
import rehypeKatex from "rehype-katex";
import rehypePrettyCode from "rehype-pretty-code";
import rehypeSlug from "rehype-slug";
import rehypeStringify from "rehype-stringify";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import remarkParse from "remark-parse";
import remarkRehype from "remark-rehype";
import { unified } from "unified";

/** Docs live once, in the repository's docs/guide folder, and are rendered at build time. */
const GUIDE_DIR = path.join(process.cwd(), "..", "docs", "guide");
const SRC_DIR = path.join(process.cwd(), "..", "src", "stay_demand_forecasting");

export type DocMeta = { slug: string; title: string; order: number };

function parseTitle(markdown: string, fallback: string) {
  const line = markdown.split(/\r?\n/).find((l) => l.startsWith("# "));
  return line ? line.slice(2).trim() : fallback;
}

export async function listDocs(): Promise<DocMeta[]> {
  const files = (await fs.readdir(GUIDE_DIR)).filter((f) => f.endsWith(".md")).sort();
  return Promise.all(
    files.map(async (file, i) => {
      const body = await fs.readFile(path.join(GUIDE_DIR, file), "utf8");
      return { slug: file.replace(/^\d+-/, "").replace(/\.md$/, ""), title: parseTitle(body, file), order: i };
    }),
  );
}

async function fileForSlug(slug: string) {
  const files = await fs.readdir(GUIDE_DIR);
  const file = files.find((f) => f.replace(/^\d+-/, "").replace(/\.md$/, "") === slug);
  if (!file) throw new Error(`unknown doc: ${slug}`);
  return path.join(GUIDE_DIR, file);
}

/** Replace `{{source:features.py#ObservedFeatures}}`-style markers with the real code from src/. */
async function inlineSources(markdown: string) {
  const pattern = /\{\{source:([\w/.]+)(?:#(\w+))?\}\}/g;
  const jobs = [...markdown.matchAll(pattern)].map(async (m) => {
    const code = await fs.readFile(path.join(SRC_DIR, m[1]), "utf8");
    return [m[0], "```python\n" + (m[2] ? extractBlock(code, m[2]) : code).trimEnd() + "\n```"] as const;
  });
  let out = markdown;
  for (const [marker, block] of await Promise.all(jobs)) out = out.replace(marker, block);
  return out;
}

/** The top-level `class`/`def` named `name`, up to the next top-level statement. */
function extractBlock(code: string, name: string) {
  const lines = code.split(/\r?\n/);
  const start = lines.findIndex((l) => new RegExp(`^(class|def) ${name}\\b`).test(l));
  if (start < 0) return `# ${name} not found`;
  let end = lines.length;
  for (let i = start + 1; i < lines.length; i++) {
    if (/^(class|def|@)\s?\w/.test(lines[i]) || /^# -{10,}/.test(lines[i])) {
      end = i;
      break;
    }
  }
  return lines.slice(start, end).join("\n");
}

const processor = unified()
  .use(remarkParse)
  .use(remarkGfm)
  .use(remarkMath)
  // docs are our own files: let inline HTML such as <bdi> (bidi isolation) through untouched
  .use(remarkRehype, { allowDangerousHtml: true })
  .use(rehypeSlug)
  .use(rehypeKatex)
  // both themes are emitted; globals.css switches to the dark one under html[data-theme="dark"]
  .use(rehypePrettyCode, { theme: { light: "github-light", dark: "github-dark-dimmed" }, keepBackground: true })
  .use(rehypeStringify, { allowDangerousHtml: true });

export type DocBlock = { kind: "html"; html: string } | { kind: "figure"; id: string };
export type DocHeading = { id: string; text: string };

const FIGURE_MARKER = /^\{\{figure:([\w-]+)\}\}\s*$/m;

/**
 * A chapter as a list of blocks: rendered markdown, interleaved with `{{figure:id}}` charts that the
 * page renders as live components. The leading `# title` is returned separately.
 */
export async function renderDoc(slug: string) {
  const raw = await fs.readFile(await fileForSlug(slug), "utf8");
  const body = (await inlineSources(raw)).replace(/^# .*$/m, "");
  const parts = body.split(new RegExp(FIGURE_MARKER.source, "gm"));
  const blocks: DocBlock[] = [];
  for (let i = 0; i < parts.length; i++) {
    if (i % 2 === 1) {
      blocks.push({ kind: "figure", id: parts[i] });
    } else if (parts[i].trim()) {
      blocks.push({ kind: "html", html: String(await processor.process(parts[i])) });
    }
  }
  const headings: DocHeading[] = blocks.flatMap((b) =>
    b.kind === "html"
      ? [...b.html.matchAll(/<h2 id="([^"]+)">([\s\S]*?)<\/h2>/g)].map((m) => ({ id: m[1], text: m[2].replace(/<[^>]+>/g, "") }))
      : [],
  );
  const words = raw.replace(/```[\s\S]*?```/g, "").split(/\s+/).length;
  return { title: parseTitle(raw, slug), blocks, headings, minutes: Math.max(2, Math.round(words / 180)) };
}
