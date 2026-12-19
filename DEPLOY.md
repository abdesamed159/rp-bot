# نقل البوت إلى استضافة دائمة (24/7) بدون بطاقة

أضفت ملفات جاهزة:
- `Dockerfile` — تشغيل البوت في حاوية
- `render.yaml` — إعدادات النشر على Render (خطة مجانية)
- `webserver.py` — سيرفر صغير `/` و `/health` على المنفذ 10000 عشان الاستضافة تشوف البوت "حي"
- `.env.deploy.example` — قالب المتغيرات

## الحل المجاني بدون بطاقة: Render + UptimeRobot

> Render الحساب مجاني وبدون بطاقة، لكن الخطة المجانية تنام بعد 15 دقيقة بدون زيارة.
> نحل المشكلة بـ UptimeRobot (مجاني) يزور `/` كل 5 دقائق عشان البوت يبقى شغال.
> 750 ساعة مجانية بالشهر = 31 يوم، يعني يكفي 24/7 طول الشهر.

### الخطوات (تحتاج حساب GitHub فقط، بدون بطاقة)

1. أنشئ حساب GitHub مجاني: https://github.com/signup
2. ارفع مجلد `rp-bot` إلى مستودع جديد (Private أو Public):
   - افتح GitHub → **New repository** →ologie اسمه `rp-bot` → أنشئه.
   - ارفع الملفات (كل الملفات داخل المجلد عدا `.env` و `rp-bot-deploy.zip` والـ txt القديمة).
3. سجّل في Render بحساب GitHub: https://dashboard.render.com/register
4. من لوحة Render: **New → Blueprint** → اختر المستودع `rp-bot` → **Apply**.
   (أو **New → Web Service** → اختر المستودع → الصق محتوى `render.yaml`).
5. في متغيرات البيئة (Environment) تأكد:
   - `DISCORD_TOKEN` = توكن البوت (بدون مسافات)
   - `GUILD_ID` = 1555594495993847839
   - `PORT` = 10000
6. انتظر البناء (Build). afterward افتح رابط الخدمة: يجب تشوف كلمة `OK`.
7. افتح https://uptimerobot.com وسجّل مجانًا → **Add New Monitor**:
   - Type: HTTP(S)
   - URL: `https://اسم-الخدمة.onrender.com/`
   - Monitoring Interval: 5 minutes
   - احفظ.

البوت الآن شغّال 24/7 حتى لو طفيت البيسي.

### تحديث البوت لاحقًا
كل ما تعدّل كود: اعمل `git push` و Render يعيد النشر تلقائيًا.

### ملاحظات مهمة
- لا ترفع ملف `.env` إلى GitHub أبدًا (فيه التوكن). `DISCORD_TOKEN` يُوضع في Render فقط.
- إذا ظهرت رسالة "Application did not respond"، تأكد أن الـ monitor يضرب كل 5 دقائق.
- اللوقات: Render Dashboard → Service → Logs.
- الملف `rpbot.db` يتولد تلقائيًا؛ على Render المجاني يُحذف عند إعادة النشر (بيانات الاقتصاد تعود للافتراضي). إن أردت حفظ دائم، قل لي أحوّله لقاعدة Render Postgres المجانية (تنتهي بعد 30 يوم)， أو تHist بسيطة.

---

## بديل بدون GitHub تقريبًا: Koyeb / Fly.io / Railway
كلها تحتاج حساب (بعضها بطاقة). الأسهل بدون بطاقة هو Render + UptimeRobot فوق.
