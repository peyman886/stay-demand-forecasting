# ارزیابی و نشت داده

## backtest که موقعیت واقعی را تکرار می‌کند

در واقعیت: آخرین روز آبان ایستاده‌ایم و کل آذر را پیش‌بینی می‌کنیم. در backtest همین را برای ۱۲ ماه گذشته تکرار
می‌کنیم:

```text
fold "month m":
  origin   = last day of month m−1
  train    = every snapshot row with checkin ≤ origin   (labels already final at the origin)
  test     = the snapshot taken at the origin, all check-ins of month m
  model    = re-trained from scratch (expanding window)
```

| foldها | نقش |
|---|---|
| دی ۱۴۰۳ تا شهریور ۱۴۰۴ (۹ fold) | **tuning**: همه‌ی تصمیم‌ها (ویژگی، هدف، پارامتر) اینجا گرفته شد |
| آذر ۱۴۰۳ | **hold-out**: مشابه فصلی آذر ۱۴۰۴ |
| مهر و آبان ۱۴۰۴ | **hold-out**: نزدیک‌ترین رفتار به امروز (بعد از جنگ) |

{{source:backtest.py#Backtester}}

### آیا سطرهای آموزشی نزدیک به origin نشت ندارند؟

سطر آموزشی <bdi>(o′, t′)</bdi> با <bdi>t′ ≤ origin</bdi>: ویژگی‌هایش از داده‌ی تا <bdi>o′ &lt; origin</bdi> و
برچسبش از داده‌ی تا <bdi>t′ ≤ origin</bdi> ساخته شده. پس **همه‌ی اطلاعات این سطر در origin معلوم بوده** و
آموزش دقیقاً همان کاری است که در تولید ممکن است. همبستگی بین سطرهای آموزش و تست نشت نیست؛ نشت یعنی
استفاده از اطلاعاتی که در لحظه‌ی پیش‌بینی در دسترس نبوده.

## معیارها

* **WAPE** کل (معیار رسمی) و **bias** = <bdi>Σŷ / Σy − 1</bdi> (WAPE به‌تنهایی کم‌برآوردی مزمن را پنهان می‌کند).
* تفکیک بر حسب fold، افق، اندازه‌ی شهر و روز هفته.
* پوشش بازه‌ی P10–P90.

## چک‌لیست نشت داده

| # | ریسک | محافظ | کجا در کد |
|---|---|---|---|
| ۱ | جست‌وجوی بعد از origin در ویژگی | `AsOfView` هر خواندن آینده را رد می‌کند | `cube.py` |
| ۲ | برچسب ناقص | lead ≥ ۰ پس check-in تا cutoff کامل است؛ آموزش فقط <bdi>checkin ≤ origin</bdi> | `data.py`، `backtest.py` |
| ۳ | ویژگی که آینده را ببیند | تست invariance: داده‌ی آینده‌ی تصادفی، ویژگی‌های یکسان | `tests/test_cube_and_leakage.py` |
| ۴ | منحنی تکمیل، سطح، رشد روی کل داده | برای هر origin از نو | `features.py` |
| ۵ | target encoding / scaler سراسری | وجود ندارد؛ معادل as-of دارند | — |
| ۶ | split تصادفی | فقط rolling-origin | `backtest.py` |
| ۷ | tuning روی تست | foldهای hold-out در هیچ تصمیمی استفاده نشدند | `configs/default.yaml` |
| ۸ | رویداد آینده | فقط تقویم رسمی | `calendar.py` |
| ۹ | دوبار شمردن O | اعتبارسنجی هم‌پوشانی صفر | `data.py` |
| ۱۰ | کالیبره کردن روی آذر ۱۴۰۴ | هیچ ضریبی روی داده‌ی هدف تنظیم نشد | — |

{{source:../../tests/test_cube_and_leakage.py#test_snapshot_features_invariant_to_future_data}}
