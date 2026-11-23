# واژه‌نامه و منابع

معنی دقیق اصطلاح‌هایی که در کد، گزارش و این سایت به کار رفته‌اند، به ترتیبی که در کار پیش می‌آیند. هر اصطلاح در فصل مربوطش با مثال توضیح داده شده؛ اینجا فقط تعریف کوتاهش آمده تا بشود سریع مرور کرد. در آخر صفحه منابع علمی و صنعتی‌ای آمده که روش به آن‌ها تکیه دارد.

## مسئله

| اصطلاح | معنی در این پروژه |
|---|---|
| تاریخ ورود (<bdi>check-in</bdi>، t) | شبی که مسافر می‌خواهد اقامت را شروع کند؛ واحد پیش‌بینی (شهر × تاریخ ورود) است |
| روز لاگ (<bdi>log date</bdi>) | روزی که جست‌وجو انجام شده |
| <bdi>lead time</bdi> (ℓ) | فاصله‌ی روز لاگ تا تاریخ ورود: <bdi>ℓ = t − log_date</bdi>؛ در این داده همیشه ۰ تا ۵۹ |
| تقاضا (y) | مجموع جست‌وجوهای یک (شهر، تاریخ ورود) در همه‌ی روزهای لاگ |
| cutoff | آخرین روزی که داده‌اش را داریم: ۳۰ آبان ۱۴۰۴ (۲۱ نوامبر ۲۰۲۵) |
| origin (τ یا o) | روزی که در آن «ایستاده‌ایم» و پیش‌بینی می‌کنیم؛ در تولید همان cutoff، در گذشته هر روزی که شبیه‌سازی شود |
| افق (h) | فاصله‌ی origin تا تاریخ ورود: <bdi>h = t − τ</bdi>؛ برای آذر ۱۴۰۴ از ۱ تا ۳۰ |
| O (<bdi>observed</bdi>) | جست‌وجوهایی که تا origin برای آن تاریخ ورود ثبت شده‌اند؛ معلوم و قطعی (همان `evaluation.csv`) |
| R (<bdi>remaining</bdi>) | جست‌وجوهایی که بعد از origin می‌آیند؛ تنها بخش مجهول: <bdi>y = O + R</bdi> |
| R̂ | پیش‌بینی R؛ پیش‌بینی نهایی <bdi>ŷ = O + R̂</bdi> است و هیچ‌وقت کمتر از O نیست |
| <bdi>nowcasting</bdi> | پیش‌بینی مقداری که بخشی از آن تا حالا دیده شده (اصطلاح اپیدمیولوژی برای داده‌ی با تأخیر گزارش) |
| <bdi>booking curve / pickup</bdi> | اصطلاح revenue management هتل و هواپیمایی برای همین ساختار: تقاضایی که با نزدیک شدن به تاریخ ورود «برداشته» می‌شود |

## داده و ویژگی

| اصطلاح | معنی در این پروژه |
|---|---|
| مکعب (<bdi>SearchCube</bdi>) | آرایه‌ی سه‌بعدی <bdi>counts[city, checkin, lead]</bdi> با جمع تجمعی روی lead؛ هر ویژگی یک lookup روی آن است |
| <bdi>as-of</bdi> | «آن‌طور که در آن روز معلوم بود»؛ ویژگی as-of فقط از داده‌ی تا origin ساخته می‌شود |
| <bdi>AsOfView</bdi> | کلاسی که خواندن خانه‌های بعد از origin را با `LeakageError` رد می‌کند |
| snapshot (عکس) | همه‌ی سطرهای یک origin: برای هر شهر و هر افق ۱ تا ۳۱ یک سطر ویژگی + برچسب R |
| منحنی تکمیل F(h) | سهم معمولِ تقاضای نهایی که h روز قبل از ورود دیده شده؛ مثلاً F(7) ≈ ۰٫۴۵ |
| pace | O امسال تقسیم بر O پارسال در همان افق؛ «چقدر جلوتر یا عقب‌تریم» |
| base | سطح ۲۸ روزه‌ی شهر + ۱؛ همه‌ی شمارش‌ها بر آن تقسیم می‌شوند تا ویژگی‌ها برای همه‌ی شهرها هم‌مقیاس باشند |
| shrinkage | کشاندن برآورد یک واحد کم‌داده به سمت گروه بزرگ‌تر (شهر → استان → کشور) به نسبت مقدار داده‌اش |
| shrinkage سلسله‌مراتبی | shrinkage در چند پله: منحنی استان به سمت کشور و منحنی شهر به سمت استان |
| κ (کاپا) | شبه‌شمارش shrinkage: وزن داده‌ی خودِ شهر <bdi>n / (n + κ)</bdi> است؛ برای منحنی ۳۰۰ و برای رشد ۲۰۰۰ |
| <bdi>Empirical Bayes</bdi> | روش بیزی که باور اولیه (prior) را از خود داده می‌سازد؛ shrinkage منحنی دقیقاً میانگین پسین یک مدل Beta-Binomial است |
| تعدیل روز هفته | ضرب منحنی شهر در «منحنی ملیِ همان روز هفته ÷ منحنی ملیِ همه‌ی روزها»؛ پنجشنبه‌ها حدود ۰٫۸۵ در افق ۶ روز |
| پسوند <bdi>_rel</bdi> | ویژگی‌ای که بر base تقسیم شده تا برای همه‌ی شهرها هم‌مقیاس باشد |
| منحنی رزرو (<bdi>booking curve</bdi>) | جست‌وجوهای تجمعیِ یک شب ورود بر حسب lead؛ در هر لحظه فقط بخش اولش دیده شده |
| بین‌التعطیل | روز کاری بین دو تعطیلی (مثل شنبه و یکشنبه‌ی قبل از تعطیلی دوشنبه ۳ آذر) که عملاً تعطیل می‌شود |

## مدل

| اصطلاح | معنی در این پروژه |
|---|---|
| baseline | روش ساده‌ی بدون آموزش برای مقایسه: O تنها، naive فصلی، پارسال × رشد، pickup جمعی و ضربی |
| pickup جمعی | <bdi>O + میانگین R</bdi> چند تاریخ ورود اخیرِ هم‌روز در همان افق |
| pickup ضربی | <bdi>O / F(h)</bdi>: اگر معمولاً نیمی دیده شده، کل دو برابر O است |
| مدل سراسری (<bdi>global</bdi>) | یک مدل برای همه‌ی شهرها و افق‌ها که الگوی مشترک را از همه یاد می‌گیرد |
| LightGBM | کتابخانه‌ی gradient boosting روی درخت‌های تصمیم؛ مدل اصلی |
| زیان L1 | قدر مطلق خطا؛ بهینه‌اش میانه‌ی شرطی است و با وزن base دقیقاً صورت کسر WAPE می‌شود |
| Tweedie | زیانی با log-link برای داده‌ی نامنفی با جرم در صفر؛ ساختار ضربی را طبیعی مدل می‌کند |
| ensemble | میانگین ساده‌ی پیش‌بینی دو مدل (L1 و Tweedie) |
| <bdi>categorical</bdi> | ویژگی‌ای که برچسب است نه عدد (شناسه‌ی شهر)؛ LightGBM آن را دسته‌بندی می‌کند نه مقایسه‌ی عددی |
| ضریب کالیبراسیون k | ضریبی روی R̂ (<bdi>O + k·R̂</bdi>)؛ میانه‌ی ضریب بهینه‌ی foldهای tuning، برابر ۱٫۰۵ |
| ablation | آزمایش‌هایی که در هر کدام فقط یک چیز عوض می‌شود تا سهم همان تغییر معلوم شود |
| درخت تصمیم | چند سؤال بله/خیر پشت سر هم روی ویژگی‌ها و یک عدد در هر برگ |
| <bdi>boosting</bdi> | ساختن صدها درخت کوچک پشت سر هم که هر کدام خطای باقی‌مانده‌ی قبلی‌ها را کم می‌کند؛ پیش‌بینی جمع همه است |
| <bdi>gain</bdi> (اهمیت ویژگی) | سهم هر ویژگی از کاهش خطا در تقسیم‌های درخت‌ها؛ علّی نیست و بین ویژگی‌های هم‌بسته تقسیم می‌شود |
| میانه در برابر میانگین | بهترین حدس زیر زیان L1 میانه است و به جهش‌های استثنایی حساس نیست؛ زیر زیان مربعی میانگین است |

## ارزیابی و عدم‌قطعیت

| اصطلاح | معنی در این پروژه |
|---|---|
| WAPE | <bdi>Σ\|ŷ − y\| / Σy</bdi>؛ خطای مطلق وزن‌دار با حجم، معیار رسمی تسک |
| bias | <bdi>Σŷ / Σy − 1</bdi>؛ مثبت یعنی بیش‌برآورد، منفی یعنی کم‌برآورد |
| backtest | اجرای روش روی گذشته، دقیقاً با همان اطلاعاتی که در آن زمان در دسترس بود |
| fold | یک دور backtest: origin = آخرین روز یک ماه، تست = همه‌ی روزهای ماه بعد |
| rolling-origin | foldها پشت سر هم در زمان جلو می‌روند؛ هیچ تقسیم تصادفی‌ای در کار نیست |
| پنجره‌ی رو به رشد (<bdi>expanding</bdi>) | آموزش هر fold از ابتدای داده تا origin همان fold؛ هر fold داده‌ی بیشتری از قبلی دارد |
| tuning / hold-out | ۹ foldی که همه‌ی تصمیم‌ها رویشان گرفته شد / ۳ foldی (آذر ۱۴۰۳، مهر و آبان ۱۴۰۴) که فقط برای گزارش نگه داشته شد |
| نشت داده (<bdi>leakage</bdi>) | استفاده از اطلاعاتی که در لحظه‌ی پیش‌بینی در دسترس نبوده؛ ارزیابی را خوش‌بینانه می‌کند |
| تست invariance | تستی که داده‌ی آینده را با عدد تصادفی عوض می‌کند و ثابت می‌کند هیچ ویژگی‌ای تغییر نمی‌کند |
| P10 / P90 | صدک ۱۰ و ۹۰؛ بازه‌ی بین آن‌ها باید ۸۰٪ مقادیر واقعی را بپوشاند |
| پوشش (<bdi>coverage</bdi>) | سهم مقادیر واقعی که داخل بازه افتادند؛ معیار درستی بازه |
| conformal | ساختن بازه از توزیع خطای واقعیِ out-of-sample به‌جای فرض یک توزیع |
| Mondrian | conformal جداگانه برای هر گروه (اینجا ۴ دسته‌ی افق × ۳ اندازه‌ی شهر) |
| <bdi>leave-one-fold-out</bdi> | سنجش بازه‌ی هر fold با جدولی که بدون همان fold ساخته شده |
| triangulation | مقایسه‌ی عدد نهایی با عدد چند روش مستقل در همان cutoff برای سنجش معقول بودن |
| تجمیع / خوشه | جمع کردن چند شهر در یک واحد خروجی؛ WAPE را مکانیکی کم می‌کند و صورت مسئله جریمه‌اش می‌کند |
| ناهمخوانی آموزش و پیش‌بینی (<bdi>train/serve skew</bdi>) | وقتی یک ویژگی در داده‌ی آموزش درست حساب شود و در سطرهای پیش‌بینی جور دیگری؛ مثل باگ تقویم که برای آذر ۱۴۰۴ تعطیلی ۱۳ دی را نمی‌دید |

## منابع

منابعی که روش این پروژه به آن‌ها تکیه دارد؛ گزارش PDF همین‌ها را با شماره در متن ارجاع می‌دهد. هر DOI با رکورد
Crossref و هر پیوند دیگر با خود صفحه چک شد.

### قاب مسئله: pickup، nowcasting و جست‌وجو به‌عنوان سیگنال

<p dir="ltr">Weatherford, L. R., & Kimes, S. E. (2003). A comparison of forecasting methods for hotel revenue management. International Journal of Forecasting, 19(3), 401–415. <a href="https://doi.org/10.1016/S0169-2070(02)00011-0">https://doi.org/10.1016/S0169-2070(02)00011-0</a></p>
<p dir="ltr">Talluri, K. T., & van Ryzin, G. J. (2004). The Theory and Practice of Revenue Management. Springer. <a href="https://doi.org/10.1007/b139000">https://doi.org/10.1007/b139000</a></p>
<p dir="ltr">Pereira, L. N. (2016). An introduction to helpful forecasting methods for hotel revenue management. International Journal of Hospitality Management, 58, 13–23. <a href="https://doi.org/10.1016/j.ijhm.2016.07.003">https://doi.org/10.1016/j.ijhm.2016.07.003</a></p>
<p dir="ltr">Mack, T. (1993). Distribution-free calculation of the standard error of chain ladder reserve estimates. ASTIN Bulletin, 23(2), 213–225. <a href="https://doi.org/10.2143/AST.23.2.2005092">https://doi.org/10.2143/AST.23.2.2005092</a></p>
<p dir="ltr">Höhle, M., & an der Heiden, M. (2014). Bayesian nowcasting during the STEC O104:H4 outbreak in Germany, 2011. Biometrics, 70(4), 993–1002. <a href="https://doi.org/10.1111/biom.12194">https://doi.org/10.1111/biom.12194</a></p>
<p dir="ltr">Choi, H., & Varian, H. (2012). Predicting the present with Google Trends. Economic Record, 88(s1), 2–9. <a href="https://doi.org/10.1111/j.1475-4932.2012.00809.x">https://doi.org/10.1111/j.1475-4932.2012.00809.x</a></p>
<p dir="ltr">Pan, B., Wu, D. C., & Song, H. (2012). Forecasting hotel room demand using search engine data. Journal of Hospitality and Tourism Technology, 3(3), 196–210. <a href="https://doi.org/10.1108/17579881211264486">https://doi.org/10.1108/17579881211264486</a></p>
<p dir="ltr">Haensel, A., & Koole, G. (2011). Booking horizon forecasting with dynamic updating: A case study of hotel reservation data. International Journal of Forecasting, 27(3), 942–960. <a href="https://doi.org/10.1016/j.ijforecast.2010.10.004">https://doi.org/10.1016/j.ijforecast.2010.10.004</a></p>
<p dir="ltr">Katz, H., Savage, E., & Coles, P. (2025). Lead times in flux: Analyzing Airbnb booking dynamics during global upheavals (2018–2022). arXiv:2501.10535. <a href="https://arxiv.org/abs/2501.10535">https://arxiv.org/abs/2501.10535</a></p>

### داده، ابزار و نشت داده

<p dir="ltr">Runfola, D., et al. (2020). geoBoundaries: A global database of political administrative boundaries. PLOS ONE, 15(4), e0231866. <a href="https://doi.org/10.1371/journal.pone.0231866">https://doi.org/10.1371/journal.pone.0231866</a></p>
<p dir="ltr">vacanza/holidays: Open World Holidays Framework (python-holidays), country IR. <a href="https://github.com/vacanza/holidays">https://github.com/vacanza/holidays</a></p>
<p dir="ltr">Harris, C. R., et al. (2020). Array programming with NumPy. Nature, 585, 357–362. <a href="https://doi.org/10.1038/s41586-020-2649-2">https://doi.org/10.1038/s41586-020-2649-2</a></p>
<p dir="ltr">Polars user guide (DataFrame library in Rust with a Python API). <a href="https://docs.pola.rs/">https://docs.pola.rs/</a></p>
<p dir="ltr">Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. (2012). Leakage in data mining: Formulation, detection, and avoidance. ACM Transactions on Knowledge Discovery from Data, 6(4), 15:1–15:21. <a href="https://doi.org/10.1145/2382577.2382579">https://doi.org/10.1145/2382577.2382579</a></p>
<p dir="ltr">Kapoor, S., & Narayanan, A. (2023). Leakage and the reproducibility crisis in machine-learning-based science. Patterns, 4(9), 100804. <a href="https://doi.org/10.1016/j.patter.2023.100804">https://doi.org/10.1016/j.patter.2023.100804</a></p>
<p dir="ltr">Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., & Gulin, A. (2018). CatBoost: unbiased boosting with categorical features. Advances in Neural Information Processing Systems 31. <a href="https://arxiv.org/abs/1706.09516">https://arxiv.org/abs/1706.09516</a></p>

### ویژگی، مدل و تابع زیان

<p dir="ltr">Airbnb Engineering & Data Science (2026). When history fails you, borrow from geography. <a href="https://airbnb.tech/data/when-history-fails-you-borrow-from-geography/">https://airbnb.tech/data/when-history-fails-you-borrow-from-geography/</a></p>
<p dir="ltr">Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., & Liu, T.-Y. (2017). LightGBM: A highly efficient gradient boosting decision tree. Advances in Neural Information Processing Systems 30. <a href="https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html">https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html</a></p>
<p dir="ltr">Fisher, W. D. (1958). On grouping for maximum homogeneity. Journal of the American Statistical Association, 53(284), 789–798. <a href="https://doi.org/10.1080/01621459.1958.10501479">https://doi.org/10.1080/01621459.1958.10501479</a></p>
<p dir="ltr">LightGBM documentation: Optimal split for categorical features. <a href="https://lightgbm.readthedocs.io/en/latest/Features.html#optimal-split-for-categorical-features">https://lightgbm.readthedocs.io/en/latest/Features.html#optimal-split-for-categorical-features</a></p>
<p dir="ltr">Montero-Manso, P., & Hyndman, R. J. (2021). Principles and algorithms for forecasting groups of time series: Locality and globality. International Journal of Forecasting, 37(4), 1632–1653. <a href="https://doi.org/10.1016/j.ijforecast.2021.03.004">https://doi.org/10.1016/j.ijforecast.2021.03.004</a></p>
<p dir="ltr">Gneiting, T. (2011). Making and evaluating point forecasts. Journal of the American Statistical Association, 106(494), 746–762. <a href="https://doi.org/10.1198/jasa.2011.r10138">https://doi.org/10.1198/jasa.2011.r10138</a></p>
<p dir="ltr">Hyndman, R. J. (2025, August 8). WAPE: Weighted absolute percentage error. Hyndsight blog. <a href="https://robjhyndman.com/hyndsight/wape.html">https://robjhyndman.com/hyndsight/wape.html</a></p>
<p dir="ltr">Hyndman, R. J., & Koehler, A. B. (2006). Another look at measures of forecast accuracy. International Journal of Forecasting, 22(4), 679–688. <a href="https://doi.org/10.1016/j.ijforecast.2006.03.001">https://doi.org/10.1016/j.ijforecast.2006.03.001</a></p>
<p dir="ltr">Jørgensen, B. (1987). Exponential dispersion models. Journal of the Royal Statistical Society: Series B, 49(2), 127–145. <a href="https://doi.org/10.1111/j.2517-6161.1987.tb01685.x">https://doi.org/10.1111/j.2517-6161.1987.tb01685.x</a></p>
<p dir="ltr">Zhou, H., Qian, W., & Yang, Y. (2022). Tweedie gradient boosting for extremely unbalanced zero-inflated data. Communications in Statistics – Simulation and Computation, 51, 5507–5529. <a href="https://doi.org/10.1080/03610918.2020.1772302">https://doi.org/10.1080/03610918.2020.1772302</a></p>
<p dir="ltr">Viverit, L., Heo, C. Y., Pereira, L. N., & Tiana, G. (2023). Application of machine learning to cluster hotel booking curves for hotel demand forecasting. International Journal of Hospitality Management, 111, 103455. <a href="https://doi.org/10.1016/j.ijhm.2023.103455">https://doi.org/10.1016/j.ijhm.2023.103455</a></p>
<p dir="ltr">Makridakis, S., Spiliotis, E., & Assimakopoulos, V. (2022). M5 accuracy competition: Results, findings, and conclusions. International Journal of Forecasting, 38(4), 1346–1364. <a href="https://doi.org/10.1016/j.ijforecast.2021.11.013">https://doi.org/10.1016/j.ijforecast.2021.11.013</a></p>
<p dir="ltr">Bojer, C. S., & Meldgaard, J. P. (2021). Kaggle forecasting competitions: An overlooked learning opportunity. International Journal of Forecasting, 37(2), 587–603. <a href="https://doi.org/10.1016/j.ijforecast.2020.07.007">https://doi.org/10.1016/j.ijforecast.2020.07.007</a></p>
<p dir="ltr">Kaggle (2018). Recruit Restaurant Visitor Forecasting (competition and winning solutions). <a href="https://www.kaggle.com/c/recruit-restaurant-visitor-forecasting">https://www.kaggle.com/c/recruit-restaurant-visitor-forecasting</a></p>

### ارزیابی، بازه و توضیح‌پذیری

<p dir="ltr">Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: an analysis and review. International Journal of Forecasting, 16(4), 437–450. <a href="https://doi.org/10.1016/S0169-2070(00)00065-0">https://doi.org/10.1016/S0169-2070(00)00065-0</a></p>
<p dir="ltr">Bergmeir, C., & Benítez, J. M. (2012). On the use of cross-validation for time series predictor evaluation. Information Sciences, 191, 192–213. <a href="https://doi.org/10.1016/j.ins.2011.12.028">https://doi.org/10.1016/j.ins.2011.12.028</a></p>
<p dir="ltr">Vovk, V., Gammerman, A., & Shafer, G. (2005). Algorithmic Learning in a Random World. Springer. <a href="https://doi.org/10.1007/b106715">https://doi.org/10.1007/b106715</a></p>
<p dir="ltr">Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., & Wasserman, L. (2018). Distribution-free predictive inference for regression. Journal of the American Statistical Association, 113(523), 1094–1111. <a href="https://doi.org/10.1080/01621459.2017.1307116">https://doi.org/10.1080/01621459.2017.1307116</a></p>
<p dir="ltr">Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. Advances in Neural Information Processing Systems 30. <a href="https://arxiv.org/abs/1705.07874">https://arxiv.org/abs/1705.07874</a></p>
<p dir="ltr">Lundberg, S. M., et al. (2020). From local explanations to global understanding with explainable AI for trees. Nature Machine Intelligence, 2, 56–67. <a href="https://doi.org/10.1038/s42256-019-0138-9">https://doi.org/10.1038/s42256-019-0138-9</a></p>
