import { redirect } from "next/navigation";
import { listDocs } from "@/lib/docs";

export default async function DocsIndex() {
  const [first] = await listDocs();
  redirect(`/docs/${first.slug}/`);
}
