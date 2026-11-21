# معماری کد

این فصل نشان می‌دهد کد چطور چیده شده، هر کلاس چه مسئولیتی دارد و چرا این شکل انتخاب شد.
هدف دو چیز بود: **درستی زمانی** (هیچ ویژگی‌ای نتواند آینده را ببیند) و **سادگی** (هیچ لایه‌ی اضافه‌ای که کاری انجام ندهد).

## نقشه‌ی پوشه‌ها

```text
stay-demand-forecasting/
├── configs/default.yaml          every parameter (cutoff, folds, LightGBM)
├── src/stay_demand_forecasting/
│   ├── config.py                 Settings: immutable dataclasses from YAML
│   ├── data.py                   CsvDataLoader + DataValidator
│   ├── calendar.py               JalaliMonth, IranCalendar (official holidays)
│   ├── cube.py                   SearchCube + AsOfView  (the anti-leakage core)
│   ├── features.py               FeatureBuilders + SnapshotBuilder + LabelBuilder
│   ├── models/                   Forecaster interface, baselines, LightGBM, ensemble
│   ├── backtest.py               Fold, FoldPlanner, SnapshotStore, Backtester
│   ├── calibration.py            scale calibration + conformal intervals
│   ├── metrics.py                WAPE, bias, breakdown tables
│   ├── analysis.py               EDA tables (shared by report and dashboard)
│   ├── geo.py                    approximate city names from lat/long (display only)
│   ├── pipeline.py               ForecastPipeline: wires the components
│   ├── runner.py                 runs the steps, persists artifacts
│   ├── reporting/                dashboard JSON + HTML/PDF report
│   └── cli.py                    the `sdf` command
├── scripts/ablation.py           ablation study on tuning folds
├── tests/                        unit tests, incl. the leakage test
├── web/                          this dashboard (Next.js, static export)
└── outputs/                      results.csv + report
```

## جریان داده

سه لایه: داده‌ی خام یک‌بار خوانده، چک و به مکعب تبدیل می‌شود؛ برای هر origin یک view محدود به گذشته ساخته و
ویژگی‌ها از آن خوانده می‌شوند (برچسب‌ها جدا، از داده‌ی کامل)؛ و در لایه‌ی آخر همان snapshotها هم backtest را
می‌سازند و هم مدل نهایی را. خروجی‌ها (results.csv، گزارش و JSON همین داشبورد) همه از یک اجرا می‌آیند.

{{figure:pipeline}}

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

برای همین ساختن ویژگی‌های ~۲۵۰ origin (حدود ۲٫۵ میلیون سطر) فقط چند ثانیه طول می‌کشد.
Polars برای خواندن و تجمیع داده‌ی جدولی استفاده شده و NumPy برای ریاضیات مکعب؛ هر کدام جایی که بهترین است.

## `AsOfView`: نشت داده را غیرممکن کن، نه فقط نادر

خانه‌ی `(t, ℓ)` یعنی جست‌وجویی که در روز `t − ℓ` ثبت شده. این خانه در origin `o` فقط وقتی دیده می‌شود که
`t − ℓ ≤ o`. کلاس `AsOfView` این قاعده را روی **هر** خواندن چک می‌کند و در غیر این صورت `LeakageError` می‌دهد.
FeatureBuilderها هیچ‌وقت خود مکعب را نمی‌بینند؛ فقط view را می‌گیرند.

شکل زیر همین قاعده روی داده‌ی واقعی است (برای خوانایی، جمع ملیِ مکعب). origin را با لغزنده جابه‌جا کنید: هر خانه‌ای
که بعد از origin ثبت شده کم‌رنگ می‌شود. مرز، خط‌چینِ مورب است (همه‌ی خانه‌های روی آن در خودِ روز origin ثبت شده‌اند).
برای تاریخ‌های ورودِ بعد از origin، بالای خط‌چین O است (معلوم) و پایین آن R (هدف پیش‌بینی). عددی که زیر لغزنده
نمایش داده می‌شود سهم O و R برای همان ورودهاست؛ با نزدیک شدن origin به یک تاریخ، سهم O بالا می‌رود.

{{figure:search-triangle}}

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
