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

export async function renderDoc(slug: string) {
  const raw = await fs.readFile(await fileForSlug(slug), "utf8");
  const markdown = await inlineSources(raw);
  const html = await unified()
    .use(remarkParse)
    .use(remarkGfm)
    .use(remarkMath)
    .use(remarkRehype)
    .use(rehypeSlug)
    .use(rehypeKatex)
    .use(rehypePrettyCode, { theme: "github-dark-dimmed", keepBackground: true })
    .use(rehypeStringify)
    .process(markdown);
  return { title: parseTitle(raw, slug), html: String(html) };
}
