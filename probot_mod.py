from datetime import timedelta
import discord
from discord.ext import commands

import warn_utils


class ProBotModCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _can_act_on(self, ctx: commands.Context, member: discord.Member, action_name: str) -> bool:
        if member.id == ctx.author.id:
            await ctx.send(f"⚠️ لا يمكنك تنفيذ **{action_name}** على نفسك.")
            return False

        if member.id == self.bot.user.id:
            await ctx.send(f"⚠️ لا يمكنني تنفيذ **{action_name}** على نفسي.")
            return False

        if ctx.author != ctx.guild.owner and member.top_role >= ctx.author.top_role:
            await ctx.send(f"⚠️ رتبة {member.mention} أعلى من رتبتك أو تساويها.")
            return False

        if member.top_role >= ctx.guild.me.top_role:
            await ctx.send(f"⚠️ رتبة {member.mention} أعلى من رتبة البوت أو تساويها، ارفع رتبة البوت أولاً.")
            return False

        return True

    @commands.command(name="بند", aliases=["ban"])
    @commands.has_permissions(ban_members=True)
    async def cmd_ban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "بدون سبب"):
        if not await self._can_act_on(ctx, member, "الباند"):
            return

        await member.ban(reason=f"{reason} | بواسطة {ctx.author}")
        await ctx.send(f"🔨 تم تبنيد {member.mention} | السبب: **{reason}**")

    @commands.command(name="طرد", aliases=["kick"])
    @commands.has_permissions(kick_members=True)
    async def cmd_kick(self, ctx: commands.Context, member: discord.Member, *, reason: str = "بدون سبب"):
        if not await self._can_act_on(ctx, member, "الطرد"):
            return

        await member.kick(reason=f"{reason} | بواسطة {ctx.author}")
        await ctx.send(f"👢 تم طرد {member.mention} | السبب: **{reason}**")

    @commands.command(name="اسكت", aliases=["mute", "timeout"])
    @commands.has_permissions(moderate_members=True)
    async def cmd_mute(
        self,
        ctx: commands.Context,
        member: discord.Member,
        minutes: int = 10,
        *,
        reason: str = "مخالفة القوانين",
    ):
        if minutes < 1 or minutes > 40320:
            await ctx.send("⚠️ المدة يجب أن تكون بين **1** و **40320** دقيقة (28 يوماً).")
            return

        if not await self._can_act_on(ctx, member, "الإسكات"):
            return

        until = discord.utils.utcnow() + timedelta(minutes=minutes)
        await member.timeout(until, reason=f"{reason} | بواسطة {ctx.author}")
        await ctx.send(f"🔇 تم إسكات {member.mention} لمدة **{minutes}** دقيقة | السبب: **{reason}**")

    @commands.command(name="فك_اسكات", aliases=["unmute"])
    @commands.has_permissions(moderate_members=True)
    async def cmd_unmute(self, ctx: commands.Context, member: discord.Member, *, reason: str = "فك الإسكات"):
        if member.timed_out_until is None:
            await ctx.send(f"ℹ️ {member.mention} غير مسكّت حالياً.")
            return

        await member.timeout(None, reason=f"{reason} | بواسطة {ctx.author}")
        await ctx.send(f"🔊 تم فك الإسكات عن {member.mention}.")

    @commands.command(name="مسح", aliases=["clear", "مسح_شات"])
    @commands.has_permissions(manage_messages=True)
    async def cmd_clear(self, ctx: commands.Context, amount: int = 10):
        if amount < 1 or amount > 100:
            await ctx.send("⚠️ اكتب عدداً بين **1** و **100**.")
            return

        deleted = await ctx.channel.purge(limit=amount + 1)
        msg = await ctx.send(f"🧹 تم مسح **{max(len(deleted) - 1, 0)}** رسالة.")
        await msg.delete(delay=4)

    @commands.command(name="تحذير", aliases=["warn"])
    @commands.has_permissions(moderate_members=True)
    async def cmd_warn(self, ctx: commands.Context, member: discord.Member, *, reason: str = "مخالفة القوانين"):
        if member.bot:
            await ctx.send("⚠️ لا يمكن تحذير البوتات.")
            return

        warn_id = await warn_utils.issue_warning(
            self.bot,
            member,
            reason,
            executor=ctx.author,
            details="تحذير رسمي",
        )
        await ctx.send(f"✅ تم تحذير {member.mention} وإرسال التفاصيل له في الخاص. (رقم التحذير: #{warn_id})")

    @commands.command(name="قفل", aliases=["lock"])
    @commands.has_permissions(manage_channels=True)
    async def cmd_lock(self, ctx: commands.Context, *, reason: str = "قفل الروم مؤقتاً"):
        if not isinstance(ctx.channel, discord.TextChannel):
            await ctx.send("⚠️ هذا الأمر يعمل داخل الرومات النصية فقط.")
            return

        overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = False
        await ctx.channel.set_permissions(
            ctx.guild.default_role,
            overwrite=overwrite,
            reason=f"{reason} | بواسطة {ctx.author}",
        )
        await ctx.send(f"🔒 تم قفل {ctx.channel.mention} | السبب: **{reason}**")

    @commands.command(name="فك_قفل", aliases=["unlock"])
    @commands.has_permissions(manage_channels=True)
    async def cmd_unlock(self, ctx: commands.Context):
        if not isinstance(ctx.channel, discord.TextChannel):
            await ctx.send("⚠️ هذا الأمر يعمل داخل الرومات النصية فقط.")
            return

        overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = None
        await ctx.channel.set_permissions(
            ctx.guild.default_role,
            overwrite=overwrite,
            reason=f"فك قفل الروم | بواسطة {ctx.author}",
        )
        await ctx.send(f"🔓 تم فك قفل {ctx.channel.mention}.")

    @commands.command(name="معلومات", aliases=["user", "userinfo"])
    async def cmd_userinfo(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        roles = [r.mention for r in target.roles if r != ctx.guild.default_role]
        roles_text = ", ".join(roles[:10]) if roles else "لا توجد رتب"

        embed = discord.Embed(
            title="📋 معلومات العضو",
            color=target.color if target.color.value else discord.Color.blue(),
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="الاسم", value=target.mention, inline=True)
        embed.add_field(name="الـ ID", value=f"`{target.id}`", inline=True)
        embed.add_field(
            name="تاريخ إنشاء الحساب",
            value=discord.utils.format_dt(target.created_at, style="R"),
            inline=False,
        )
        embed.add_field(
            name="تاريخ دخول السيرفر",
            value=discord.utils.format_dt(target.joined_at, style="R") if target.joined_at else "غير معروف",
            inline=False,
        )
        embed.add_field(name="الرتب", value=roles_text, inline=False)

        await ctx.send(embed=embed)

    @cmd_ban.error
    @cmd_kick.error
    @cmd_mute.error
    @cmd_unmute.error
    @cmd_clear.error
    @cmd_warn.error
    @cmd_lock.error
    @cmd_unlock.error
    @cmd_userinfo.error
    async def mod_errors(self, ctx: commands.Context, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("⛔ ليس لديك صلاحية لاستخدام هذا الأمر.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("⛔ البوت يفتقر إلى الصلاحية المطلوبة في هذا السيرفر.")
        elif isinstance(error, commands.MemberNotFound):
            await ctx.send("⚠️ لم أجد هذا العضو، تأكد من المنشن أو الـ ID.")
        elif isinstance(error, commands.BadArgument):
            await ctx.send("⚠️ تأكد من كتابة الأمر والمنشن أو العدد بشكل صحيح.")


async def setup(bot: commands.Bot):
    await bot.add_cog(ProBotModCog(bot))