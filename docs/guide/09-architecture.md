# معماری کد

این فصل نشان می‌دهد کد چطور چیده شده، هر کلاس چه مسئولیتی دارد و چرا این شکل انتخاب شد. دو هدف همه‌ی تصمیم‌ها را
ساختند: **درستی زمانی** (هیچ ویژگی‌ای نتواند آینده را ببیند) و **سادگی** (هیچ لایه‌ای که کاری انجام ندهد).

> **در یک نگاه**
>
> - داده یک‌بار خوانده، چک و به مکعب جست‌وجو تبدیل می‌شود؛ هر ویژگی بعد از آن یک lookup روی مکعب است.
> - هیچ کد ویژگی‌ای خود مکعب را نمی‌بیند، فقط یک «پنجره‌ی as-of» که خواندن آینده را با خطا رد می‌کند؛ نشت داده غیرممکن است، نه فقط نادر.
> - همه‌ی مدل‌ها یک اینترفیس دارند؛ backtest، پیش‌بینی نهایی، گزارش و همین سایت همه از یک اجرا و یک منبع عدد می‌آیند.
> - ۲۲ تابع تست، از جمله تستی که ثابت می‌کند داده‌ی آینده روی هیچ ویژگی‌ای اثر ندارد.

## نقشه‌ی پوشه‌ها

```text
stay-demand-forecasting/
├── configs/default.yaml          every parameter (cutoff, folds, features, LightGBM)
├── src/stay_demand_forecasting/
│   ├── config.py                 Settings: immutable dataclasses read from YAML
│   ├── data.py                   CsvDataLoader + DataValidator
│   ├── calendar.py               JalaliMonth, IranCalendar (official holidays)
│   ├── cube.py                   SearchCube + AsOfView  (the anti-leakage core)
│   ├── features.py               FeatureBuilders + SnapshotBuilder + LabelBuilder
│   ├── models/                   Forecaster interface, baselines, LightGBM, ensemble
│   ├── backtest.py               Fold, FoldPlanner, SnapshotStore, Backtester
│   ├── calibration.py            scale calibration + conformal intervals
│   ├── metrics.py                WAPE, bias, breakdown tables
│   ├── analysis.py               EDA tables (shared by the report and this site)
│   ├── geo.py                    approximate city names from lat/long (display only)
│   ├── pipeline.py               ForecastPipeline: wires the components
│   ├── runner.py                 runs the steps, writes artifacts and outputs
│   ├── reporting/                site JSON, HTML/PDF report, worked example of the features chapter
│   └── cli.py                    the `sdf` command
├── docs/guide/                   the chapters of this site (one markdown file each)
├── scripts/ablation.py           ablation study on the tuning folds
├── tests/                        unit tests, incl. the leakage test and the docs-sync test
├── web/                          this site (Next.js, static export)
└── outputs/                      results.csv + report
```

## جریان داده

سه لایه پشت سر هم: (۱) داده‌ی خام یک‌بار خوانده، چک و به مکعب تبدیل می‌شود؛ (۲) برای هر «امروز» (origin) یک پنجره‌ی
محدود به گذشته ساخته می‌شود و ویژگی‌ها از آن خوانده می‌شوند، در حالی که برچسب‌ها جداگانه از داده‌ی کامل می‌آیند؛ (۳)
همان جدول‌های snapshot هم backtest را می‌سازند و هم مدل نهایی را. نشانگر را روی هر جعبه نگه دارید تا توضیحش را ببینید.

{{figure:pipeline}}

| کلاس | مسئولیت | فایل |
|---|---|---|
| `CsvDataLoader` | خواندن سه فایل با نوع ستون صریح | `data.py` |
| `DataValidator` | چک فرض‌های داده؛ اگر یکی غلط باشد اجرا متوقف می‌شود | `data.py` |
| `SearchCube` | آرایه‌ی `counts[city, checkin, lead]` و جمع تجمعی آن | `cube.py` |
| `AsOfView` | همان مکعب از دید یک روز؛ خواندن بعد از آن روز خطا می‌دهد | `cube.py` |
| `FeatureBuilder` (هشت زیرکلاس) | هر گروه ویژگی یک کلاس | `features.py` |
| `SnapshotBuilder` | اجرای همه‌ی builderها برای یک origin و ساختن جدول | `features.py` |
| `LabelBuilder` | چسباندن برچسب R از داده‌ی کامل | `features.py` |
| `Forecaster` و زیرکلاس‌ها | پنج روش ساده و LightGBM پشت یک اینترفیس | `models/` |
| `FoldPlanner`، `Backtester` | ساختن foldها و اجرای آموزش و آزمون هر کدام | `backtest.py` |
| `RemainingScaleCalibrator`، `ConformalIntervals` | ضریب k و بازه‌ی ۸۰ درصدی | `calibration.py` |
| `ForecastPipeline` | سیم‌کشی همه‌ی اجزا؛ یک نقطه‌ی ورود برای CLI و تست | `pipeline.py` |
| `Runner` | اجرای مرحله‌ها و نوشتن خروجی‌ها | `runner.py` |

## پنجره‌ی as-of: نشت داده را غیرممکن کن، نه فقط نادر

هر خانه‌ی مکعب، یعنی <bdi>(t, ℓ)</bdi>، جست‌وجویی است که در روز <bdi>t − ℓ</bdi> ثبت شده. از دید «امروز» o، این خانه فقط
وقتی دیده می‌شود که <bdi>t − ℓ ≤ o</bdi>. کلاس `AsOfView` این قاعده را روی **هر** خواندن چک می‌کند و در غیر این صورت
`LeakageError` می‌دهد. FeatureBuilderها هیچ‌وقت خود مکعب را نمی‌گیرند؛ فقط همین view را.

فرقش با «مراقب بودن» این است: در کدی که هر ویژگی خودش داده را فیلتر می‌کند، یک فیلتر جاافتاده کافی است تا نشت پنهانی رخ
دهد و backtest بی‌دلیل خوب شود. اینجا کسی که ویژگی جدید می‌نویسد اصلاً راهی برای دیدن آینده ندارد. نسخه‌ی تعاملی همین
قاعده روی داده‌ی واقعی در [فصل مسئله](/problem/) آمده: با جابه‌جا کردن origin، خانه‌های بعد از آن کم‌رنگ می‌شوند.

{{source:cube.py#AsOfView}}

## اصول طراحی در عمل

| اصل | یعنی | کجا دیده می‌شود |
|---|---|---|
| یک مسئولیت | هر کلاس فقط یک کار | `DataValidator` فقط چک می‌کند، `LabelBuilder` فقط برچسب می‌سازد، `Backtester` فقط foldها را اجرا می‌کند |
| باز برای افزودن، بسته برای تغییر | قابلیت جدید بدون دست زدن به کد قبلی | ویژگی جدید = یک کلاس جدید از `FeatureBuilder` |
| جایگزین‌پذیری | هر زیرکلاس جای پدرش کار کند | همه‌ی مدل‌ها پشت `Forecaster`؛ `Backtester` فرقی بینشان نمی‌گذارد |
| اینترفیس کوچک | فقط همان چیزی که لازم است | `FeatureBuilder` فقط یک متد دارد: `build(view, grid)` |
| وابستگی به انتزاع | کلاس‌های بالادست به جزئیات وابسته نیستند | `Backtester` factoryهای `Forecaster` را می‌گیرد، نه LightGBM را؛ `SnapshotBuilder` لیست builderها را |

سه الگوی طراحی هم فقط همان‌جا که لازم بود آمده‌اند:

* **Template Method** در `Forecaster.predict`: قید <bdi>ŷ ≥ O</bdi> یک‌جا اعمال می‌شود و هر مدل فقط `_predict_total` را
  پیاده می‌کند. هیچ مدلی نمی‌تواند این قید را فراموش کند.
* **Composite** در `SnapshotBuilder`: خروجی هشت builder را کنار هم می‌گذارد و یک جدول می‌سازد.
* **Facade** در `ForecastPipeline`: CLI، تست‌ها و اسکریپت ablation همه از یک نقطه وارد می‌شوند.

{{source:models/base.py#Forecaster}}

## تست‌ها

| فایل | چه چیزی را ثابت می‌کند |
|---|---|
| `test_cube_and_leakage.py` | جمع‌های مکعب با محاسبه‌ی مستقیم برابرند؛ خواندن آینده خطا می‌دهد؛ **داده‌ی آینده‌ی تصادفی هیچ ویژگی‌ای را عوض نمی‌کند**؛ برچسب‌ها بعد از cutoff خالی‌اند |
| `test_metrics_and_backtest.py` | WAPE و bias درست حساب می‌شوند؛ origin هر fold آخرین روز ماه قبل است؛ آموزش فقط برچسب کامل دارد؛ پیش‌بینی هیچ‌وقت کمتر از O نیست |
| `test_calendar.py` | ماه‌های جلالی، روز هفته، تعطیلی‌های رسمی و فاصله تا تعطیلی بعدی (حتی بعد از پایان بازه‌ی داده) |
| `test_calibration.py` | ضریب k کم‌برآوردی ساختگی را پیدا می‌کند؛ بازه‌ی conformal پوشش اسمی دارد |
| `test_docs_sync.py` | این سایت با کد هم‌گام است: هر ویژگی و هر شکل و هر تکه کدی که فصل‌ها نشان می‌دهند واقعاً وجود دارد |

تست‌ها با داده‌ی ساختگی کوچک اجرا می‌شوند و به فایل‌های واقعی نیازی ندارند.

## چیزهایی که عمداً اضافه **نشد**

* **Docker:** هیچ سرویس یا دیتابیسی نداریم و `uv.lock` محیط پایتون را دقیقاً بازتولید می‌کند.
* **Feature store یا orchestrator (مثل Airflow):** یک اجرای batch روی چند میلیون ردیف است و چند دقیقه طول می‌کشد.
* **شبکه‌ی عصبی:** با ۳۲۱ شهر و حدود دو سال داده ارزش پیچیدگی‌اش را ندارد (فصل مدل).
* **کلاس abstract برای چیزی که یک پیاده‌سازی دارد** (مثلاً loader): انتزاع فقط جایی آمده که واقعاً چند پیاده‌سازی دارد.
