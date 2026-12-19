import asyncio
import discord
from discord.ext import commands
import config
import database
import warn_utils
from webserver import start_webserver


class RPBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        database.init_db()
        cogs = ["verify", "menu_cog"]
        for cog in cogs:
            await self.load_extension(f"cogs.{cog}")
            print(f"✅ تم تحميل: {cog}")
        # إعادة ضبط رتب التحذير حسب عدد التحذيرات المخزنة
        await warn_utils.reconcile_step_roles(self)
        # مزامنة أوامر Slash (app_commands) مع Discord
        try:
            if config.GUILD_ID:
                guild = discord.Object(id=config.GUILD_ID)
                self.tree.clear_commands(guild=None)
                await self.tree.sync()
                self.tree.clear_commands(guild=guild)
                await self.tree.sync(guild=guild)
                for cog in cogs:
                    await self.reload_extension(f"cogs.{cog}")
                synced = await self.tree.sync(guild=guild)
                print(f"✅ تمت مزامنة {len(synced)} أمر/أوامر مع السيرفر {config.GUILD_ID}: {[c.name for c in synced]}")
            else:
                synced = await self.tree.sync()
                print(f"✅ تمت مزامنة {len(synced)} أمر/أوامر (عام): {[c.name for c in synced]}")
        except Exception as e:
            print(f"⚠️ خطأ في مزامنة الأوامر: {e}")

    async def on_ready(self):
        print(f"🚀 البوت يعمل الآن باسم: {self.user} (ID: {self.user.id})")


async def main():
    if not config.TOKEN:
        print("❌ التوكن غير موجود! تأكد من وضعه داخل ملف .env باسم DISCORD_TOKEN")
        return

    # شغّل سيرفر صغير للـ health check (مطلوب على الاستضافات المجانية مثل Render)
    web_runner = await start_webserver()

    bot = RPBot()
    async with bot:
        await bot.start(config.TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
