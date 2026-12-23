<div align="center">
  <img src="assets/logo.svg" width="96" alt="TunnelSkip">
  <h1>TunnelSkip</h1>
  <p><b>ابزار split-tunnel برای توسعه‌دهنده‌ها</b></p>
  <p><a href="../../releases/latest">دانلود برای ویندوز</a> · <a href="README.en.md">English</a> · ساخته‌شده توسط <a href="https://onedegree.ir">یک درجه</a></p>
  <img src="docs/panel.png" width="320" alt="پنل TunnelSkip">
</div>

خیلی‌ها مجبورن VPN رو همیشه روشن نگه دارن، چون ابزارشون به IP حساسه. ولی سایت‌های بانکی، دولتی و خیلی از سایت‌های ایرانی با VPN باز نمی‌شن. نتیجه‌اش اینه که هر بار باید VPN رو خاموش کنی، کارت رو انجام بدی و دوباره روشنش کنی.

با TunnelSkip **VPN روشن می‌مونه** و فقط سایت‌ها و برنامه‌هایی که خودت می‌گی مستقیم وصل می‌شن؛ حتی وقتی VPN روی حالت TUN کل سیستم رو گرفته.

## شروع سریع: سایت‌های ایرانی مستقیم، بقیه با VPN

۱. [TunnelSkip.exe](../../releases/latest) رو دانلود و اجرا کن. نصب لازم نداره.

۲. توی کروم افزونه‌ی [Proxy SwitchyOmega 3 (ZeroOmega)](https://chromewebstore.google.com/detail/pfnededegaaopdmhkdmcofjmoldfiped) رو نصب کن. نسخه‌ی اصلی SwitchyOmega دیگه به‌روز نمی‌شه و این ادامه‌ی همونه. چند افزونه با اسم مشابه هست؛ از همین لینک برو.

۳. توی تنظیمات افزونه **New profile ← Proxy Profile** رو بزن، اسمش رو `TunnelSkip` بذار و این‌ها رو وارد کن:

| Protocol | Server | Port |
|---|---|---|
| HTTP | `127.0.0.1` | `9096` |

۴. توی پروفایل **auto switch** یه شرط **Host wildcard** با این مقدار بساز و روی `TunnelSkip` بذار:

   ```text
   *.ir
   ```

   بعد **Default** رو این‌جوری انتخاب کن:
   - VPN روی حالت TUN هست (کل سیستم): `[Direct]`
   - VPN فقط یه پورت پروکسی می‌ده: یه Proxy Profile دیگه با همون پورت بساز و اون رو بذار

۵. **Apply changes** رو بزن و از آیکون افزونه **auto switch** رو انتخاب کن. سایت‌های ایرانی بدون `.ir` (مثل `digikala.com`) رو جدا اضافه کن.

## برای Claude Code و Codex

این مخزن یه [اسکیل](skills/tunnelskip/SKILL.md) داره. با اون، ایجنت وقتی سایت ایرانی با VPN باز نشد خودش یه بار مستقیم امتحان می‌کنه، یا وقتی بگی «مستقیم تست کن». VPN رو خاموش نمی‌کنه و سرویس‌های حساس به IP رو از این مسیر نمی‌فرسته.

ساده‌ترین راه اینه که همین متن رو به ایجنتت بدی:

```text
Install the skill from https://github.com/sajabootorabi-bit/tunnelskip (skills/tunnelskip/SKILL.md) for my user account, then test it with a .ir site.
```

یا دستی، توی PowerShell:

```powershell
$u = "https://raw.githubusercontent.com/sajabootorabi-bit/tunnelskip/main/skills/tunnelskip/SKILL.md"
foreach ($d in "$HOME\.claude\skills\tunnelskip", "$HOME\.agents\skills\tunnelskip") {
  New-Item -ItemType Directory -Force $d | Out-Null
  Invoke-WebRequest $u -OutFile "$d\SKILL.md" -UseBasicParsing
}
```

پوشه‌ی `.claude` برای Claude Code و `.agents` برای Codex هست. بعدش یه سشن تازه باز کن.

## این چیه، این چی نیست

- ✅ یه ابزار **split-tunnel** ساده: کارت شبکه رو خودش پیدا می‌کنه، یا خودت انتخابش می‌کنی.
- ✅ کاملاً لوکاله؛ فقط روی `127.0.0.1` گوش می‌ده و هیچ داده‌ای به جایی ارسال نمی‌کنه.
- ❌ ابزار دور زدن فیلترینگ نیست — برعکس، ترافیک رو از تونل VPN **بیرون** می‌بره.

## امکانات

- [x] هسته‌ی پروکسی (SOCKS5 + HTTP CONNECT + HTTP proxy)
- [x] تشخیص خودکار و fallback هوشمند اینترفیس شبکه
- [x] آیکون tray با وضعیت رنگی (سبز: فعال · خاکستری: خاموش · قرمز: خطا)
- [x] پنل کوچک با کلیک روی آیکون
- [x] داشبورد محلی: وضعیت زنده، تنظیمات، و دستور آماده برای SwitchyOmega، VS Code، Git، npm، pip و ترمینال
- [x] دنبال کردن خودکار تغییر IP (عوض شدن وای‌فای یا DHCP)
- [x] انتخاب پورت و اینترفیس، autostart ویندوز، کپی آدرس پروکسی
- [x] exe مستقل ویندوز (بدون نیاز به Python)
- [ ] امضای دیجیتال exe
- [ ] پشتیبانی از مک/لینوکس

![داشبورد](docs/dashboard.png)

## محدودیت‌ها

- فقط ویندوز.
- فقط TCP و IPv4؛ از UDP پشتیبانی نمی‌کنه.
- اسم دامنه‌ها رو معمولاً خود سیستم پیدا می‌کنه، پس درخواست DNS ممکنه هنوز از VPN رد بشه.
- اگه VPN آدرس جعلی بده (FakeIP)، برنامه از DNS کارت شبکه‌ی خودت می‌پرسه. ولی اگه VPN اون رو هم بسته باشه، باید FakeIP یا strict route رو توی برنامه‌ی VPN خاموش کنی.
- اگه VPN گزینه‌ی kill switch داشته باشه و روشن باشه، مسیر مستقیم رو هم می‌بنده.
- سایتی که مستقیم باز می‌کنی IP واقعی تو رو می‌بینه. سرویس‌های حساس به IP رو از این مسیر نفرست.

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
  direct_dns.py     # پیدا کردن آدرس واقعی سایت در حالت TUN/FakeIP
  config.py         # ذخیره/بازیابی تنظیمات (%APPDATA%\TunnelSkip)
  theme.py          # رنگ‌ها، فونت و مقیاس نمایشگر
  autostart.py      # autostart از طریق HKCU Run key
  single_instance.py# جلوگیری از اجرای هم‌زمان چند نمونه
  logging_setup.py  # لاگ چرخشی
run.py              # نقطه‌ی ورود
assets/             # لوگو، فونت و صفحه‌ی داشبورد
tools/make_icons.py # ساخت لوگو و آیکون‌ها از روی هندسه
skills/tunnelskip/  # اسکیل Claude Code و Codex
tests/              # python -m unittest discover tests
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
