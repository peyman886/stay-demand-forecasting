# راهنمای پژوهشی حل تسک Demand Forecasting جست‌وجوی اقامتگاه برای (شهر، تاریخ ورود) در آذر ۱۴۰۴

بهترین راه برای حل این تسک این است که آن را یک مسئله‌ی «تکمیل booking curve» یا pickup forecasting ببینید، نه یک سری زمانی ساده: برای هر (شهر، check-in) در آذر ۱۴۰۴، بخشی از تقاضا تا ۳۰ آبان در فایل evaluation دیده شده و فقط «جست‌وجوهای باقی‌مانده» باید پیش‌بینی شود. مسیر پیشنهادی از baseline‌های pickup شروع می‌شود و به یک مدل global از نوع LightGBM روی سطرهای (city, checkin, cutoff) می‌رسد که «باقی‌مانده» را با objective از نوع L1 یا Tweedie پیش‌بینی می‌کند، با backtest‌ای که دقیقاً سناریوی «پیش‌بینی ماه M با داده تا روز آخر ماه M−1» را شبیه‌سازی کند، و خروجی نهایی در سطح شهر (بدون خوشه‌بندی یا با حداقل خوشه‌بندی) تحویل شود.

## TL;DR
- **قاب درست مسئله:** هدف = جست‌وجوهای مشاهده‌شده تا ۳۰ آبان (از evaluation.csv) + pickup باقی‌مانده. ادبیات revenue management هتل‌ها (Weatherford & Kimes 2003؛ Haensel & Koole 2011) و رقابت Recruit Restaurant در Kaggle نشان می‌دهد ترکیب «داده‌ی پیشاپیش (on-the-books)» با الگوی تاریخی/فصلی از هر کدام به‌تنهایی بهتر است.
- **مدل پیشنهادی:** سه لایه بسازید و همه را در یک backtest مشترک مقایسه کنید: (۱) seasonal naive و multiplicative/additive pickup، (۲) ترکیب وزن‌دار pickup و آنالوگ سال قبل، (۳) LightGBM global با ویژگی‌های curve، تقویم جلالی/قمری و جغرافیا؛ چون WAPE میانه را پاداش می‌دهد، objective از نوع L1 یا Tweedie و یک ضریب کالیبراسیون bias روی backtest توصیه می‌شود.
- **پرهیز از leakage و aggregation:** هر feature و هر آماره‌ی شهری/خوشه‌ای فقط با log_date ≤ cutoff ساخته شود، برچسب‌ها فقط از curveهای کامل بیایند، و چون WAPE روی خوشه‌ها خطاها را مکانیکی خنثی می‌کند (و جریمه دارد)، خروجی را در سطح شهر بدهید و information sharing را از طریق مدل global انجام دهید، نه از طریق تجمیع خروجی.

## ۱. قاب‌بندی مسئله: چطور باید به آن نگاه کرد؟

### ۱.۱ واقعیت‌های تقویمی که باید در کد assert شوند
| مورد | تاریخ |
|---|---|
| ۳۰ آبان ۱۴۰۴ (cutoff) | جمعه ۲۱ نوامبر ۲۰۲۵ |
| ۱ آذر ۱۴۰۴ تا ۳۰ آذر ۱۴۰۴ | شنبه ۲۲ نوامبر تا یکشنبه ۲۱ دسامبر ۲۰۲۵ (۳۰ روز)\[1\]\[2\] |
| آذر ۱۴۰۳ (کبیسه بودن ۱۴۰۳) | ۲۱ نوامبر تا ۲۰ دسامبر ۲۰۲۴ |
| آذر ۱۴۰۲ | ۲۲ نوامبر تا ۲۱ دسامبر ۲۰۲۳ |
| تعطیل رسمی آذر ۱۴۰۴ | دوشنبه ۳ آذر = ۲۴ نوامبر ۲۰۲۵ (شهادت حضرت فاطمه، ۳ جمادی‌الثانی)\[3\]\[4\] |
| تعطیل رسمی آذر ۱۴۰۳ | پنجشنبه ۱۵ آذر = ۵ دسامبر ۲۰۲۴\[5\]\[6\]\[7\]\[8\] |
| تعطیل رسمی آذر ۱۴۰۲ | یکشنبه ۲۶ آذر = ۱۷ دسامبر ۲۰۲۳\[9\] |
| شب یلدا | ۳۰ آذر (۲۱ دسامبر ۲۰۲۵، یکشنبه)\[1\] |

نکته‌ها:
- دقت کنید که یک سایت تبدیل تاریخ (vercalendario) به‌اشتباه ۱ آذر ۱۴۰۴ را ۲۱ نوامبر نوشته بود؛ منابع دیگر (Wikipedia و emrooz.app) بازه‌ی ۲۲ نوامبر تا ۲۱ دسامبر را تأیید می‌کنند.\[1\]\[4\]\[10\] تبدیل را با کتابخانه (jdatetime یا persiantools) انجام دهید و برای این چند تاریخ تست بنویسید.
- چون تعطیلی‌های قمری هر سال حدود ۱۱ روز جابه‌جا می‌شوند، «همان روز آذر سال قبل» از نظر تعطیلات معادل نیست: تعطیلی آذر از ۲۶ آذر (۱۴۰۲) به ۱۵ آذر (۱۴۰۳) و سپس به ۳ آذر (۱۴۰۴) رفته است.\[8\]\[11\]\[12\] آنالوگ سال قبل باید با weekday و فاصله تا تعطیلی هم‌تراز شود.
- lead time در زمان پیش‌بینی: L = checkin − ۲۱ نوامبر؛ از ۱ (برای ۱ آذر) تا ۳۰ (برای ۳۰ آذر). یعنی برای اوایل آذر بیشتر curve دیده شده و برای اواخر آذر بخش بزرگ‌تری ناشناخته است.

### ۱.۲ تجزیه‌ی هدف
برای هر شهر c و تاریخ ورود t و cutoff τ:

y(c,t) = O(c,t,τ) + R(c,t,τ)

که O مجموع جست‌وجوهای log_date ≤ τ (معلوم، از evaluation.csv) و R مجموع جست‌وجوهای بعد از τ (مجهول، شامل جست‌وجوهای روز ورود و حتی بعد از آن) است. این دقیقاً ساختار «reservations on hand + pickup» در revenue management هتل‌هاست.\[13\] Weatherford & Kimes (International Journal of Forecasting, 2003) روش‌ها را سه خانواده می‌دانند: historical (فقط تاریخچه‌ی totalها)، advanced booking (فقط curve جاری، مثل pickup) و combined (رگرسیون یا میانگین وزن‌دار هر دو).\[14\]\[15\] در داده‌ی Choice Hotels روش‌های pickup و رگرسیون کمترین خطا را داشتند و در داده‌ی Marriott، exponential smoothing، pickup و moving average مقاوم‌ترین بودند.\[16\]

### ۱.۳ سه فرمول‌بندی هدف و انتخاب پیشنهادی
| فرمول‌بندی | مزیت | ایراد |
|---|---|---|
| پیش‌بینی total مستقیم | ساده | اطلاعات O را هدر می‌دهد مگر به‌عنوان feature |
| پیش‌بینی ratio = y/O (multiplicative pickup) | برای شهرهای پرحجم و L کوچک عالی | وقتی O صفر یا کوچک است ناپایدار و منفجر می‌شود |
| پیش‌بینی R (باقی‌مانده) و جمع با O | خطا فقط روی بخش مجهول؛ همیشه y ≥ O | نیاز به ساخت دقیق نمونه‌ها برای هر cutoff |

پیشنهاد: هدف مدل ML را R قرار دهید (یا total با O به‌عنوان قوی‌ترین feature)، و در baseline‌ها هر دو نسخه‌ی additive و multiplicative را بسنجید. هشدار تجربی از صنعت: AirDNA گزارش کرده که در سال ۲۰۲۶ pacing جلوتر از سال قبل در افق ۱۸۰ روز (+۸٫۴٪) به رشد واقعی بسیار کمتری (+۱٫۳٪) منجر شد، چون پنجره‌ی رزرو طولانی‌تر شده بود؛\[17\] یعنی وقتی رفتار lead time عوض می‌شود، multiplicative pickup در افق‌های بلند بیش‌برآورد می‌کند. در افق‌های چندهفته‌ای این خطا کوچک‌تر است، که با افق ۱ تا ۳۰ روزه‌ی این تسک سازگار است.\[17\]

### ۱.۴ افق‌های چندگانه (۱ تا ۳۰ روز)
- گزینه‌ی A: یک مدل واحد با lead time به‌عنوان feature (ساده، داده‌ی بیشتر برای هر افق).
- گزینه‌ی B: مدل جدا برای هر افق یا هر bucket (مثلاً ۱–۷، ۸–۱۴، ۱۵–۳۰). برنده‌ی Corporación Favorita برای هر horizon یک مدل جدا آموزش داد و در Recruit هم برخی تیم‌ها همین کار را کردند (به گزارش Bojer & Meldgaard، راه‌حل نفر پنجم در مجموع ۴۲ مدل داشت و نفر یازدهم به‌عنوان مصالحه برای هر هفته یک مدل، یعنی ۶ مدل، آموزش داد)؛ اما مرور Bojer & Meldgaard نشان می‌دهد همه‌ی تیم‌های برتر این کار را نکردند و سود آن در مقابل افزایش تعداد مدل‌ها لزوماً چشمگیر نبوده است.
- پیشنهاد: با گزینه‌ی A شروع کنید و اگر خطای per-lead-time نشان داد مدل در افق‌های بلند bias دارد، مدل‌های bucket‌شده را امتحان کنید.

### ۱.۵ متریک WAPE چه چیزی را دیکته می‌کند
- WAPE = Σ|ŷ−y| / Σy همان نسبت MAD/Mean است که Kolassa & Schütz (2007) معرفی کردند؛ Rob Hyndman تصریح می‌کند که بهینه‌سازی WAPE به پیش‌بینی میانه (median) منجر می‌شود، نه میانگین.\[18\]
- WAPE تحت سلطه‌ی (شهر، تاریخ)های پرحجم است؛ خطای چند شهر بزرگ (احتمالاً تهران‌محور، شمال و مشهد) از مجموع صدها شهر کوچک مهم‌تر است. پس وقت مهندسی را روی شهرهای پرحجم بگذارید.
- loss: L1 (objective='l1' یا quantile با α=0.5) مستقیماً با WAPE هم‌راستاست؛ Tweedie/Poisson برای شمارش‌های صفرزیاد پایدارتر است\[19\]\[20\] ولی میانگین را تخمین می‌زند (که در توزیع‌های چوله بالاتر از میانه است). هر دو را در backtest مقایسه کنید.
- مستندات AutoGluon هشدار می‌دهد که کمینه‌کردن MAE/WAPE به‌تنهایی می‌تواند under-forecasting مزمن را پاداش دهد؛ بنابراین bias کل (Σŷ/Σy) را هم گزارش کنید.\[21\]
- log-transform: آموزش روی log1p با L2 و برگرداندن با expm1 تقریباً میانه را می‌دهد (نه میانگین)، که برای WAPE بد نیست؛ ولی آن را با یک ضریب مقیاس سراسری که روی backtest تنظیم شده کالیبره کنید.

### ۱.۶ trade-off تجمیع (aggregation)
WAPE در سطح خوشه |Σŷ − Σy| را حساب می‌کند و خطاهای مثبت و منفی شهرهای داخل خوشه یکدیگر را خنثی می‌کنند؛ پس تجمیع WAPE را «مکانیکی» کم می‌کند و دقیقاً به همین دلیل جریمه می‌شود. Weatherford, Kimes & Scott (2001) هم در هتل‌ها نشان دادند پیش‌بینی کاملاً disaggregated از بهترین پیش‌بینی aggregated بهتر بود.\[22\] نتیجه: اشتراک اطلاعات بین شهرها را در **ورودی مدل** انجام دهید (مدل global، ویژگی‌های استانی/ملی، target encoding امن)، نه در **خروجی**.

## ۲. EDA مخصوص این ساختار داده
1. **سلامت داده:** بازه‌ی log_date و checkin، روزهای log_date گمشده (outage لاگ یا قطعی اینترنت)، رکوردهای تکراری، search_count منفی/صفر، شهرهای بدون metadata یا metadata بدون داده، و هم‌پوشانی search_data با evaluation.csv (آیا رکوردهای آذر ۱۴۰۴ در هر دو هست؟ دوباره‌شماری نکنید).
2. **توزیع هدف:** توزیع total per (city, checkin)، سهم صفرها، long tail شهرها، منحنی Lorenz یا سهم top-10/top-20 شهر از کل جست‌وجو. این مستقیماً تعیین می‌کند WAPE به کدام شهرها حساس است.
3. **booking/search curve:** توزیع lead time = checkin − log_date (شامل مقادیر منفی یعنی جست‌وجو بعد از تاریخ ورود)، منحنی تجمعی «درصد total دیده‌شده تا L روز مانده» برای کل، برای شهرهای بزرگ، برای فصل‌ها و برای weekdayها. سؤال کلیدی: در L=۱ و L=۳۰ به‌طور معمول چند درصد total دیده شده است؟
4. **heatmap مثلثی:** ماتریس log_date × checkin (برای کل کشور و چند شهر بزرگ)؛ spikeهای افقی (روزهای خاص log با حجم غیرعادی، مثل کمپین یا bot) و عمودی (تاریخ ورود خاص مثل تعطیلات) را نشان می‌دهد.
5. **فصلی بودن و رشد:** total روزانه بر حسب تاریخ ورود برای کل کشور با محور ماه‌های جلالی؛ مقایسه‌ی آذر ۱۴۰۲، آذر ۱۴۰۳ و بخش مشاهده‌شده‌ی آذر ۱۴۰۴؛ نرخ رشد YoY پلتفرم به تفکیک ماه.
6. **مقایسه‌ی «هم‌lead»:** O(c,t,L) برای آذر ۱۴۰۴ را با مقدار O در همان L برای آذر ۱۴۰۳ مقایسه کنید (pace YoY). این مهم‌ترین نمودار گزارش است چون مستقیماً نشان می‌دهد امسال جلوتر یا عقب‌تر از سال قبل هستیم.
7. **اثر روز هفته:** در ایران آخر هفته جمعه است و پنجشنبه نیمه‌تعطیل؛ انتظار می‌رود check-inهای پنجشنبه (و چهارشنبه شب) بیشترین تقاضا را داشته باشند. این را به تفکیک شهرهای «تفریحی» (شمال، کویر، جزایر جنوب) و «شهری» ببینید.
8. **تعطیلات و bridge days:** اثر تعطیلات رسمی و تعطیلی‌های اضطراری (آلودگی هوا، صرفه‌جویی انرژی) بر curve؛ آیا اثر در lead time کوتاه ظاهر می‌شود؟
9. **شکست ساختاری:** ژوئن ۲۰۲۵ (جنگ ۱۲ روزه و قطع اینترنت)، و افت عمومی گردشگری داخلی در ۱۴۰۴ (بخش ۹).
10. **جغرافیا:** نقشه‌ی شهرها با lat/long، اندازه‌ی نقطه = حجم؛ آیا curveها بر اساس استان یا اقلیم (خزر، کویر، خلیج فارس) شبیه‌اند؟
11. **جست‌وجوی بعد از check-in:** سهم جست‌وجوهای log_date ≥ checkin از total؛ اگر قابل توجه است، تعریف «curve کامل» باید پنجره‌ی پس از ورود را هم پوشش دهد.

## ۳. Preprocessing
- **تبدیل تاریخ:** پارس کردن همه‌ی تاریخ‌ها به Gregorian date، افزودن ستون‌های جلالی (سال، ماه، روز) با jdatetime یا persiantools، و تاریخ قمری با یک کتابخانه‌ی Hijri (مثل hijri-converter یا convertdate) برای ساخت تعطیلات مذهبی. ترجیحاً جدول تعطیلات رسمی ۱۴۰۲ تا ۱۴۰۴ را دستی و از تقویم رسمی وارد کنید، چون تقویم رسمی ایران بر رؤیت هلال است و ممکن است با الگوریتم‌ها یک روز اختلاف داشته باشد.
- **صفرهای ضمنی:** صورت مسئله می‌گوید ردیف گمشده یعنی صفر. شبکه‌ی کامل (city × checkin) را برای هدف بسازید و برای features تجمعی (city × checkin × lead time) را فقط تا حدی که لازم است بسازید (حجم را کنترل کنید).
- **تجمیع تکراری‌ها:** groupby روی (log_date, city, checkin) و sum.
- **کلیدهای lead time:** lead = checkin − log_date؛ مقادیر منفی را نگه دارید (بخشی از هدف‌اند) ولی جدا آنالیز کنید. یک «پنجره‌ی حداکثر» تعریف کنید: L_max برای ساخت features (مثلاً ۹۰ روز قبل) و یک پنجره‌ی پس از ورود (مثلاً تا ۳۰ روز بعد) برای کامل‌شدن برچسب، و با EDA توجیهش کنید.
- **right-censoring برچسب‌ها:** در search_data، check-inهایی که به cutoff داده نزدیک‌اند هنوز curve کامل ندارند. برای برچسب «total» فقط check-inهایی را استفاده کنید که پنجره‌ی پس از ورودشان قبل از آخرین log_date بسته شده است. مثلاً اگر آخرین log_date همان ۳۰ آبان باشد، check-inهای آبان ۱۴۰۴ برچسب کامل ندارند؛ ولی همچنان برای هدف‌های جزئی (pickup بین دو lead مشخص که هر دو دیده شده‌اند) قابل استفاده‌اند.
- **outlier:** spikeهای log_date (مثلاً روزی که حجم کل کشور چند برابر میانه‌ی rolling است) را با روش‌های robust (median/MAD) شناسایی کنید؛ برای features winsorize کنید، ولی هدف backtest را دست نزنید مگر مطمئن باشید bot است، و تصمیم را در گزارش مستند کنید.
- **شهرهای جدید یا کم‌داده:** fallback سلسله‌مراتبی: شهر → استان → کل کشور (همان کاری که Bojer & Meldgaard برای benchmark‌های Kaggle انجام دادند).\[23\] شهرهایی که در cities.csv هستند ولی هیچ جست‌وجویی ندارند هم باید در results.csv بیایند (با پیش‌بینی ۰ یا مقدار حداقلی).

## ۴. Feature Engineering
سطر آموزشی = (city, checkin, cutoff τ) با lead L = checkin − τ. برای افزایش داده، τ را فقط آخر ماه‌ها نگیرید؛ هر روز (یا هر چند روز) را cutoff بگیرید و L را ۱ تا ۳۰ نگه دارید تا توزیع آموزش با آزمون یکسان باشد.

**الف) ویژگی‌های curve جاری (قوی‌ترین گروه):**
- O(c,t,τ): تجمعی تا cutoff؛ و تفکیک آن در bucketهای lead (مثلاً L..L+6، L+7..L+13، L+14..L+29، بیشتر).
- velocity: جست‌وجوهای ۳، ۷ و ۱۴ روز آخر قبل از τ برای همان (c,t)؛ شتاب = نسبت ۷ روز اخیر به ۷ روز قبل از آن.
- pace YoY: O(c,t,τ) تقسیم بر O در همان lead برای تاریخ آنالوگ سال قبل.
- برآورد pickup کلاسیک به‌عنوان feature: O / F̂(L) که F̂ نسبت تکمیل تاریخی در lead L برای همان شهر (یا استان یا کشور با shrinkage) است. (این «stacking» یک روش کلاسیک داخل مدل ML است.)

**ب) ویژگی‌های تاریخی شهر (فقط با داده‌ی ≤ τ):**
- total نهایی همان شهر برای check-inهای ۷، ۱۴ و ۲۸ روز قبل که curve کامل دارند (lagهای «کامل‌شده»)، میانگین rolling و میانه.
- آنالوگ سال قبل: total نهایی همان شهر در همان روز جلالی سال قبل و در همان weekday نزدیک (±۳ روز)، به‌علاوه‌ی نرخ رشد YoY اخیر شهر/استان/کشور.
- شکل curve شهر: نسبت تکمیل تاریخی در L=۱، ۷، ۱۴، ۳۰ (برای شهرهای کم‌داده با shrinkage به استان).

**ج) سیگنال‌های cross-city:**
- O و velocity در سطح استان و کشور برای همان checkin؛ momentum ملی (کل جست‌وجوهای ۷ روز اخیر نسبت به سال قبل). این همان «borrow strength» است که Airbnb در پست «When history fails you, borrow from geography» توصیف می‌کند.\[24\]

**د) تقویم:**
- weekday ورود، is_thursday/is_friday، ماه و روز جلالی، روز در سال.
- تعطیلات رسمی (شمسی و قمری) و ویژگی‌های «فاصله تا/از نزدیک‌ترین تعطیلی» و «طول بلوک تعطیلی» (تعطیلی دوشنبه ۳ آذر ۱۴۰۴ با یکشنبه، یک bridge day بالقوه می‌سازد). ترفند Recruit: تعطیلی را مثل جمعه و روز قبلش را مثل پنجشنبه رمزگذاری کنید (در ژاپن: تعطیل = شنبه و روز قبل = جمعه)؛\[23\]\[25\]\[26\] به گزارش Bojer & Meldgaard، چند تیم برتر پس از رقابت ارزیابی کردند که این ترفند «significant performance boost» داد، هرچند برای بردن رقابت لازم نبود.
- یلدا (۳۰ آذر)، و ایام مذهبی غیرتعطیل (مثل دهه‌ی فاطمیه) به‌عنوان flag.

**ه) جغرافیا و متادیتا:**
- lat, long، province_code (به‌صورت categorical در LightGBM)، فاصله تا تهران و تا نزدیک‌ترین کلان‌شهر، flag مناطق (استان‌های خزری، جنوب و جزایر، کویر)، و در صورت تمایل خوشه‌ی جغرافیایی به‌عنوان feature (نه خروجی).
- target encoding شهر فقط به‌صورت time-aware (میانگین total در ۹۰ یا ۳۶۵ روز قبل از τ)، هرگز روی کل دوره.

**و) خود lead time** و تعامل آن با weekday و حجم شهر.

**ز) داده‌ی بیرونی (اختیاری):** آب‌وهوا و تعطیلی‌های اضطراری. Bojer & Meldgaard در جمع‌بندی رقابت‌های Kaggle نوشته‌اند متغیرهایی که خودشان باید پیش‌بینی شوند (آب‌وهوا و متغیرهای کلان اقتصادی) «حتی با در دسترس بودن مقادیر واقعی» سود معناداری نداشتند، در حالی که تعطیلات و رویدادها پرسود بودند. تعطیلی‌های اضطراری (مثلاً آلودگی هوا) معمولاً یک تا دو روز قبل اعلام می‌شوند،\[27\]\[28\] پس در ۳۰ آبان قابل دانستن نیستند و استفاده از آن‌ها برای آذر ۱۴۰۴ leakage است؛ فقط در تحلیل خطا و برای پاک‌سازی backtest سال‌های قبل کاربرد دارند.

## ۵. مسیر مدل‌سازی پیشنهادی (از baseline تا پیشرفته)
| مرحله | روش | نقش |
|---|---|---|
| B0 | Seasonal naive: total آنالوگ سال قبل (هم‌تراز weekday) × رشد YoY | مرجع حداقلی |
| B1 | Additive pickup: ŷ = O + میانگین تاریخی pickup از L تا انتها | baseline کلاسیک RM |
| B2 | Multiplicative pickup: ŷ = O / F̂(L) با shrinkage شهر→استان→کشور | معمولاً قوی برای L کوچک |
| B3 | Combined: ŷ = w(L, حجم)·B2 + (1−w)·B0، با w تخمینی در backtest | «combined» در Weatherford & Kimes |
| M1 | LightGBM global، هدف R، objective L1 یا Tweedie، features بخش ۴ | مدل اصلی |
| M2 | Ensemble ساده (میانگین M1 با B3، یا L1 و Tweedie) | کاهش واریانس |
| C | کالیبراسیون: ضریب مقیاس سراسری یا per-lead-bucket روی backtest | تصحیح bias |

نکات:
- **Classical در برابر advanced pickup:** در pickup کلاسیک فقط curveهای کامل در برآورد استفاده می‌شوند؛ advanced pickup از curveهای ناقص هم استفاده می‌کند (Zakhary و همکاران).\[29\] در این داده، advanced نسخه به شما اجازه می‌دهد از check-inهای آبان ۱۴۰۴ برای برآورد pickup در leadهای کوتاه استفاده کنید، که برای ثبت آخرین تغییرات رفتار مهم است.
- **روش‌های curve-based پیشرفته:** Haensel & Koole (2011) با SVD روی پروفایل‌های booking و به‌روزرسانی پویا (penalized least squares) curve را کامل می‌کنند؛ Contessi و همکاران (2024) curveها را با PCA خوشه‌بندی و سپس additive pickup را اعمال می‌کنند؛ و Aastveit, Lenkoski & Thorarinsdottir روی ۵۰۰ بازار short-term rental (داده‌ی Wheelhouse) مدل double PCA را پیشنهاد دادند.\[13\]\[30\]\[31\]\[32\] نکته‌ی جالب برای افق شما: در همان مقاله در افق ۳۰ روزه Holt (با IQD برابر ۰٫۰۴۶) از مدل‌های PCA (۰٫۰۶۳) بهتر بود و برتری PCA از افق ۶۰ روز به بعد ظاهر شد؛\[30\] یعنی برای افق کوتاه این تسک، روش‌های ساده‌ی مبتنی بر curve جاری بسیار رقابتی‌اند.
- **ETS/Prophet/SARIMA روی totalهای روزانه:** فقط به‌عنوان مؤلفه‌ی historical (B0) مفیدند و O را نادیده می‌گیرند. در Kaggle، روش‌های محلی سری زمانی در چهار رقابت آخر (Rossmann به بعد) از روش‌های global ML عقب ماندند.\[23\]
- **Deep learning (N-BEATS, TFT, DeepAR):** با حدود دو سال داده و چند صد شهر، احتمالاً ارزش پیچیدگی ندارد. در Recruit (با داده‌ای بیش از صد برابر کوچک‌تر از Wikipedia و Favorita) شبکه‌ها عمدتاً تنوع ensemble را افزایش دادند و به گزارش Bojer & Meldgaard مدل‌های RNN/CNN در رتبه‌های ۲۱، ۲۳ و ۲۵ حدود ۲٪ از نفر اول بدتر بودند، در حالی که یک Kalman filter ساده با تنها ۲٫۴٪ فاصله از نفر اول رتبه‌ی ۳۳ را گرفت.
- **Intermittent demand (Croston/TSB):** برای شهرهای خیلی کم‌حجم قابل استفاده است، ولی سهم آن‌ها در WAPE ناچیز است؛ یک fallback ساده (میانگین سلسله‌مراتبی × شکل weekday) کافی است.
- **Hierarchical reconciliation:** اگر جداگانه برای کشور/استان/شهر پیش‌بینی می‌سازید، با BottomUp، TopDown یا MinTrace (کتابخانه‌ی Nixtla hierarchicalforecast) آن‌ها را coherent کنید.\[33\]\[34\] کاربرد عملی: پیش‌بینی کل کشور برای هر روز آذر معمولاً دقیق‌تر است و می‌تواند سطح کل پیش‌بینی‌های شهری را تصحیح کند (top-down scaling)؛ این بدون تجمیع خروجی، bias سطح کل را کم می‌کند.
- **Trend:** درخت‌ها trend را extrapolate نمی‌کنند؛ برنده‌ی Rossmann برای این مشکل از یک ridge regression برای تعدیل trend استفاده کرد.\[23\] معادل آن در این تسک: هدف را نسبی تعریف کنید (R نسبت به سطح اخیر شهر) یا feature رشد YoY بدهید.

## ۶. Validation و چک‌لیست Data Leakage

### ۶.۱ طراحی backtest
- **شبیه‌سازی دقیق تولید:** برای هر fold، cutoff = آخرین روز ماه جلالی M−1 و هدف = همه‌ی check-inهای ماه M. foldهای پیشنهادی: آذر ۱۴۰۳ (مهم‌ترین، چون همان فصل است)، آذر ۱۴۰۲ (اگر داده‌ی کافی قبل از آن هست)، و ماه‌های اخیر مثل شهریور و مهر ۱۴۰۴ (برای ثبت رفتار جدید). Hyndman این را «evaluation on a rolling forecasting origin» می‌نامد.\[35\]\[36\]
- **expanding window:** مدل هر fold فقط با داده‌ی ≤ cutoff همان fold آموزش ببیند (شامل تنظیم hyperparameterها و انتخاب features).
- **K-fold تصادفی ممنوع:** سطرهای یک check-in در cutoffهای مختلف و check-inهای مجاور به هم وابسته‌اند؛ split تصادفی خطا را به‌شدت خوش‌بینانه می‌کند.
- **گزارش‌دهی:** WAPE کل، WAPE per lead time (۱ تا ۳۰)، per weekday، per city tier (top-10، میانه، tail)، bias کل، و مقایسه با B0 تا B3. Bojer & Meldgaard (arXiv:2009.07701، جدول ۲) نشان دادند خطای نسبی نفر اول در برابر benchmark ساده در Rossmann ۰٫۲۶، در Favorita ۰٫۴۰، در Walmart Stormy Weather ۰٫۷۰ و در Recruit، Walmart Store Sales و Wikipedia (در برابر naive) ۰٫۷۳ بود، یعنی بهبود بیش از ۲۵٪ و تا ۷۴٪؛ پس جدول «بهبود نسبت به baseline» را حتماً بیاورید.

### ۶.۲ چک‌لیست leakage
1. هر feature فقط از رکوردهای log_date ≤ τ ساخته شود؛ حتی «total نهایی check-inهای گذشته» فقط اگر curve آن‌ها تا τ کامل شده باشد.
2. برچسب‌های total فقط از curveهای کامل؛ در غیر این صورت مدل یاد می‌گیرد total را کم برآورد کند (censoring bias).
3. target encoding، میانگین‌های شهری، نسبت‌های تکمیل F̂(L) و آمار رشد برای هر fold دوباره و فقط با داده‌ی قبل از cutoff محاسبه شوند.
4. خوشه‌بندی (اگر هست) در هر fold فقط روی داده‌ی قبل از cutoff fit شود.
5. scaler/normalizer و انتخاب feature فقط روی train هر fold fit شوند.
6. evaluation.csv: محتوای آن (log_date ≤ ۳۰ آبان) برای features مشروع است، ولی هدف نیست؛ مطمئن شوید هیچ‌جا O را به‌جای y به‌عنوان برچسب استفاده نمی‌کنید، و رکوردهای آن را با search_data دوباره‌شماری نمی‌کنید.
7. اطلاعات تقویمی آینده (تعطیلات رسمی) مجاز است چون از قبل معلوم است؛ ولی تعطیلی‌های اضطراری، رویدادهای بعد از cutoff و ضرایب کالیبراسیونی که روی خود آذر ۱۴۰۴ تنظیم شوند leakage هستند.
8. hyperparameter tuning روی همان foldی که گزارش می‌دهید نتیجه را خوش‌بینانه می‌کند؛ یک fold آخر (مثلاً مهر ۱۴۰۴) را به‌عنوان holdout نهایی دست‌نخورده نگه دارید.
9. ویژگی‌های «روز هفته‌ی log_date» یا «حجم کشور در روز log» برای روزهای بعد از τ استفاده نشوند.

## ۷. استراتژی خوشه‌بندی/تجمیع
- **موضع پیشنهادی:** خروجی در سطح شهر (cluster_code = city_code) و ارائه‌ی clusters.csv فقط در صورتی که واقعاً لازم شد. دلیل: WAPE وزن‌دار به حجم است، پس شهرهای کوچک (تنها جایی که تجمیع واقعاً کمک می‌کند) تأثیر ناچیزی در WAPE دارند، در حالی که جریمه‌ی تجمیع احتمالاً به تعداد یا سهم شهرهای تجمیع‌شده بستگی دارد.
- **اگر تجمیع می‌کنید:** فقط شهرهای خیلی کم‌حجم (مثلاً با میانه‌ی total روزانه‌ی صفر یا نزدیک صفر در آذرهای گذشته) و فقط درون یک استان یا خوشه‌ی جغرافیایی واحد؛ معیار خوشه‌بندی را شباهت شکل curve و فصلی بودن (نه فقط lat/long) قرار دهید (مشابه Contessi و همکاران و رویکرد Airbnb که listingهای هم‌خوشه را دارای «demand profile مشترک» و توزیع lead time مشابه می‌داند و توزیع lead time هر خوشه را Gamma مدل می‌کند).\[13\]\[37\]
- **گزارش منحنی trade-off:** WAPE را برای چند سطح تجمیع (۰ خوشه، فقط tail، استانی) روی backtest نشان دهید و نشان دهید که بهبود حاصل از تجمیع عمدتاً مکانیکی است. این تحلیل خودش امتیاز بالایی در گزارش دارد.
- **روش‌های اشتراک اطلاعات بدون تجمیع خروجی:** مدل global، features استانی/ملی، shrinkage سلسله‌مراتبی (empirical Bayes) برای F̂(L) شهرهای کم‌داده، و top-down scaling از پیش‌بینی ملی.

## ۸. درس‌هایی از مسائل مشابه
| منبع | شباهت | درس قابل‌انتقال |
|---|---|---|
| Kaggle Recruit Restaurant Visitor Forecasting | رزروهای پیشاپیش برای تاریخ‌های آینده، افق ۱ تا ۳۹ روز، ۸۲۱ رستوران\[23\] | برنده: میانگین LightGBM، XGBoost و NN با rolling stats و مقادیر lag‌شده‌ی رزرو؛ ترفند تعطیلی = آخر هفته؛ اهمیت دانش دامنه در تعطیلات\[23\] |
| Kaggle M5 (Walmart) | سری‌های سلسله‌مراتبی و صفرزیاد | LightGBM global با Tweedie؛ همه‌ی ۵۰ روش برتر ML بودند؛ برنده یک ترکیب ساده‌ی هم‌وزن بود\[38\]\[39\]\[40\] |
| Kaggle Corporación Favorita | افق ۱ تا ۱۶ روز | مدل جدا برای هر horizon؛ برنده فقط از داده‌ی چند ماه اخیر استفاده کرد چون trend داشت\[23\] |
| Kaggle Rossmann | فروش روزانه با تعطیلات | event counterها (روز تا/از تعطیلی)؛ تعدیل trend با ridge چون GBDT extrapolate نمی‌کند\[23\] |
| Kaggle Walmart Store Sales | فصلی بودن و تعطیلات | هم‌ترازکردن تعطیلات سال‌به‌سال؛ نفر سوم با «میانگین وزن‌دار دو هفته‌ی نزدیک سال قبل × رشد» فقط ۴٪ از نفر اول بدتر بود\[23\] |
| Kaggle Web Traffic | ۱۴۵٬۰۶۳ سری روزانه (به گزارش Monash Time Series Forecasting Repository) | برنده (Arthur Suilin) با seq2seq و ورودی lag یک سال و یک فصل قبل؛ MAE به‌جای MSE؛ سری‌های کم‌اطلاعات را حذف نکنید |
| Hotel Booking Demand (Antonio, de Almeida & Nunes 2019) | lead time رزرو هتل | ۱۱۹٬۳۹۰ رزرو با میانه‌ی lead time ۵۷ و ۷۴ روز؛ مناسب برای تمرین ساخت booking curve\[41\]\[42\] |
| Weatherford & Kimes 2003 | پیش‌بینی arrivals هتل | pickup، رگرسیون و exponential smoothing مقاوم‌ترین‌ها؛ روش بهینه بسته به property تغییر می‌کند\[15\]\[16\] |
| Haensel & Koole 2011 | booking horizon forecasting | SVD + به‌روزرسانی پویا با مشاهده‌ی بخش اولیه‌ی curve\[31\]\[32\] |
| Aastveit و همکاران (short-term rental) | curveهای ناقص occupancy در ۵۰۰ بازار | double PCA در افق‌های بلند بهتر؛ در افق ۳۰ روز Holt بهتر بود؛ اثر calendar در بازارهای تفریحی قوی‌تر\[30\] |
| Airbnb Engineering | lead time و تقاضا | تفکیک «حجم کل» از «ترکیب lead time» در شوک کووید؛ مدل Gamma برای lead time هر خوشه\[37\]\[43\] |
| Pan, Wu & Song 2012 | داده‌ی جست‌وجو برای تقاضای هتل | حجم جست‌وجوی پنج کلیدواژه در Google دقت پیش‌بینی تقاضای اتاق را بهبود داد؛ جست‌وجو leading indicator رزرو است\[44\]\[45\] |

درباره‌ی پلتفرم‌های ایرانی: مطلب فنی عمومی درباره‌ی مدل پیش‌بینی تقاضای جاباما، اتاقک یا جاجیگا پیدا نشد. تنها نشانه‌ی عمومی این است که به گفته‌ی یکی از مدیران جاباما، «موتور قیمت‌گذاری هوشمند» آن از چند صد ویژگی، از جمله ویژگی‌های فصلی و «تخمین حجم تقاضا»، برای قیمت هر اتاق-شب استفاده می‌کند،\[46\] و طبق آمار جاباما بیش از ۱۱ هزار میزبان از ابتدای ۱۴۰۴ قیمت‌گذاری هوشمند را فعال کرده‌اند.\[47\] یعنی خروجی این تسک احتمالاً ورودی سیستم pricing است؛ در گزارش به این کاربرد اشاره کنید.

## ۹. زمینه‌ی ایران در ۱۴۰۴: شکست‌های ساختاری که باید در EDA دیده شوند
- **جنگ ۱۲ روزه و قطع اینترنت (خرداد ۱۴۰۴ / ژوئن ۲۰۲۵):** به گفته‌ی David Belson از Cloudflare به TechCrunch (۱۸ ژوئن ۲۰۲۵)، ترافیک اینترنت ایران حدود ۹۷٪ کمتر از همان زمان در هفته‌ی قبل بود و NetBlocks آن را «near-total national internet blackout» خواند؛ Filterwatch گزارش داده سرویس‌های داخلی از طریق «شبکه‌ی ملی اطلاعات» در دسترس ماندند.\[48\] پس لاگ یک پلتفرم داخلی ممکن است افت کامل نداشته باشد ولی تقاضای سفر قطعاً مختل شده است. این بازه را در EDA علامت بزنید و در آموزش وزنش را کم کنید یا dummy بدهید.
- **رکود گردشگری داخلی:** گزارش‌های رسانه‌های داخلی از افت سفر و ضریب اشغال پایین بوم‌گردی‌ها در ۱۴۰۴ حکایت دارند؛ مثلاً در گزارشی (۲۲ آبان ۱۴۰۴) از کنسلی تقریباً تمام اقامتگاه‌های قشم در چند هفته‌ی قبل یاد شده است.\[49\]\[50\] پیامد: رشد YoY مثبت دو سال گذشته را کورکورانه extrapolate نکنید؛ pace YoY مشاهده‌شده در evaluation.csv بهترین سنجه‌ی وضع فعلی است.
- **تعطیلی‌های اضطراری آذر:** در آذر ۱۴۰۳ ادارات استان تهران در ۲۱ و ۲۲ آذر به دلیل آلودگی هوا و در ۲۵ تا ۲۷ آذر برای صرفه‌جویی برق و گاز تعطیل شدند؛\[28\]\[51\]\[52\]\[53\] در آذر ۱۴۰۴ مدارس و دانشگاه‌های تهران از ۴ آذر غیرحضوری و ادارات دورکار شدند و این وضعیت تا ۱۰ آذر تمدید شد.\[54\]\[55\] این‌ها در backtest آذر ۱۴۰۳ خطای «غیرقابل پیش‌بینی» ایجاد می‌کنند و ممکن است تقاضای سفر به شمال را بالا ببرند؛ در تحلیل خطا آن‌ها را جدا کنید.
- **آخر هفته:** تعطیلی دائمی شنبه تصویب نشد (هیئت عالی نظارت مجمع تشخیص در ۱۴۰۳ با آن موافقت نکرد)،\[56\]\[57\] ولی در تابستان ۱۴۰۴ برای صرفه‌جویی انرژی تعطیلی‌های موردی شنبه/چهارشنبه اعمال شد (مثلاً شنبه ۱ شهریور ۱۴۰۴).\[58\]\[59\]\[60\] اثر weekday در تابستان ۱۴۰۴ ممکن است با سال‌های قبل متفاوت باشد.

## ۱۰. ملاحظات دیگر و اشتباهات رایج
- **کامل بودن خروجی:** results.csv باید برای همه‌ی شهرهای cities.csv (یا همه‌ی خوشه‌ها) × هر ۳۰ روز آذر سطر داشته باشد؛ تاریخ checkin به میلادی (YYYY-MM-DD)؛ پیش‌بینی‌ها غیرمنفی؛ و برای هر سطر ŷ ≥ O (چون total نمی‌تواند از مقدار دیده‌شده کمتر باشد) را به‌عنوان sanity check اعمال کنید.
- **reproducibility:** seed ثابت، cutoffها به‌صورت پارامتر، یک دستور واحد (مثلاً یک اسکریپت main) که از CSVهای خام تا results.csv را بسازد، requirements.txt با نسخه‌های pin‌شده، و مسیرهای نسبی. صورت مسئله صریحاً می‌گوید کد باید بدون تغییر اجرا شود.
- **عدم قطعیت:** با LightGBM quantile (۰٫۱ و ۰٫۹) یا residualهای backtest per lead time، بازه‌ی پیش‌بینی گزارش کنید؛ برای تیم pricing ارزشمند است.
- **تحلیل خطا:** بزرگ‌ترین خطاها را لیست کنید (کدام شهر، کدام روز، چه lead time) و برایشان توضیح دامنه‌ای بدهید (تعطیلی، spike، شکست ساختاری).
- **sanity check کل کشور:** مجموع پیش‌بینی‌های آذر ۱۴۰۴ را با آذر ۱۴۰۳ و با pace YoY مقایسه کنید؛ اگر ناسازگار است، یک جای کار ایراد دارد.
- **اشتباهات رایج:** استفاده از check-inهای ناقص به‌عنوان برچسب؛ نسبت تکمیل محاسبه‌شده روی کل داده؛ split تصادفی؛ فراموش کردن جست‌وجوهای بعد از check-in در هدف؛ اشتباه در تبدیل جلالی (یک روز جابه‌جایی کل آنالوگ‌ها را خراب می‌کند)؛ پیش‌بینی منفی؛ ارائه‌ی فقط یک عدد WAPE بدون baseline.
- **آنچه مصاحبه‌گر pricing/DS معمولاً می‌خواهد:** درک کسب‌وکار (این پیش‌بینی برای چه تصمیمی است)، فرض‌های صریح، validation صادقانه، مقایسه با baseline ساده، و توضیح محدودیت‌ها؛ یک baseline قوی و تمیز با backtest درست از یک مدل پیچیده با leakage ارزشمندتر است.

## ۱۱. ساختار پیشنهادی گزارش PDF
1. خلاصه‌ی مدیریتی (روش، WAPE backtest در برابر baseline، سطح تجمیع).
2. درک مسئله و تعریف هدف (y = O + R، تبدیل تقویم، مفروضات درباره‌ی جست‌وجوهای بعد از ورود و پنجره‌ی کامل‌شدن).
3. داده و EDA (concentration، booking curve، heatmap مثلثی، pace YoY آذر ۱۴۰۴ در برابر ۱۴۰۳، شکست‌های ساختاری).
4. Preprocessing و تصمیم‌های پاک‌سازی.
5. Feature engineering (با تأکید بر leakage-safety).
6. مدل‌ها: baseline‌ها، مدل اصلی، ensemble، کالیبراسیون.
7. طراحی validation و نتایج: جدول WAPE per fold، per lead time، per tier، bias.
8. تصمیم تجمیع/خوشه‌بندی و منحنی trade-off.
9. تحلیل خطا و محدودیت‌ها (شوک‌های غیرقابل پیش‌بینی، تعطیلی‌های اضطراری، طول کوتاه تاریخچه).
10. گام‌های بعدی (داده‌ی رزرو واقعی و قیمت، به‌روزرسانی روزانه، بازه‌ی پیش‌بینی).

## Caveats
- این گزارش بدون دیدن کامل داده نوشته شده؛ اعداد حدی (L_max، پنجره‌ی پس از ورود، آستانه‌ی شهرهای کم‌حجم) باید با EDA تعیین شوند.
- شکل دقیق جریمه‌ی تجمیع در صورت مسئله مشخص نیست؛ توصیه‌ی «سطح شهر» بر پایه‌ی ریسک‌گریزی و ماهیت WAPE است.
- برخی شواهد بستر ایران (رکود گردشگری، تعطیلی‌ها) از رسانه‌های خبری داخلی و گزارش‌های مدنی آمده و برخی تیترها اغراق‌آمیزند؛ اثر واقعی آن‌ها باید در خود داده سنجیده شود.
- مقاله‌ی Aastveit و همکاران یک preprint در arXiv است و متریک آن (IQD) با WAPE فرق دارد؛\[30\] نتایجش را جهت‌نما بدانید، نه قطعی.
- رویدادهای بعد از ۳۰ آبان (از جمله ناآرامی‌هایی که از دسامبر ۲۰۲۵ آغاز شد) ممکن است مقادیر واقعی آذر ۱۴۰۴ را تحت تأثیر قرار داده باشند و هیچ مدلی با داده‌ی تا cutoff نمی‌تواند آن‌ها را پیش‌بینی کند؛ این را به‌عنوان محدودیت در گزارش ذکر کنید.\[61\]

## Sources

1. [Azar](https://en.wikipedia.org/wiki/Azar)
2. [Months in Farsi](https://preply.com/en/blog/months-in-farsi/)
3. [فوری/ یکشنبه و دوشنبه هفته آینده تعطیل شد](https://www.eghtesadonline.com/fa/news/2101230/%D9%81%D9%88%D8%B1%DB%8C-%DB%8C%DA%A9%D8%B4%D9%86%D8%A8%D9%87-%D9%88-%D8%AF%D9%88%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D9%81%D8%AA%D9%87-%D8%A2%DB%8C%D9%86%D8%AF%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
4. [Holidays of Azar 1404 | Iran Official Holidays](https://emrooz.app/en/holidays/1404/9)
5. [تاریخ شهادت حضرت فاطمه زهرا (س) ۱۴۰۳ + متن احادیث - ایمنا](https://www.imna.ir/news/812065/%D8%AA%D8%A7%D8%B1%DB%8C%D8%AE-%D8%B4%D9%87%D8%A7%D8%AF%D8%AA-%D8%AD%D8%B6%D8%B1%D8%AA-%D9%81%D8%A7%D8%B7%D9%85%D9%87-%D8%B2%D9%87%D8%B1%D8%A7-%D8%B3-%DB%B1%DB%B4%DB%B0%DB%B3-%D9%85%D8%AA%D9%86-%D8%A7%D8%AD%D8%A7%D8%AF%DB%8C%D8%AB)
6. [فوری/ ۱۵ آذر ۱۴۰۳ تعطیل رسمی اعلام شد](https://www.eghtesadonline.com/fa/news/2021632/%D9%81%D9%88%D8%B1%DB%8C-%DB%B1%DB%B5-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B1%D8%B3%D9%85%DB%8C-%D8%A7%D8%B9%D9%84%D8%A7%D9%85-%D8%B4%D8%AF)
7. [فوری/ پنجشنبه هفته جاری تعطیل رسمی اعلام شد](https://www.eghtesadonline.com/fa/news/2021632/%D9%81%D9%88%D8%B1%DB%8C-%D9%BE%D9%86%D8%AC%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D9%81%D8%AA%D9%87-%D8%AC%D8%A7%D8%B1%DB%8C-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B1%D8%B3%D9%85%DB%8C-%D8%A7%D8%B9%D9%84%D8%A7%D9%85-%D8%B4%D8%AF)
8. [تغییر در تقویم ایران / اضافه شدن یک تعطیلی رسمی](https://www.eghtesadonline.com/fa/news/2022372/%D8%AA%D8%BA%DB%8C%DB%8C%D8%B1-%D8%AF%D8%B1-%D8%AA%D9%82%D9%88%DB%8C%D9%85-%D8%A7%DB%8C%D8%B1%D8%A7%D9%86-%D8%A7%D8%B6%D8%A7%D9%81%D9%87-%D8%B4%D8%AF%D9%86-%DB%8C%DA%A9-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%B1%D8%B3%D9%85%DB%8C)
9. [شهادت حضرت فاطمه زهرا ۱۴۰۲ چند شنبه و چه روزی است ؟](https://www.shia-news.com/fa/news/284352/%D8%B4%D9%87%D8%A7%D8%AF%D8%AA-%D8%AD%D8%B6%D8%B1%D8%AA-%D9%81%D8%A7%D8%B7%D9%85%D9%87-%D8%B2%D9%87%D8%B1%D8%A7-%DB%B1%DB%B4%DB%B0%DB%B2-%DA%86%D9%86%D8%AF-%D8%B4%D9%86%D8%A8%D9%87-%D9%88-%DA%86%D9%87-%D8%B1%D9%88%D8%B2%DB%8C-%D8%A7%D8%B3%D8%AA-)
10. [Persian Calendar 1404](https://www.vercalendario.info/en/calendars/persian-calendar/compare-1404.html)
11. [تقویم ۱۴۰۲ با تعطیلات و مناسبتها](https://www.bahesab.ir/time/1402/)
12. [تقویم ۱۴۰۳ با تعطیلات و مناسبتها](https://www.bahesab.ir/time/1403/)
13. [Decoding the future: Proposing an interpretable machine learning model for hotel occupancy forecasting using principal component analysis - ScienceDirect](https://www.sciencedirect.com/science/article/pii/S0278431924001142)
14. [An introduction to helpful forecasting methods for hotel revenue management - ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S027843191630086X)
15. [Forecasting and optimisation for hotel revenue management](https://www.researchgate.net/publication/240232951_Forecasting_and_optimisation_for_hotel_revenue_management)
16. [(PDF) A comparison of forecasting methods for hotel revenue management](https://www.academia.edu/50176127/A_comparison_of_forecasting_methods_for_hotel_revenue_management)
17. [Booking Lead Times 2026: Why Pacing Overstates Demand](https://www.airdna.co/blog/booking-lead-times-2026)
18. [WAPE: Weighted Absolute Percentage Error](https://robjhyndman.com/hyndsight/wape.html)
19. [GitHub - handillon1/m5-demand-forecasting: End-to-end retail demand forecasting on the M5 dataset: PostgreSQL warehouse, LightGBM, pre-registered A/B test (+\$12/SKU/day, p=0.032), Tableau dashboard · GitHub](https://github.com/handillon1/m5-demand-forecasting)
20. [Hierarchical Forecasting at Scale](https://arxiv.org/pdf/2310.12809)
21. [Forecasting Time Series - Evaluation Metrics - AutoGluon 1.6.1 documentation](https://auto.gluon.ai/stable/tutorials/timeseries/forecasting-metrics.html)
22. [(PDF) A Comparison of Forecasting Methods for Hotel Revenue Management](https://www.researchgate.net/publication/222332655_A_Comparison_of_Forecasting_Methods_for_Hotel_Revenue_Management)
23. [Kaggle forecasting competitions: An overlooked learning opportunity](https://arxiv.org/pdf/2009.07701)
24. [When history fails you, borrow from geography](https://medium.com/airbnb-engineering/when-history-fails-you-borrow-from-geography-915a72b91b5c)
25. [GitHub - HaotianMXu/Predict-number-of-visitors-to-restaurants: Predict how many future visitors a restaurant will receive( solution to kaggle challenge 'Recruit Restaurant Visitor Forecasting')](https://github.com/HaotianMXu/Predict-number-of-visitors-to-restaurants)
26. [Recruit Restaurant Visitor Forecasting](https://medium.com/pratyush-prasanna-sahu/can-you-tell-me-how-many-customers-will-i-get-for-my-restaurant-tomorrow-recruit-919cb884f7b)
27. [فوری/ تعطیلی ادارات تهران و شهرستان‌ها فردا ۲۱ آذر ۱۴۰۳ +فهرست](https://www.eghtesadonline.com/fa/news/2024551/%D9%81%D9%88%D8%B1%DB%8C-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%88-%D8%B4%D9%87%D8%B1%D8%B3%D8%AA%D8%A7%D9%86%E2%80%8C%D9%87%D8%A7-%D9%81%D8%B1%D8%AF%D8%A7-%DB%B2%DB%B1-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3-%D9%81%D9%87%D8%B1%D8%B3%D8%AA%C2%A0)
28. [فوری / تعطیلی ادارات تهران ۲۱ و ۲۲ آذر ۱۴۰۳](https://www.eghtesadonline.com/fa/news/2024512/%D9%81%D9%88%D8%B1%DB%8C-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%DB%B2%DB%B1-%D9%88-%DB%B2%DB%B2-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3)
29. [(PDF) A comparative study of the pickup method and its variations using a simulated hotel reservation data](https://www.researchgate.net/publication/228461780_A_comparative_study_of_the_pickup_method_and_its_variations_using_a_simulated_hotel_reservation_data)
30. <https://arxiv.org/pdf/2609.31190>
31. [Booking horizon forecasting with dynamic updating: A case study of hotel reservation data](https://ideas.repec.org/a/eee/intfor/v27yi3p942-960.html)
32. [EconPapers: Booking horizon forecasting with dynamic updating: A case study of hotel reservation data](https://econpapers.repec.org/article/eeeintfor/v_3a27_3ay_3a2011_3ai_3a3_3ap_3a942-960.htm)
33. [Hierarchical Forecast 👑 - Nixtla](https://nixtlaverse.nixtla.io/hierarchicalforecast/index.html)
34. [Introduction - Nixtla](https://nixtlaverse.nixtla.io/hierarchicalforecast/examples/introduction.html)
35. [Measuring forecast accuracy Rob J Hyndman Monday, 31 March 2014](https://robjhyndman.com/papers/forecast-accuracy.pdf)
36. [STAT481/581: Introduction to Time Series Analysis](https://math.unm.edu/~lil/Stat581/3b-accuracy.pdf)
37. [Learning Market Dynamics for Optimal Pricing](https://medium.com/airbnb-engineering/learning-market-dynamics-for-optimal-pricing-97cffbcc53e3)
38. [(PDF) M5 accuracy competition: Results, findings, and conclusions](https://www.researchgate.net/publication/357756884_M5_accuracy_competition_Results_findings_and_conclusions)
39. [(PDF) The M5 Accuracy competition: Results, findings and conclusions](https://www.researchgate.net/publication/344487258_The_M5_Accuracy_competition_Results_findings_and_conclusions)
40. [Forecasting intermittent time series with Gaussian Processes and Tweedie likelihood](https://arxiv.org/pdf/2502.19086)
41. [(PDF) Hotel booking demand datasets](https://www.researchgate.net/publication/329286343_Hotel_booking_demand_datasets)
42. [Hotel booking demand datasets - PMC - NIH](https://pmc.ncbi.nlm.nih.gov/articles/PMC6297060/)
43. [What COVID did to our forecasting models (and what we built to handle the next shock)](https://medium.com/airbnb-engineering/what-covid-did-to-our-forecasting-models-and-what-we-built-to-handle-the-next-shock-ccbf0e1f7fa9)
44. [Tourism Research with Online Data Final by Bing Pan](https://prezi.com/-hqtsronqmu1/tourism-research-with-online-data-final/)
45. [(PDF) Forecasting hotel room demand using search engine data](https://www.researchgate.net/publication/235271042_Forecasting_hotel_room_demand_using_search_engine_data)
46. [Farhad Beheshti - Jabama.com](https://www.linkedin.com/in/farhad-beheshti-541ba0b6/)
47. [جدیدترین امکانات جاباما در تابستان ۱۴۰۵؛ از هوش مصنوعی تا قیمت‌گذاری هوشمند](https://tosebrand.ir/%D8%AC%D8%AF%DB%8C%D8%AF%D8%AA%D8%B1%DB%8C%D9%86-%D8%A7%D9%85%DA%A9%D8%A7%D9%86%D8%A7%D8%AA-%D8%AC%D8%A7%D8%A8%D8%A7%D9%85%D8%A7-%D8%AF%D8%B1-%D8%AA%D8%A7%D8%A8%D8%B3%D8%AA%D8%A7%D9%86-%DB%B1%DB%B4/)
48. [Iran’s ‘Stealth Blackout’: A Multi-stakeholder Analysis of the June 2025 Internet Shutdown - Filterwatch](https://filter.watch/english/2025/10/02/irans-stealth-blackout-a-multi-stakeholder-analysis-of-the-june-2025-internet-shutdown/)
49. [قلمرو رفاه](https://ghalamrorefah.ir/id/2076/)
50. [قلمرو رفاه](https://ghalamrorefah.ir/id/2449/)
51. [جزییات تعطیلی مدارس و ادارات فردا ۲۵ آذر؛ تهران هم تعطیل شد](https://fararu.com/fa/news/809409/%D8%AC%D8%B2%DB%8C%DB%8C%D8%A7%D8%AA-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D9%81%D8%B1%D8%AF%D8%A7-%D8%A2%D8%B0%D8%B1-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D9%87%D9%85-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
52. [اطلاعیه تعطیلی ادارات فردا دوشنبه ۲۶ آذر ۱۴۰۳](https://www.eghtesadonline.com/fa/news/2025384/%D8%A7%D8%B7%D9%84%D8%A7%D8%B9%DB%8C%D9%87-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D9%81%D8%B1%D8%AF%D8%A7-%D8%AF%D9%88%D8%B4%D9%86%D8%A8%D9%87-%DB%B2%DB%B6-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3)
53. [تعطیلی ادارات سراسر کشور فردا ۲۷ آذر ۱۴۰۳ / به‌روزرسانی لحظه‌ای](https://www.eghtesadonline.com/fa/news/2025629/%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%B3%D8%B1%D8%A7%D8%B3%D8%B1-%DA%A9%D8%B4%D9%88%D8%B1-%D9%81%D8%B1%D8%AF%D8%A7-%DB%B2%DB%B7-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B3-%D8%A8%D9%87%E2%80%8C%D8%B1%D9%88%D8%B2%D8%B1%D8%B3%D8%A7%D9%86%DB%8C-%D9%84%D8%AD%D8%B8%D9%87%E2%80%8C%D8%A7%DB%8C)
54. [تعطیلی سراسری تهران ۱۱ و ۱۲ آذر ۱۴۰۴ / جلسه اضطراری تشکیل شد](https://www.eghtesadonline.com/fa/news/2103661/%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%B3%D8%B1%D8%A7%D8%B3%D8%B1%DB%8C-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%DB%B1%DB%B1-%D9%88-%DB%B1%DB%B2-%D8%A2%D8%B0%D8%B1-%DB%B1%DB%B4%DB%B0%DB%B4-%D8%AC%D9%84%D8%B3%D9%87-%D8%A7%D8%B6%D8%B7%D8%B1%D8%A7%D8%B1%DB%8C-%D8%AA%D8%B4%DA%A9%DB%8C%D9%84-%D8%B4%D8%AF)
55. [مدارس و دانشگاه های استان تهران غیرحضوری شد](https://aftabnews.ir/fa/news/1025204/%D9%85%D8%AF%D8%A7%D8%B1%D8%B3-%D9%88-%D8%AF%D8%A7%D9%86%D8%B4%DA%AF%D8%A7%D9%87-%D9%87%D8%A7%DB%8C-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86-%D8%AA%D9%87%D8%B1%D8%A7%D9%86-%D8%BA%DB%8C%D8%B1%D8%AD%D8%B6%D9%88%D8%B1%DB%8C-%D8%B4%D8%AF-%7C-%D8%A7%D8%AF%D8%A7%D8%B1%D8%A7%D8%AA-%D8%AF%D9%88%D8%B1%DA%A9%D8%A7%D8%B1)
56. [«تعطیلی شنبه ها» رسما تعطیل شد؛ مجمع تشخیص: ناعادلانه و هزینه بر است - تابناک](https://www.tabnak.ir/fa/news/1240426/%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D8%A7-%D8%B1%D8%B3%D9%85%D8%A7-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF-%D9%85%D8%AC%D9%85%D8%B9-%D8%AA%D8%B4%D8%AE%DB%8C%D8%B5-%D9%86%D8%A7%D8%B9%D8%A7%D8%AF%D9%84%D8%A7%D9%86%D9%87-%D9%88-%D9%87%D8%B2%DB%8C%D9%86%D9%87-%D8%A8%D8%B1-%D8%A7%D8%B3%D8%AA)
57. [تکلیف تعطیلی شنبه ها در سال 1403 روشن شد!](https://www.jamaran.news/%D8%A8%D8%AE%D8%B4-%D8%AC%DB%8C-%D9%BE%D9%84%D8%A7%D8%B3-70/1633522-%D8%AA%DA%A9%D9%84%DB%8C%D9%81-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%B4%D9%86%D8%A8%D9%87-%D9%87%D8%A7-%D8%AF%D8%B1-%D8%B3%D8%A7%D9%84-%D8%B1%D9%88%D8%B4%D9%86-%D8%B4%D8%AF)
58. [موافقت با تعطیلی سراسری تابستانی ۱۴۰۴ / ۵ روز کشور تعطیل شد](https://www.eghtesadonline.com/fa/news/2080725/%D9%85%D9%88%D8%A7%D9%81%D9%82%D8%AA-%D8%A8%D8%A7-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84%DB%8C-%D8%B3%D8%B1%D8%A7%D8%B3%D8%B1%DB%8C-%D8%AA%D8%A7%D8%A8%D8%B3%D8%AA%D8%A7%D9%86%DB%8C-%DB%B1%DB%B4%DB%B0%DB%B4-%DB%B5-%D8%B1%D9%88%D8%B2-%DA%A9%D8%B4%D9%88%D8%B1-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF)
59. [این استان‌ها شنبه (یکم شهریور) تعطیل شدند+اسامی](https://www.didbaniran.ir/%D8%A8%D8%AE%D8%B4-%D8%A7%D8%AC%D8%AA%D9%85%D8%A7%D8%B9%DB%8C-%D8%AD%D9%88%D8%A7%D8%AF%D8%AB-5/236040-%D8%A7%DB%8C%D9%86-%D8%A7%D8%B3%D8%AA%D8%A7%D9%86-%D9%87%D8%A7-%D8%B4%D9%86%D8%A8%D9%87-%DB%8C%DA%A9%D9%85-%D8%B4%D9%87%D8%B1%DB%8C%D9%88%D8%B1-%D8%AA%D8%B9%D8%B7%DB%8C%D9%84-%D8%B4%D8%AF%D9%86%D8%AF-%D8%A7%D8%B3%D8%A7%D9%85%DB%8C)
60. [لیست نهایی استان‌های تعطیل در روز شنبه (۱ شهریور ۱۴۰۴)](https://tahlilsarmaye.com/electricity-water-energy/93980/)
61. [2026 Internet blackout in Iran](https://en.wikipedia.org/wiki/2026_Internet_blackout_in_Iran)
