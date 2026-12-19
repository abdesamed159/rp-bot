import os
from dotenv import load_dotenv

load_dotenv()


def _int(name: str) -> int:
    try:
        return int(os.getenv(name, "0"))
    except ValueError:
        return 0


TOKEN = os.getenv("DISCORD_TOKEN", "")
GUILD_ID = _int("GUILD_ID")
APPROVAL_CHANNEL_ID = _int("APPROVAL_CHANNEL_ID")
EVENTS_CHANNEL_ID = _int("EVENTS_CHANNEL_ID")
CITIZEN_ROLE_ID = 1555594495993847839
VERIFIED_ROLE_ID = 1582456045073342556
VERIFY_CHANNEL_ID = 1582457510592253952
STAFF_ROLE_ID = _int("STAFF_ROLE_ID")
TICKET_CATEGORY_ID = _int("TICKET_CATEGORY_ID")
TIMEZONE = os.getenv("TIMEZONE", "Africa/Algiers")

# إعدادات الاقتصاد (تقدر تغيرها)
CURRENCY = "💵"
START_CASH = 500
WORK_COOLDOWN = 60 * 60          # ساعة
WORK_MIN, WORK_MAX = 100, 300
DAILY_COOLDOWN = 24 * 60 * 60    # يوم
DAILY_AMOUNT = 500
WELCOME_CHANNEL_ID = 1582460183211151431

# --- IDs للأوامر moderation/select menu ---
BAN_ROLE_ID = 1555629302999945318
KICK_ROLE_ID = 1555629376962560111
TIMEOUT_ROLE_ID = 1555629511180296213
# رتب التحذير (أكثر من رتبة). تقدر تضيف/تعدل الأرقام هنا مباشرة.
WARN_ROLE_IDS = [
    1582418762043363408,
    1582418678824046713,
]
# للتوافق مع الإعداد القديم (إن وُجد WARN_ROLE_ID في .env)
WARN_ROLE_ID = _int("WARN_ROLE_ID")
HIGH_ACCESS_ROLE_ID = 1555594631020814406
# رتبة أوامر الروم: مسح / قفل / فتح فقط
CHANNEL_MOD_ROLE_ID = 1582420035014623293
# رتبة: إسكات / معلومات / تحذير
MUTE_INFO_WARN_ROLE_ID = 1582419898611802304
# رتب التحذير العادي تُعطى للعضو حسب عدد تحذيراته (1 → 2 → 3)
WARN_STEP_ROLE_IDS = [
    1561429437663154326,
    1583880246640255187,
    1583880564056793098,
]
# رتب تحذير الإدارة (بلاك ورن) تُعطى حسب عدد تحذيرات الإدارة
BLACK_WARN_STEP_ROLE_IDS = [
    1583880652871434381,
    1583880740163289241,
    1583880783184265479,
]
LOG_CHANNEL_ID = 1580684467876667402
# الروم الخاص بالتنبيه عندما يصل العضو إلى الحد الأقصى للتحذيرات
MAX_WARNING_CHANNEL_ID = 1580684480178429962
# الحد الأقصى للتحذيرات لعضو واحد
WARNING_LIMIT = 3