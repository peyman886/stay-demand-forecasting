# معماری کد

این فصل نشان می‌دهد کد چطور چیده شده، هر کلاس چه مسئولیتی دارد و چرا این شکل انتخاب شد. دو هدف همه‌ی تصمیم‌ها را
ساختند: **درستی زمانی** (هیچ ویژگی‌ای نتواند آینده را ببیند) و **سادگی** (هیچ لایه‌ای که کاری انجام ندهد).

> **در یک نگاه**
>
> - داده یک‌بار خوانده، چک و به مکعب جست‌وجو تبدیل می‌شود؛ هر ویژگی بعد از آن یک lookup روی مکعب است.
> - هیچ کد ویژگی‌ای خود مکعب را نمی‌بیند، فقط یک «پنجره‌ی as-of» که خواندن آینده را با خطا رد می‌کند؛ نشت داده غیرممکن است، نه فقط نادر.
> - همه‌ی مدل‌ها یک اینترفیس دارند؛ backtest، پیش‌بینی نهایی، گزارش و همین سایت همه از یک اجرا و یک منبع عدد می‌آیند.
> - ۵۳ تابع تست، از جمله تستی که ثابت می‌کند داده‌ی آینده روی هیچ ویژگی‌ای اثر ندارد (حتی ویژگی‌های اختیاری).

## نقشه‌ی پوشه‌ها

```text
stay-demand-forecasting/
├── configs/default.yaml          every parameter (cutoff, folds, features, LightGBM)
├── src/stay_demand_forecasting/
│   ├── config.py                 Settings: immutable dataclasses read from YAML
│   ├── data.py                   CsvDataLoader + DataValidator
│   ├── quality.py                DataQualityAuditor (spikes, lead cut-off, drops, …) + optional SpikeCleaner
│   ├── calendar.py               JalaliMonth, IranCalendar (official holidays)
│   ├── cube.py                   SearchCube + AsOfView  (the anti-leakage core)
│   ├── features.py               the 8 production FeatureBuilders + SnapshotBuilder + LabelBuilder
│   ├── candidate_features.py     9 optional feature groups from the research review (off by default)
│   ├── models/                   Forecaster interface, baselines, LightGBM, ensemble
│   ├── backtest.py               Fold, FoldPlanner, SnapshotStore, Backtester
│   ├── calibration.py            scale calibration + conformal intervals
│   ├── metrics.py                WAPE, bias, breakdown tables
│   ├── explain.py                TreeSHAP importance on the hold-out folds, per horizon
│   ├── evaluation.py             business view of the backtest: level vs shape error, high-demand nights, growth
│   ├── recursive.py              recursive (one-day-ahead) forecasting, for the model study
│   ├── eda.py                    EDA tables for the eda step (shared by the report and this site)
│   ├── geo.py                    province / county by point-in-polygon, city names (display only)
│   ├── pipeline.py               ForecastPipeline: wires the components
│   ├── runner.py                 runs the steps, writes artifacts and outputs
│   ├── reporting/                site JSON, HTML/PDF report, worked example of the features chapter
│   └── cli.py                    the `sdf` command
├── assets/geo/                   province and county boundaries (geoBoundaries, OpenStreetMap, ODbL 1.0)
├── docs/guide/                   the chapters of this site (one markdown file each)
├── scripts/ablation.py           ablation study on the tuning folds
├── scripts/feature_study.py      what each optional feature group adds (tuning folds, seed noise)
├── scripts/cold_start_study.py   forecasting cities the model never trained on (leave-cities-out)
├── scripts/metric_candidates.py  checks behind the business metrics that were dropped (NDCG, Hit@3, …)
├── scripts/model_study.py        modeling alternatives (target, weight, recursive, per-horizon models, strides, …)
├── scripts/cube_benchmark.py     cube lookups vs direct Polars queries, timed and checked equal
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
| `DataValidator` | چک فرض‌های داده؛ اگر یکی غلط باشد اجرا متوقف می‌شود (جز چند شهر تازه که هنوز در `cities.csv` نیستند: کنار گذاشته می‌شوند و هشدار می‌دهند) | `data.py` |
| `DataQualityAuditor`، `SpikeCleaner` | بررسی کیفیت فراتر از شکل داده (جهش‌ها، قطع lead، افت‌ها، شهرهای دیرفعال)؛ پاک‌کردن اختیاری جهش‌های یک‌شهره | `quality.py` |
| `SearchCube` | آرایه‌ی `counts[city, checkin, lead]` و جمع تجمعی آن | `cube.py` |
| `AsOfView` | همان مکعب از دید یک روز؛ خواندن بعد از آن روز خطا می‌دهد | `cube.py` |
| `FeatureBuilder` (هشت زیرکلاس، به‌علاوه‌ی نُه گروه اختیاری) | هر گروه ویژگی یک کلاس؛ گروه‌های اختیاری با اسم در `features.extra_groups` روشن می‌شوند | `features.py`، `candidate_features.py` |
| `SnapshotBuilder` | اجرای همه‌ی builderها برای یک origin و ساختن جدول | `features.py` |
| `LabelBuilder` | چسباندن برچسب R از داده‌ی کامل | `features.py` |
| `Forecaster` و زیرکلاس‌ها | پنج روش ساده و LightGBM پشت یک اینترفیس | `models/` |
| `FoldPlanner`، `Backtester` | ساختن foldها و اجرای آموزش و آزمون هر کدام | `backtest.py` |
| `RemainingScaleCalibrator`، `ConformalIntervals` | ضریب k و بازه‌ی ۸۰ درصدی | `calibration.py` |
| `ForecastPipeline` | سیم‌کشی همه‌ی اجزا؛ یک نقطه‌ی ورود برای CLI و تست | `pipeline.py` |
| `ShapExplainer` | سهم SHAP هر ویژگی روی سطرهای hold-out، کل و به تفکیک افق | `explain.py` |
| `BusinessEvaluator` | نگاه کسب‌وکاری به hold-out: خطای سطح و شکل، شب‌های پرتقاضا، skill، کم و بیش‌برآورد، رشد | `evaluation.py` |
| `RecursiveForecaster`، `RollingCube` | نسخه‌ی بازگشتی برای آزمایش: مدل یک‌روزه که پیش‌بینی هر روز را در کپی مکعب می‌نویسد و جلو می‌رود | `recursive.py` |
| `HorizonBucketForecaster` | نسخه‌ی آزمایشی: یک مدل برای هر گروه افق | `models/ensemble.py` |
| `AdminBoundaries`، `GeoMapper`، `CityNamer` | استان و شهرستان هر شهر با «نقطه در چندضلعی»، اسم از نزدیک‌ترین شهر همان شهرستان، پرچم مختصاتی که با کد استان نمی‌خواند | `geo.py` |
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
| `test_cube_and_leakage.py` | جمع‌های مکعب با محاسبه‌ی مستقیم برابرند؛ خواندن آینده خطا می‌دهد؛ **داده‌ی آینده‌ی تصادفی هیچ ویژگی‌ای را عوض نمی‌کند**؛ برچسب‌ها بعد از cutoff خالی‌اند؛ همین تست برای ویژگی‌های اختیاری هم |
| `test_metrics_and_backtest.py` | WAPE و bias درست حساب می‌شوند؛ origin هر fold آخرین روز ماه قبل است؛ آموزش فقط برچسب کامل دارد؛ پیش‌بینی هیچ‌وقت کمتر از O نیست؛ مقدارهای SHAP دقیقاً پیش‌بینی را می‌سازند و سهم‌ها جمعشان یک است |
| `test_calendar.py` | ماه‌های جلالی، روز هفته، تعطیلی‌های رسمی و فاصله تا تعطیلی بعدی (حتی بعد از پایان بازه‌ی داده) |
| `test_calibration.py` | ضریب k کم‌برآوردی ساختگی را پیدا می‌کند؛ بازه‌ی conformal پوشش اسمی دارد |
| `test_model_variants.py` | کپی مکعبِ روش بازگشتی آینده را فراموش می‌کند و هر روز تازه در lead درست می‌نشیند؛ برچسب «فردا» درست است؛ مدل هر گروه افق فقط سطرهای خودش را می‌بیند؛ هدف y هیچ‌وقت کمتر از O پیش‌بینی نمی‌کند؛ هدف نرمال‌شده هر برگ را «سهمی از base» می‌خواند و هدف خام «تعداد جست‌وجو» |
| `test_geo_and_quality.py` | ray casting با قاعده‌ی زوج و فرد (حتی با سوراخ)، فاصله تا مرز، ساده‌سازی مرز؛ تکه‌های هم‌نام یکی می‌شوند و درز بینشان مرز نیست؛ شهر نزدیک مرز از شهر استان دیگر جدا می‌شود و اسم هیچ‌وقت از آن طرف مرز شهرستان نمی‌آید؛ چهار جای معروف روی مرزهای واقعی (آذرشهر در آذربایجان شرقی، پردیس)؛ جهش ربات از رویداد جدا می‌شود و فقط جهش ربات پاک می‌شود؛ برآورد جست‌وجوهای بعد از lead ۵۹ از یک دنباله‌ی هندسی |
| `test_evaluation.py` | خطای سطح و شکل WAPE را درست تقسیم می‌کنند (پیش‌بینی دو برابر فقط خطای سطح دارد، پیش‌بینی صاف فقط خطای شکل)؛ شب‌های پرتقاضا به سطح حساس نیستند؛ کم و بیش‌برآورد همان <bdi>(WAPE ∓ bias)/2</bdi> و اختلاف رشدها همان <bdi>bias × (1 + g)</bdi> است |
| `test_new_city.py` | شهری که مدل ندیده کرش نمی‌کند: چند شهر بدون مشخصات در `cities.csv` با هشدار کنار گذاشته می‌شوند ولی فایل شهرهای خراب اجرا را متوقف می‌کند؛ شناسه‌ی شهرِ دیده‌نشده همان شاخه‌ی «شناسه‌ی گم‌شده» را می‌رود؛ شهر بدون هیچ تاریخچه پیش‌بینی محدود و نزدیک صفر می‌گیرد |
| `test_report_math.py` | فرمول‌های گزارش: LaTeX قالب به MathML تبدیل می‌شود (کلاه واقعی، حد جمع زیر Σ)، پرایم دوبار بالا نمی‌رود، پرانتز کنار فرمول در یک خط می‌ماند و بقیه‌ی صفحه دست نمی‌خورد؛ تاریخ‌های گزارش جلالی‌اند |
| `test_report_charts_fa.py` | نمودارهای گزارش: رقم و درصد و عدد بزرگ فارسی، تیک‌های گرد، نمودار SVG معتبر بدون رقم لاتین، محور ماه‌ها با نام هر سال یک بار، و شکلی که هم‌عرض نمودارش است |
| `test_docs_sync.py` | این سایت با کد هم‌گام است: هر ویژگی و هر شکل و هر تکه کدی که فصل‌ها نشان می‌دهند واقعاً وجود دارد، و هر منبعی که گزارش ارجاع می‌دهد در صفحه‌ی واژه‌نامه و منابع هم آمده |

تست‌ها با داده‌ی ساختگی کوچک اجرا می‌شوند و به فایل‌های داده نیازی ندارند (فقط فایل‌های مرز، که خودشان در مخزن‌اند).

## چیزهایی که عمداً اضافه **نشد**

* **Docker:** هیچ سرویس یا دیتابیسی نداریم و `uv.lock` محیط پایتون را دقیقاً بازتولید می‌کند.
* **Feature store یا orchestrator (مثل Airflow):** یک اجرای batch روی چند میلیون ردیف است و چند دقیقه طول می‌کشد.
* **شبکه‌ی عصبی:** با ۳۲۱ شهر و حدود دو سال داده ارزش پیچیدگی‌اش را ندارد (فصل مدل).
* **کلاس abstract برای چیزی که یک پیاده‌سازی دارد** (مثلاً loader): انتزاع فقط جایی آمده که واقعاً چند پیاده‌سازی دارد.
