# اجرا و بازتولید

## پیش‌نیازها

| ابزار | چرا |
|---|---|
| [uv](https://docs.astral.sh/uv/) | مدیریت پایتون ۳٫۱۲ و وابستگی‌ها با lockfile (سریع‌تر و قطعی‌تر از pip/conda) |
| Node 20+ و pnpm | فقط برای داشبورد |

سخت‌افزار توسعه: <bdi>Intel i7-9750H (6C/12T)</bdi>، ۳۲ گیگ RAM. pipeline روی CPU اجرا می‌شود و به GPU نیازی ندارد.

## دستورها

```bash
uv sync                      # ساخت محیط دقیقاً مطابق uv.lock
uv run sdf validate          # چک فرض‌های داده
uv run sdf all               # eda → backtest → forecast → export → report
uv run pytest                # تست‌ها (از جمله تست نشت داده)
```

مرحله‌ها جدا هم قابل اجرا هستند (`uv run sdf forecast`، `uv run sdf report` و …). هر مرحله خروجی‌اش را در
`artifacts/` می‌نویسد و مرحله‌ی بعد از همان‌جا می‌خواند؛ پس می‌شود گزارش را بدون آموزش مجدد دوباره ساخت.

داده به‌طور پیش‌فرض از `data/raw/` خوانده می‌شود؛ با `--data-dir` می‌شود مسیر دیگری داد:

```bash
uv run sdf --data-dir D:/somewhere/datasets all
```

## خروجی‌ها

| فایل | محتوا |
|---|---|
| `outputs/results.csv` | <bdi>cluster_code, checkin, predicted_demand</bdi> برای ۳۲۱ × ۳۰ سطر |
| `outputs/report.html` و `report.pdf` | گزارش فنی |
| `requirements.txt` | خروجی `uv export` از lockfile |
| `artifacts/` | جدول‌های EDA، پیش‌بینی‌های backtest، اهمیت ویژگی‌ها |
| `web/public/data/*.json` | داده‌ی داشبورد (پنج فایل؛ فصل «داشبورد و گزارش») |

## داشبورد

```bash
cd web
pnpm install
pnpm dev          # http://localhost:3000
pnpm build        # خروجی static در web/out
```

`dev` و `build` اول worker نقشه را به `public/vendor` کپی می‌کنند (فصل «داشبورد و گزارش»). داشبورد داده‌اش را از
`web/public/data/*.json` می‌خواند، پس قبلش باید `uv run sdf all` (یا فقط `uv run sdf export`) اجرا شده باشد.
تم روشن یا تیره از پایین منوی کناری انتخاب می‌شود و جست‌وجوی سریع شهرها و صفحه‌ها با <bdi>Ctrl+K</bdi> باز می‌شود.

## تنظیمات

همه‌چیز در `configs/default.yaml` است: تاریخ cutoff، ماه هدف، بازه‌ی foldها و hold-outها، فاصله‌ی originها،
پارامترهای LightGBM و seed. کد هیچ تاریخ یا مسیر hard-coded ندارد.

{{source:config.py#Settings}}
