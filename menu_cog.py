import discord
from discord import app_commands
from discord.ext import commands
from datetime import timedelta

import config
import database
import warn_utils


ACTION_LABELS = {
    "ban": "BAN",
    "kick": "KICK",
    "mute": "TIMEOUT",
    "warn": "WARN",
    "unwarn": "UNWARN",
    "blackwarn": "BLACK WARN",
    "unblackwarn": "UNBLACK WARN",
    "clear": "CLEAR",
    "lock": "LOCK",
    "unlock": "UNLOCK",
    "userinfo": "USERINFO",
}

ACTION_COLORS = {
    "ban": discord.Color.red(),
    "kick": discord.Color.orange(),
    "mute": discord.Color.gold(),
    "warn": discord.Color.yellow(),
    "unwarn": discord.Color.green(),
    "blackwarn": discord.Color.dark_red(),
    "unblackwarn": discord.Color.green(),
    "clear": discord.Color.blurple(),
    "lock": discord.Color.dark_grey(),
    "unlock": discord.Color.teal(),
    "userinfo": discord.Color.blue(),
}

ACTION_DESCRIPTIONS = {
    "ban": "حظر العضو من السيرفر",
    "kick": "طرد العضو من السيرفر",
    "mute": "إسكات العضو مؤقتًا",
    "warn": "تحذير العضو (رسالة في الخاص)",
    "unwarn": "إزالة تحذير وحذف رسالته من الخاص",
    "blackwarn": "بلاك ورن إداري (رسالة في الخاص)",
    "unblackwarn": "إزالة البلاك ورن وحذف رسالته من الخاص",
    "clear": "مسح رسائل الروم",
    "lock": "قفل الروم",
    "unlock": "فتح الروم",
    "userinfo": "عرض معلومات العضو",
}

UNIT_OPTIONS = {
    "دقيقة": 1,
    "ساعة": 60,
    "يوم": 1440,
    "أسبوع": 10080,
}


def _is_image_url(url: str) -> bool:
    lower = url.lower().split("?")[0]
    return lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"))


async def log_action(
    bot: commands.Bot,
    action: str,
    target,
    reason: str,
    executor: discord.abc.User,
    details: str | None = None,
    evidence: str | None = None,
):
    channel = bot.get_channel(config.LOG_CHANNEL_ID)
    action_name = ACTION_LABELS.get(action, action.upper())
    embed = discord.Embed(
        title=f"📝 {action_name}",
        color=ACTION_COLORS.get(action, discord.Color.blurple()),
        timestamp=discord.utils.utcnow(),
    )
    embed.add_field(name="العملية", value=action_name, inline=True)
    embed.add_field(name="المنفذ", value=f"{executor.mention} ({executor.id})", inline=True)
    embed.add_field(name="الهدف", value=f"{target.mention} ({target.id})", inline=True)
    embed.add_field(name="السبب", value=reason, inline=False)
    embed.add_field(name="التفاصيل", value=details or "لا يوجد", inline=False)
    if evidence:
        embed.add_field(name="الدليل", value=evidence, inline=False)
        if _is_image_url(evidence):
            embed.set_image(url=evidence)

    if channel:
        try:
            await channel.send(embed=embed)
        except Exception:
            pass

    # فقط الأعضاء يستلمون رسالة خاص. التحذيرات يرسلها warn_utils عشان تخزّن معرّف الرسالة.
    if action not in ("warn", "blackwarn", "unblackwarn") and isinstance(target, discord.Member):
        try:
            await target.send(
                content="تم اتخاذ إجراء بحقك داخل السيرفر. هذه تفاصيل الإجراء:",
                embed=embed,
            )
        except Exception:
            pass


class RobustView(discord.ui.View):
    """View that reports callback errors to the user instead of silently failing."""

    def __init__(self, *, timeout: float | None = 180):
        super().__init__(timeout=timeout)

    async def on_error(self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item):
        try:
            msg = f"❌ حدث خطأ أثناء معالجة '{getattr(item, 'placeholder', type(item).__name__)}': {error}"
            if not interaction.response.is_done():
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await interaction.followup.send(msg, ephemeral=True)
        except Exception:
            pass
        print(f"❌ View error: {error}")


class ActionSelect(discord.ui.Select):
    """One grouped dropdown (members / channel / info)."""

    def __init__(self, actions: list[str], placeholder: str):
        options = [
            discord.SelectOption(
                label="timeout" if a == "mute" else a,
                value=a,
                description=ACTION_DESCRIPTIONS.get(a, ""),
            )
            for a in actions
        ]
        super().__init__(placeholder=placeholder, options=options, min_values=1, max_values=1)

    async def callback(self, interaction: discord.Interaction):
        action = self.values[0]

        if action in ("clear", "lock", "unlock"):
            modal = ChannelActionModal(action)
            if not interaction.response.is_done():
                await interaction.response.send_modal(modal)
            else:
                await interaction.followup.send_modal(modal)
            return

        view = RobustView(timeout=180)
        view.add_item(TargetSelect(action))
        content = f"اختر العضو المستهدف لعملية **{ACTION_LABELS.get(action, action.upper())}**."
        if not interaction.response.is_done():
            await interaction.response.edit_message(content=content, view=view)
        else:
            await interaction.edit_original_response(content=content, view=view)


class TargetSelect(discord.ui.UserSelect):
    """Select menu for choosing the target member."""

    def __init__(self, action: str):
        super().__init__(placeholder="اختر العضو المستهدف", min_values=1, max_values=1)
        self.action = action

    async def callback(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.edit_message(content="❌ هذا الأمر يعمل داخل السيرفر فقط.", view=None)
            return

        selected_id = int(self.values[0].id)
        member_obj = interaction.guild.get_member(selected_id)
        if member_obj is None:
            try:
                member_obj = await interaction.guild.fetch_member(selected_id)
            except Exception:
                member_obj = None

        if member_obj is None:
            await interaction.response.edit_message(content="❌ العضو غير موجود في السيرفر.", view=None)
            return

        if member_obj.id == interaction.user.id and self.action != "userinfo":
            await interaction.response.edit_message(content="❌ لا يمكنك اختيار نفسك.", view=None)
            return
        if member_obj.bot and self.action != "userinfo":
            await interaction.response.edit_message(content="❌ لا يمكن اختيار بوت.", view=None)
            return

        punitive = self.action in ("ban", "kick", "mute")
        if punitive and config.HIGH_ACCESS_ROLE_ID and any(r.id == config.HIGH_ACCESS_ROLE_ID for r in member_obj.roles):
            await interaction.response.edit_message(
                content=f"❌ لا يمكن اختيار {member_obj.mention} لأنه يملك رتبة الحماية (High Access).",
                view=None,
            )
            return

        if punitive:
            me = interaction.guild.me
            if me and member_obj.top_role >= me.top_role:
                await interaction.response.edit_message(
                    content=f"❌ لا يمكن تنفيذ الإجراء على {member_obj.mention} لأن رتبته أعلى من رتبة البوت أو مساوية لها.",
                    view=None,
                )
                return

        if self.action == "userinfo":
            embed = _userinfo_embed(member_obj, interaction.guild)
            if not interaction.response.is_done():
                await interaction.response.edit_message(content=None, embed=embed, view=None)
            else:
                await interaction.edit_original_response(content=None, embed=embed, view=None)
            return

        if self.action in ("unwarn", "unblackwarn"):
            kind = "black" if self.action == "unblackwarn" else "normal"
            label = "بلاك ورن" if kind == "black" else "تحذيرات"
            warnings = database.active_warnings(interaction.guild.id, member_obj.id, kind)
            from_history = False
            if not warnings:
                # التحذيرات القديمة ضاعت من قاعدة البيانات بعد إعادة النشر؛ نبحث في الخاص.
                warnings = await warn_utils.find_dm_warnings(interaction.client, member_obj.id, kind)
                from_history = bool(warnings)
            if not warnings:
                await interaction.response.edit_message(
                    content=f"ℹ️ لا توجد {label} نشطة على {member_obj.mention}.",
                    view=None,
                )
                return
            view = RobustView(timeout=180)
            view.add_item(WarnSelect(member_obj, warnings, kind, from_history=from_history))
            await interaction.response.edit_message(
                content=f"اختر {'البلاك ورن' if kind == 'black' else 'التحذير'} الذي تريد إزالته من {member_obj.mention}:",
                view=view,
            )
            return

        if self.action == "mute":
            view = RobustView(timeout=180)
            view.add_item(UnitSelect(self.action, member_obj))
            if not interaction.response.is_done():
                await interaction.response.edit_message(
                    content=f"اختر وحدة مدة الـ timeout لـ {member_obj.mention}:",
                    view=view,
                )
            else:
                await interaction.edit_original_response(
                    content=f"اختر وحدة مدة الـ timeout لـ {member_obj.mention}:",
                    view=view,
                )
        else:
            modal = PunishModal(self.action, member_obj)
            if not interaction.response.is_done():
                await interaction.response.send_modal(modal)
            else:
                await interaction.followup.send_modal(modal)


class WarnSelect(discord.ui.Select):
    """Select which active warning to remove."""

    def __init__(self, member: discord.Member, warnings: list, kind: str = "normal", from_history: bool = False):
        options = []
        for index, w in enumerate(warnings[:25]):
            label = (
                f"#{index + 1} قديم - {w['reason']}"
                if from_history
                else f"#{w['id']} - {w['reason']}"
            )[:100]
            description = (w["details"] or "تحذير رسمي")[:100]
            options.append(discord.SelectOption(label=label, value=str(w["id"]), description=description))
        options.append(
            discord.SelectOption(label="clear all", value="all", description="تصفير كل التحذيرات دفعة واحدة")
        )
        placeholder = "اختر البلاك ورن..." if kind == "black" else "اختر التحذير..."
        super().__init__(placeholder=placeholder, options=options, min_values=1, max_values=1)
        self.member = member
        self.warnings = warnings
        self.kind = kind
        self.from_history = from_history

    async def callback(self, interaction: discord.Interaction):
        selected = self.values[0]
        if selected == "all":
            removed = await warn_utils.remove_all_warnings(
                interaction.client,
                self.member,
                self.kind,
            )
            text = f"✅ تم تصفير كل التحذيرات من {self.member.mention} ({removed} تحذيرًا)."
        elif self.from_history:
            warn_id = int(selected)
            deleted = await warn_utils.remove_dm_warning(
                interaction.client,
                warn_id,
                interaction.user,
                self.kind,
                interaction.guild.id,
                self.member.id,
            )
            name = "البلاك ورن" if self.kind == "black" else "التحذير"
            text = (
                f"✅ تمت إزالة {name} القديم من {self.member.mention} وحذف رسالته من الخاص."
                if deleted
                else f"✅ تمت إزالة {name} القديم من {self.member.mention}. (رسالة الخاص غير موجودة أو تعذّر حذفها)"
            )
        else:
            warn_id = int(selected)
            deleted = await warn_utils.remove_warning(interaction.client, warn_id, interaction.user)
            name = "البلاك ورن" if self.kind == "black" else "التحذير"
            display = f" **#{warn_id}**"
            text = (
                f"✅ تمت إزالة {name}{display} من {self.member.mention} وحذف رسالته من الخاص."
                if deleted
                else f"✅ تمت إزالة {name}{display} من {self.member.mention}. (رسالة الخاص غير موجودة أو تعذّر حذفها)"
            )
        if not interaction.response.is_done():
            await interaction.response.edit_message(content=text, view=None)
        else:
            await interaction.edit_original_response(content=text, view=None)


class UnitSelect(discord.ui.Select):
    """Select for choosing the unit of mute duration."""

    def __init__(self, action: str, member: discord.Member):
        self.action = action
        self.member = member
        options = [discord.SelectOption(label=label, value=label) for label in UNIT_OPTIONS]
        super().__init__(placeholder="اختر وحدة المدة...", options=options, min_values=1, max_values=1)

    async def callback(self, interaction: discord.Interaction):
        unit = self.values[0]
        modal = PunishModal(
            self.action,
            self.member,
            unit_multiplier=UNIT_OPTIONS[unit],
            unit_name=unit,
        )
        if not interaction.response.is_done():
            await interaction.response.send_modal(modal)
        else:
            await interaction.followup.send_modal(modal)


class PunishModal(discord.ui.Modal):
    """Modal for entering the reason (and duration for mute) and evidence."""

    def __init__(
        self,
        action: str,
        member: discord.Member,
        unit_multiplier: int = 1,
        unit_name: str = "دقيقة",
        kind: str = "normal",
    ):
        title_action = ACTION_LABELS.get(action, action.upper())
        super().__init__(title=f"{title_action} - {member.display_name}"[:45])
        self.action = action
        self.member = member
        self.unit_multiplier = unit_multiplier
        self.unit_name = unit_name
        self.kind = kind

        self.reason_input = discord.ui.TextInput(
            label="السبب (مطلوب)",
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=500,
            placeholder="اكتب سبب الإجراء...",
        )
        self.evidence_input = discord.ui.TextInput(
            label="الدليل (رابط صورة يفضل) - اختياري",
            style=discord.TextStyle.short,
            required=False,
            max_length=500,
            placeholder="https://... (image link)",
        )

        if action == "mute":
            self.duration_input = discord.ui.TextInput(
                label=f"المدة ({unit_name}) - رقم فقط",
                style=discord.TextStyle.short,
                required=True,
                max_length=4,
                placeholder="مثال: 2",
            )
            self.add_item(self.duration_input)
            self.add_item(self.reason_input)
            self.add_item(self.evidence_input)
        else:
            self.add_item(self.reason_input)
            self.add_item(self.evidence_input)

    async def on_submit(self, interaction: discord.Interaction):
        reason = str(self.reason_input.value).strip()
        evidence = str(self.evidence_input.value).strip() or None
        minutes = None
        details = (
            "تحذير رسمي"
            if self.action == "warn"
            else ("بلاك ورن إداري" if self.action == "blackwarn" else None)
        )

        if self.action == "mute":
            raw = str(self.duration_input.value).strip()
            try:
                number = int(raw)
            except ValueError:
                await interaction.response.send_message("⚠️ المدة يجب أن تكون رقمًا صحيحًا.", ephemeral=True)
                return
            if number < 1:
                await interaction.response.send_message("⚠️ المدة يجب أن تكون أكبر من 0.", ephemeral=True)
                return
            minutes = number * self.unit_multiplier
            details = f"{number} {self.unit_name} ({minutes} دقيقة)"

        member = self.member
        if interaction.guild:
            fresh = interaction.guild.get_member(member.id)
            if fresh is not None:
                member = fresh

        try:
            if self.action == "ban":
                await member.ban(reason=f"{reason} | بواسطة {interaction.user}")
                await log_action(interaction.client, "ban", member, reason, executor=interaction.user, details=details, evidence=evidence)
                await interaction.response.send_message(f"✅ تم حظر {member.mention}.", ephemeral=True)

            elif self.action == "kick":
                await member.kick(reason=f"{reason} | بواسطة {interaction.user}")
                await log_action(interaction.client, "kick", member, reason, executor=interaction.user, details=details, evidence=evidence)
                await interaction.response.send_message(f"✅ تم طرد {member.mention}.", ephemeral=True)

            elif self.action == "mute":
                until = discord.utils.utcnow() + timedelta(minutes=minutes)
                await member.timeout(until, reason=f"{reason} | بواسطة {interaction.user}")
                await log_action(interaction.client, "mute", member, reason, executor=interaction.user, details=details, evidence=evidence)
                await interaction.response.send_message(
                    f"✅ تم إعطاء تايم اوت لـ {member.mention} لمدة {details}.",
                    ephemeral=True,
                )

            elif self.action in ("warn", "blackwarn"):
                kind = "black" if self.action == "blackwarn" else "normal"
                noun = "إصدار بلاك ورن إداري" if kind == "black" else "تحذير"
                warn_id = await warn_utils.issue_warning(
                    interaction.client,
                    member,
                    reason,
                    executor=interaction.user,
                    details=details,
                    evidence=evidence,
                    kind=kind,
                )
                await interaction.response.send_message(
                    f"✅ تم {noun} لـ {member.mention} وإرسال التفاصيل له في الخاص. (رقم التحذير: #{warn_id})",
                    ephemeral=True,
                )
        except discord.Forbidden:
            await interaction.response.send_message("❌ لا أملك صلاحية تنفيذ هذا الإجراء (تحقق من رتبة البوت وصلاحياته).", ephemeral=True)
        except discord.HTTPException as e:
            await interaction.response.send_message(f"❌ فشل تنفيذ الإجراء: {e}", ephemeral=True)


class ChannelActionModal(discord.ui.Modal):
    """Modal for clear / lock / unlock actions."""

    def __init__(self, action: str):
        super().__init__(title=f"{ACTION_LABELS[action]} - إدارة الروم")
        self.action = action
        if action == "clear":
            self.amount_input = discord.ui.TextInput(
                label="عدد الرسائل (1-100)",
                style=discord.TextStyle.short,
                required=True,
                max_length=3,
                placeholder="مثال: 10",
            )
            self.add_item(self.amount_input)
        else:
            self.reason_input = discord.ui.TextInput(
                label="السبب (اختياري)",
                style=discord.TextStyle.short,
                required=False,
                max_length=200,
                placeholder="سبب القفل أو الفتح",
            )
            self.add_item(self.reason_input)

    async def on_submit(self, interaction: discord.Interaction):
        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel) or not interaction.guild:
            await interaction.response.send_message("❌ هذا الإجراء يعمل داخل الرومات النصية فقط.", ephemeral=True)
            return

        try:
            if self.action == "clear":
                try:
                    amount = int(str(self.amount_input.value).strip())
                except ValueError:
                    await interaction.response.send_message("⚠️ اكتب عددًا صحيحًا.", ephemeral=True)
                    return
                if amount < 1 or amount > 100:
                    await interaction.response.send_message("⚠️ العدد يجب أن يكون بين **1** و **100**.", ephemeral=True)
                    return
                deleted = await channel.purge(limit=amount)
                await log_action(
                    interaction.client,
                    "clear",
                    channel,
                    "مسح رسائل الروم",
                    executor=interaction.user,
                    details=f"تم مسح {len(deleted)} رسالة",
                )
                await interaction.response.send_message(f"✅ تم مسح **{len(deleted)}** رسالة.", ephemeral=True)

            elif self.action in ("lock", "unlock"):
                reason = str(self.reason_input.value).strip() or ("قفل الروم مؤقتًا" if self.action == "lock" else "فتح الروم")
                overwrite = channel.overwrites_for(interaction.guild.default_role)
                overwrite.send_messages = False if self.action == "lock" else None
                await channel.set_permissions(
                    interaction.guild.default_role,
                    overwrite=overwrite,
                    reason=f"{reason} | بواسطة {interaction.user}",
                )
                await log_action(
                    interaction.client,
                    self.action,
                    channel,
                    reason,
                    executor=interaction.user,
                    details="قفل الروم" if self.action == "lock" else "فتح الروم",
                )
                await interaction.response.send_message(
                    f"✅ تم {'قفل' if self.action == 'lock' else 'فتح'} {channel.mention}.",
                    ephemeral=True,
                )
        except discord.Forbidden:
            await interaction.response.send_message("❌ لا أملك صلاحية تنفيذ هذا الإجراء في هذا الروم.", ephemeral=True)
        except discord.HTTPException as e:
            await interaction.response.send_message(f"❌ فشل تنفيذ الإجراء: {e}", ephemeral=True)


def _userinfo_embed(member: discord.Member, guild: discord.Guild) -> discord.Embed:
    roles = [r.mention for r in member.roles if r != guild.default_role]
    roles_text = ", ".join(roles[:10]) if roles else "لا توجد رتب"
    embed = discord.Embed(
        title="📋 معلومات العضو",
        color=member.color if member.color.value else discord.Color.blue(),
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.add_field(name="الاسم", value=member.mention, inline=True)
    embed.add_field(name="الـ ID", value=f"`{member.id}`", inline=True)
    embed.add_field(
        name="تاريخ إنشاء الحساب",
        value=discord.utils.format_dt(member.created_at, style="R"),
        inline=False,
    )
    embed.add_field(
        name="تاريخ دخول السيرفر",
        value=discord.utils.format_dt(member.joined_at, style="R") if member.joined_at else "غير معروف",
        inline=False,
    )
    embed.add_field(name="الرتب", value=roles_text, inline=False)
    return embed


class MenuCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _allowed_actions(self, user: discord.Member) -> set[str]:
        allowed: set[str] = set()
        role_ids = {r.id for r in user.roles}

        if config.BAN_ROLE_ID in role_ids:
            allowed.add("ban")
        if config.KICK_ROLE_ID in role_ids:
            allowed.add("kick")
        if config.TIMEOUT_ROLE_ID in role_ids:
            allowed.add("mute")

        # التحذير: رتب التحذير + High Access + رتبة (إسكات/معلومات/تحذير)
        warn_roles = set(getattr(config, "WARN_ROLE_IDS", []))
        if config.WARN_ROLE_ID:
            warn_roles.add(config.WARN_ROLE_ID)
        if config.HIGH_ACCESS_ROLE_ID:
            warn_roles.add(config.HIGH_ACCESS_ROLE_ID)
        warn_roles.add(config.MUTE_INFO_WARN_ROLE_ID)
        if role_ids & warn_roles:
            allowed.add("warn")
            allowed.add("unwarn")

        # بلاك ورن إداري: للإدارة (High Access) + رتب التحذير الأساسية
        admin_warn_roles = set(getattr(config, "WARN_ROLE_IDS", []))
        if config.HIGH_ACCESS_ROLE_ID:
            admin_warn_roles.add(config.HIGH_ACCESS_ROLE_ID)
        if role_ids & admin_warn_roles:
            allowed.add("blackwarn")
            allowed.add("unblackwarn")

        # الرتبة djh: إسكات + معلومات + تحذير
        if config.MUTE_INFO_WARN_ROLE_ID in role_ids:
            allowed.add("mute")
            allowed.add("userinfo")

        # رتبة أوامر الروم: مسح + قفل + فتح فقط
        if config.CHANNEL_MOD_ROLE_ID in role_ids:
            allowed.add("clear")
            allowed.add("lock")
            allowed.add("unlock")

        return allowed

    @app_commands.command(
        name="menu",
        description="قائمة الإدارة: ban/kick/timeout/warn/blackwarn/clear/lock/unlock/userinfo",
    )
    @app_commands.guilds(config.GUILD_ID)
    async def menu(self, interaction: discord.Interaction):
        if not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("❌ هذا الأمر يعمل داخل السيرفر فقط.", ephemeral=True)
            return

        allowed = self._allowed_actions(interaction.user)
        view = RobustView(timeout=180)
        member_actions = [a for a in ("ban", "kick", "mute", "warn", "unwarn") if a in allowed]
        admin_actions = [a for a in ("blackwarn", "unblackwarn") if a in allowed]
        channel_actions = [a for a in ("clear", "lock", "unlock") if a in allowed]
        info_actions = ["userinfo"] if "userinfo" in allowed else []

        if member_actions:
            view.add_item(ActionSelect(member_actions, placeholder="━━ أوامر الأعضاء ━━"))
        if admin_actions:
            view.add_item(ActionSelect(admin_actions, placeholder="━━ تحذيرات الإدارة ━━"))
        if channel_actions:
            view.add_item(ActionSelect(channel_actions, placeholder="━━ أوامر الروم ━━"))
        if info_actions:
            view.add_item(ActionSelect(info_actions, placeholder="━━ المعلومات ━━"))

        if not view.children:
            await interaction.response.send_message(
                "❌ لا تملك صلاحية لاستخدام أوامر الإدارة المتاحة.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            "اختر العملية من القائمة:",
            view=view,
            ephemeral=True,
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(MenuCog(bot))
