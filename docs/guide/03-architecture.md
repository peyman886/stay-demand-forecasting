# معماری کد

این فصل نشان می‌دهد کد چطور چیده شده، هر کلاس چه مسئولیتی دارد و چرا این شکل انتخاب شد.
هدف دو چیز بود: **درستی زمانی** (هیچ ویژگی‌ای نتواند آینده را ببیند) و **سادگی** (هیچ لایه‌ی اضافه‌ای که کاری انجام ندهد).

## نقشه‌ی پوشه‌ها

```text
stay-demand-forecasting/
├── configs/default.yaml          ← همه‌ی پارامترها (تاریخ cutoff، foldها، LightGBM)
├── src/stay_demand_forecasting/
│   ├── config.py                 ← Settings: dataclassهای immutable از YAML
│   ├── data.py                   ← CsvDataLoader + DataValidator
│   ├── calendar.py               ← JalaliMonth و IranCalendar (تعطیلات رسمی)
│   ├── cube.py                   ← SearchCube و AsOfView  (قلب ضد-leakage)
│   ├── features.py               ← FeatureBuilderها + SnapshotBuilder + LabelBuilder
│   ├── models/                   ← Forecaster (اینترفیس)، baselineها، LightGBM
│   ├── backtest.py               ← Fold، FoldPlanner، SnapshotStore، Backtester
│   ├── metrics.py                ← WAPE، bias، جدول‌های تفکیکی
│   ├── analysis.py               ← جدول‌های EDA (مشترک بین گزارش و داشبورد)
│   ├── geo.py                    ← نام تقریبی شهرها از lat/long (فقط برای نمایش)
│   ├── pipeline.py               ← ForecastPipeline: سیم‌کشی اجزا
│   ├── runner.py                 ← اجرای مرحله‌ها و ذخیره‌ی artifactها
│   ├── reporting/                ← خروجی JSON داشبورد و گزارش HTML/PDF
│   └── cli.py                    ← دستور sdf
├── tests/                        ← تست‌های واحد، از جمله تست نشت داده
├── web/                          ← همین داشبورد (Next.js، خروجی static)
└── outputs/                      ← results.csv و گزارش
```

## جریان داده

```text
CSVها ──► CsvDataLoader ──► DataValidator ──► SearchCube [city × checkin × lead]
                                                   │
                                   as_of(origin) ──┤──► AsOfView ──► FeatureBuilders ──► Snapshot (یک origin)
                                                   │
                                                   └──► LabelBuilder (y و R، فقط برای check-inهای کامل)
Snapshots ──► SnapshotStore ──► Backtester (۱۲ fold ماهانه) ──► metrics
                            └─► fit نهایی روی همه‌ی داده تا ۳۰ آبان ──► results.csv
```

## چرا یک «مکعب» عددی؟

هر ویژگی در این مسئله در اصل «جمع جست‌وجوها روی یک بازه از lead time برای یک check-in» است.
پس داده را یک‌بار به یک آرایه‌ی سه‌بعدی `counts[city, checkin, lead]` تبدیل می‌کنیم
(<span class="ltr">321 × 782 × 60</span> خانه، حدود ۶۰ مگابایت) و جمع تجمعی از انتهای محور lead را از قبل حساب می‌کنیم:

$$
\text{tail}[c, t, \ell] = \sum_{L \ge \ell} \text{counts}[c, t, L]
$$

با این آرایه هر ویژگی فقط یک lookup است:

| مفهوم | فرمول روی مکعب |
|---|---|
| مشاهده‌شده تا origin برای check-in با افق h | `tail[c, t, h]` |
| جست‌وجوهای ۷ روز آخر | `tail[c, t, h] − tail[c, t, h+7]` |
| تقاضای نهایی یک check-in کامل | `tail[c, t, 0]` |

برای همین ساختن ویژگی‌های ~۳۷۰ origin (حدود ۳٫۷ میلیون سطر) چند ثانیه طول می‌کشد.
Polars برای خواندن و تجمیع داده‌ی جدولی استفاده شده و NumPy برای ریاضیات مکعب؛ هر کدام جایی که بهترین است.

## `AsOfView`: نشت داده را غیرممکن کن، نه فقط نادر

خانه‌ی `(t, ℓ)` یعنی جست‌وجویی که در روز `t − ℓ` ثبت شده. این خانه در origin `o` فقط وقتی دیده می‌شود که
`t − ℓ ≤ o`. کلاس `AsOfView` این قاعده را روی **هر** خواندن چک می‌کند و در غیر این صورت `LeakageError` می‌دهد.
FeatureBuilderها هیچ‌وقت خود مکعب را نمی‌بینند؛ فقط view را می‌گیرند.

{{source:cube.py#AsOfView}}

تست `test_snapshot_features_invariant_to_future_data` همه‌ی خانه‌های آینده را با عدد تصادفی عوض می‌کند و چک می‌کند
که حتی یک ویژگی هم تغییر نکند.

## اصول SOLID در عمل

| اصل | کجا دیده می‌شود |
|---|---|
| Single responsibility | `DataValidator` فقط فرض‌ها را چک می‌کند، `LabelBuilder` فقط برچسب می‌سازد، `Backtester` فقط foldها را اجرا می‌کند |
| Open/closed | ویژگی جدید = یک کلاس جدید از `FeatureBuilder`؛ هیچ کد دیگری تغییر نمی‌کند |
| Liskov | همه‌ی مدل‌ها (baseline و LightGBM) پشت `Forecaster` قابل جایگزینی‌اند و `Backtester` فرقی بین‌شان نمی‌گذارد |
| Interface segregation | `FeatureBuilder` فقط یک متد `build(view, grid)` دارد |
| Dependency inversion | `Backtester` به factoryهای `Forecaster` وابسته است، نه به LightGBM؛ `SnapshotBuilder` لیست builderها را تزریق می‌گیرد |

## الگوهای طراحی (فقط جایی که لازم بود)

* **Template Method** در `Forecaster.predict`: قید دامنه‌ای `ŷ ≥ O` یک‌جا اعمال می‌شود و هر مدل فقط `_predict_total` را پیاده می‌کند.
* **Composite** در `SnapshotBuilder`: خروجی چند builder را کنار هم می‌گذارد.
* **Facade** در `ForecastPipeline`: یک نقطه‌ی ورود ساده برای CLI، تست و notebook.

{{source:models/base.py#Forecaster}}

## چیزهایی که عمداً اضافه **نشد**

* Docker: هیچ سرویس یا دیتابیسی نداریم؛ `uv.lock` محیط را دقیقاً بازتولید می‌کند.
* Feature store یا orchestrator (Airflow): یک اجرای batch روی چند میلیون سطر است.
* مدل deep learning: با ۳۲۱ شهر و ~۲ سال داده، ارزش پیچیدگی‌اش را ندارد (فصل مدل‌ها).
* کلاس‌های abstract برای چیزهایی که فقط یک پیاده‌سازی دارند (مثلاً loader).
