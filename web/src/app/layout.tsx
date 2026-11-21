import type { Metadata } from "next";
import { Markazi_Text, Vazirmatn } from "next/font/google";
import "katex/dist/katex.min.css";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import { SideNav } from "@/components/SideNav";
import { listDocs } from "@/lib/docs";
import { ThemeScript } from "@/components/ThemeScript";

const vazirmatn = Vazirmatn({ variable: "--font-vazirmatn", subsets: ["arabic", "latin"], display: "swap" });
const markazi = Markazi_Text({ variable: "--font-markazi", subsets: ["arabic", "latin"], display: "swap" });

export const metadata: Metadata = {
  title: "پیش‌بینی تقاضای آذر ۱۴۰۴",
  description: "Nowcasting search demand per city and check-in date for Azar 1404 — Jabama data-science task.",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const docs = await listDocs();
  return (
    <html
      lang="fa"
      dir="rtl"
      data-theme="dark"
      suppressHydrationWarning
      className={`${vazirmatn.variable} ${markazi.variable} antialiased`}
    >
      <head>
        {/* sets data-theme from the stored choice or the OS before the first paint (no flash) */}
        <ThemeScript />
      </head>
      <body className="min-h-screen">
        <div className="mx-auto flex max-w-[1500px] flex-col gap-0 lg:flex-row">
          <SideNav docs={docs.map(({ slug, title }) => ({ slug, title }))} />
          <main className="min-w-0 flex-1 px-4 pb-24 pt-6 sm:px-8 lg:px-10 lg:pt-10">{children}</main>
        </div>
      </body>
    </html>
  );
}
