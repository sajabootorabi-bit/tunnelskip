<div align="center">
  <img src="assets/logo.svg" width="96" alt="TunnelSkip">
  <h1>TunnelSkip</h1>
  <p><b>ابزار split-tunnel برای توسعه‌دهنده‌ها</b></p>
  <p><a href="../../releases/latest">دانلود برای ویندوز</a> · <a href="README.en.md">English</a> · ساخته‌شده توسط <a href="https://onedegree.ir">یک درجه</a></p>
  <img src="docs/panel.png" width="320" alt="پنل TunnelSkip">
</div>

VPN روشنه، ولی می‌خوای بعضی برنامه‌ها مستقیم وصل بشن؟ TunnelSkip یه پروکسی محلی سبک (SOCKS5 و HTTP) می‌سازه. هر برنامه‌ای رو که بهش وصل کنی، ترافیکش از کارت شبکه‌ی خودت (وای‌فای یا اترنت) میره بیرون، نه از VPN. بقیه‌ی سیستم دست نمی‌خوره.

## این چیه، این چی نیست

- ✅ یه ابزار **split-tunnel** ساده: کارت شبکه رو خودش پیدا می‌کنه، یا خودت انتخابش می‌کنی.
- ✅ کاملاً لوکاله؛ فقط روی `127.0.0.1` گوش می‌ده و هیچ داده‌ای به جایی ارسال نمی‌کنه.
- ❌ ابزار دور زدن فیلترینگ نیست — برعکس، ترافیک رو از تونل VPN **بیرون** می‌بره.

## امکانات

- [x] هسته‌ی پروکسی (SOCKS5 + HTTP CONNECT + HTTP proxy)
- [x] تشخیص خودکار و fallback هوشمند اینترفیس شبکه
- [x] آیکون tray با وضعیت رنگی (سبز: فعال · خاکستری: خاموش · قرمز: خطا)
- [x] پنل کوچک با کلیک روی آیکون
- [x] داشبورد محلی: وضعیت زنده، تنظیمات، و دستور آماده برای کروم، VS Code، Git، npm، pip و ترمینال
- [x] دنبال کردن خودکار تغییر IP (عوض شدن وای‌فای یا DHCP)
- [x] انتخاب پورت و اینترفیس، autostart ویندوز، کپی آدرس پروکسی
- [x] exe مستقل ویندوز (بدون نیاز به Python)
- [ ] امضای دیجیتال exe
- [ ] پشتیبانی از مک/لینوکس

![داشبورد](docs/dashboard.png)

## محدودیت‌ها

- فقط ویندوز.
- فقط TCP و IPv4؛ از UDP پشتیبانی نمی‌کنه.
- اسم دامنه‌ها رو خود سیستم پیدا می‌کنه، پس درخواست DNS ممکنه هنوز از VPN رد بشه.

## دانلود و استفاده

۱. آخرین نسخه‌ی `TunnelSkip.exe` رو از بخش [Releases](../../releases) دانلود و اجرا کن.
۲. آیکون برنامه کنار ساعت ویندوز ظاهر می‌شه (اگه نبود، فلش `^` رو بزن). با کلیک روش پنل باز می‌شه.
۳. هر برنامه‌ای رو با پروکسی SOCKS5 یا HTTP به `127.0.0.1:9096` وصل کن. دستور آماده‌ی برنامه‌های معروف توی «تنظیمات و راهنمای اتصال» هست.

> exe امضای دیجیتال نداره، پس ویندوز ممکنه هشدار SmartScreen بده (More info → Run anyway). اگه ترجیح می‌دی، از روی سورس خودت بسازش (پایین‌تر).

### خطای «پورت توسط ویندوز رزرو شده»

اگه WSL، Docker یا Hyper-V داری، ویندوز بعد از هر ری‌استارت بازه‌هایی از پورت‌ها رو برای خودش رزرو می‌کنه و ممکنه ۹۰۹۶ هم بیفته توش. یا از منوی برنامه یه پورت دیگه انتخاب کن، یا یه بار توی PowerShell ادمین پورت رو برای خودت رزرو کن (اول برنامه رو ببند):

```powershell
net stop winnat; netsh int ipv4 add excludedportrange protocol=tcp startport=9096 numberofports=1; net start winnat
```

## اجرا از سورس

```bash
pip install -r requirements.txt
python run.py --tray
```

### گزینه‌های اجرا

```bash
python run.py              # حالت بدون رابط کاربری (چاپ وضعیت در ترمینال)
python run.py --tray       # رابط tray
python run.py --port 9097  # پورت دلخواه
python run.py --iface "Ethernet"   # اجبار به اینترفیس خاص
python run.py --console    # چاپ لاگ در کنسول
```

## ساختار پروژه

```
tunnelskip/
  proxy_core.py     # موتور اصلی پروکسی (asyncio, بدون وابستگی به UI)
  app.py            # کنترلر سطح بالا - تنظیمات + پروکسی + انتخاب اینترفیس
  tray_app.py       # آیکون و منوی tray (pystray)
  popup.py          # پنل کوچک کنار tray (Tkinter)
  dashboard.py      # داشبورد محلی در مرورگر (فقط 127.0.0.1)
  config.py         # ذخیره/بازیابی تنظیمات (%APPDATA%\TunnelSkip)
  theme.py          # رنگ‌ها، فونت و مقیاس نمایشگر
  autostart.py      # autostart از طریق HKCU Run key
  single_instance.py# جلوگیری از اجرای هم‌زمان چند نمونه
  logging_setup.py  # لاگ چرخشی
run.py              # نقطه‌ی ورود
assets/             # لوگو، فونت و صفحه‌ی داشبورد
tools/make_icons.py # ساخت لوگو و آیکون‌ها از روی هندسه
build_scripts/      # اسکریپت ساخت exe با PyInstaller
```

## ساخت exe مستقل (Windows)

```bash
build_scripts\build.bat
```

خروجی: `dist\TunnelSkip.exe`

## مشارکت

PR خوش‌اومده — خصوصاً برای پشتیبانی مک/لینوکس و نصب‌کننده‌ی ویندوز.

## لایسنس

MIT — فایل [LICENSE](LICENSE) رو ببین. © ۲۰۲۶ [یک درجه (OneDegree)](https://onedegree.ir)

فونت [Vazirmatn](https://github.com/rastikerdar/vazirmatn) با لایسنس [OFL 1.1](assets/fonts/OFL.txt) همراه برنامه است.
