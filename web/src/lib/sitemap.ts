/**
 * The structure of the site, in one place: the side menu, the home page's map of the site, the search
 * palette and every chapter's breadcrumb and previous/next links read from here.
 * Each docs chapter (docs/guide/NN-slug.md) must appear exactly once (tests/test_docs_sync.py checks it).
 */
export type SitePage = {
  href: string;
  /** label in the menu */
  title: string;
  /** one sentence: what the reader finds there */
  summary: string;
  /** docs chapter slug, when the page is a chapter of docs/guide */
  slug?: string;
};

export type SiteSection = {
  id: string;
  title: string;
  /** what the whole section is for */
  summary: string;
  /** chapters meant to be read in order get a number in the menu */
  numbered?: boolean;
  pages: SitePage[];
};

const chapter = (slug: string, title: string, summary: string): SitePage => ({ href: `/${slug}/`, title, summary, slug });

export const HOME: SitePage = { href: "/", title: "خانه", summary: "عدد آذر در یک نگاه و راهنمای سایت" };

export const SECTIONS: SiteSection[] = [
  {
    id: "answer",
    title: "پیش‌بینی آذر ۱۴۰۴",
    summary: "جواب نهایی: هر شب، هر استان و هر شهر، با بازه‌ی اطمینان",
    pages: [
      chapter("forecast", "نتیجه‌ی آذر", "سی شب آذر، استان‌ها، شهرهای اول و اینکه عدد چقدر قابل‌اعتماد است"),
      { href: "/map/", title: "نقشه‌ی تقاضا", summary: "همه‌ی شهرها روی نقشه؛ رنگ رشد سالانه یا سهم ثبت‌شده را نشان می‌دهد" },
      { href: "/cities/", title: "کاوش شهرها", summary: "تاریخچه، آنچه ثبت شده و پیش‌بینی روزبه‌روز هر شهر" },
    ],
  },
  {
    id: "method",
    title: "روش، قدم‌به‌قدم",
    summary: "از صورت مسئله تا عدد خطا؛ هر فصل یک قدم و به ترتیب خواندن",
    numbered: true,
    pages: [
      chapter("problem", "مسئله", "دقیقاً چه چیزی را پیش‌بینی می‌کنیم، O و R، و WAPE چه می‌سنجد"),
      chapter("data", "داده", "سه فایل ورودی، معنی هر ردیف، مکعب جست‌وجو و چک‌های کیفیت"),
      chapter("eda", "یافته‌های داده", "الگوهایی که در داده دیدیم و هر کدام چه تصمیمی را ساخت"),
      chapter("features", "ویژگی‌ها", "همه‌ی ویژگی‌های مدل، با فرمول، اسم و یک مثال واقعی"),
      chapter("models", "مدل", "از روش‌های ساده تا LightGBM، تابع زیان، کالیبراسیون و بازه"),
      chapter("validation", "ارزیابی", "backtest که موقعیت واقعی را تکرار می‌کند و جلوگیری از نشت داده"),
      chapter("results", "نتایج backtest", "مدل کجا خوب است، کجا خطا می‌کند و در برابر روش‌های کلاسیک"),
    ],
  },
  {
    id: "engineering",
    title: "مهندسی",
    summary: "کد چطور چیده شده، چطور اجرا می‌شود و این سایت چطور ساخته شده",
    pages: [
      chapter("architecture", "معماری کد", "کلاس‌ها، جریان داده و اینکه نشت داده چطور غیرممکن شده"),
      chapter("run", "اجرا و بازتولید", "دستورها، خروجی‌ها و تنظیمات"),
      chapter("dashboard", "این سایت و گزارش", "داشبورد و گزارش PDF چطور ساخته و هم‌گام نگه داشته می‌شوند"),
    ],
  },
  {
    id: "reference",
    title: "مرجع",
    summary: "برای مرور سریع و آمادگی جلسه‌ی ارائه",
    pages: [
      chapter("questions", "پاسخ به پرسش‌های احتمالی", "چرا این روش، چرا نه روش دیگر، و از کجا معلوم که نتیجه قابل اعتماد است"),
      chapter("glossary", "واژه‌نامه و منابع", "معنی دقیق هر اصطلاح در این پروژه و منابع علمی و صنعتی"),
    ],
  },
];

/** Every page in reading order (home first): previous/next links follow this order. */
export const READING_ORDER: SitePage[] = [HOME, ...SECTIONS.flatMap((s) => s.pages)];

export function locate(href: string) {
  for (const section of SECTIONS) {
    const index = section.pages.findIndex((p) => p.href === href);
    if (index >= 0) {
      const order = READING_ORDER.findIndex((p) => p.href === href);
      return { section, index, page: section.pages[index], prev: READING_ORDER[order - 1], next: READING_ORDER[order + 1] };
    }
  }
  return null;
}
