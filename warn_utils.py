"""Shared helpers for issuing and removing warnings.

Both /menu actions (normal warn + admin black warn) use these helpers so every
warning is stored, DMed to the target, Removed on `unwarn`, and gives the target
the matching escalation role.
"""

import discord

import config
import database


ACTION_LABELS = {
    "ban": "BAN",
    "kick": "KICK",
    "mute": "TIMEOUT",
    "warn": "WARN",
    "unwarn": "UNWARN",
    "blackwarn": "BLACK WARN",
    "unblackwarn": "UNBLACK WARN",
}

ACTION_COLORS = {
    "ban": discord.Color.red(),
    "kick": discord.Color.orange(),
    "mute": discord.Color.gold(),
    "warn": discord.Color.yellow(),
    "unwarn": discord.Color.green(),
    "blackwarn": discord.Color.dark_red(),
    "unblackwarn": discord.Color.green(),
}

# أنواع التحذير: عادي / بلاك ورن إداري
KINDS = {
    "normal": {
        "action": "warn",
        "unaction": "unwarn",
        "label": "WARN",
        "title": "تحذير رسمي",
        "roles": getattr(config, "WARN_STEP_ROLE_IDS", []),
        "default_details": "تحذير رسمي",
        "dm_text": "⚠️ لقد تم تحذيرك داخل السيرفر. هذه تفاصيل التحذير:",
    },
    "black": {
        "action": "blackwarn",
        "unaction": "unblackwarn",
        "label": "BLACK WARN",
        "title": "بلاك ورن إداري",
        "roles": getattr(config, "BLACK_WARN_STEP_ROLE_IDS", []),
        "default_details": "بلاك ورن إداري",
        "dm_text": "⛔ لقد تم إصدار بلاك ورن إداري بحقك. هذه تفاصيل التحذير:",
    },
}

DM_MARKER_PREFIX = "warn-id:"


def _is_image_url(url: str) -> bool:
    lower = url.lower().split("?")[0]
    return lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"))


def _log_embed(
    action: str,
    target,
    reason: str,
    executor,
    details: str | None,
    evidence: str | None,
    warn_id: int | None = None,
):
    name = ACTION_LABELS.get(action, action.upper())
    embed = discord.Embed(
        title=f"📝 {name}",
        color=ACTION_COLORS.get(action, discord.Color.blurple()),
        timestamp=discord.utils.utcnow(),
    )
    embed.add_field(name="العملية", value=name, inline=True)
    embed.add_field(name="المنفذ", value=f"{executor.mention} ({executor.id})", inline=True)
    embed.add_field(name="الهدف", value=f"{target.mention} ({target.id})", inline=True)
    embed.add_field(name="السبب", value=reason, inline=False)
    embed.add_field(name="التفاصيل", value=details or "لا يوجد", inline=False)
    if evidence:
        embed.add_field(name="الدليل", value=evidence, inline=False)
        if _is_image_url(evidence):
            embed.set_image(url=evidence)
    if warn_id is not None:
        # يُستخدم هذا المعرّف لإيجاد رسالة الخاص وحذفها حتى لو تغيّر معرّف الرسالة.
        embed.set_footer(text=f"{DM_MARKER_PREFIX}{warn_id}")
    return embed


async def send_log(bot, embed: discord.Embed) -> None:
    channel = bot.get_channel(config.LOG_CHANNEL_ID)
    if channel:
        try:
            await channel.send(embed=embed)
        except Exception:
            pass


def _normalize_kind(kind: str | None) -> str:
    return kind if kind in KINDS else "normal"


async def _sync_step_roles(bot, guild_id: int, user_id: int, kind: str) -> str | None:
    """Give the member the role matching their warning count (1 → 2 → 3)."""
    guild = bot.get_guild(guild_id)
    if guild is None:
        return None
    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except Exception:
            return None

    role_ids = KINDS[_normalize_kind(kind)]["roles"]
    if not role_ids:
        return None

    count = len(database.active_warnings(guild_id, user_id, _normalize_kind(kind)))
    if count < 1:
        return None

    index = min(count, len(role_ids)) - 1
    wanted_id = int(role_ids[index])
    wanted = guild.get_role(wanted_id)
    if wanted is None:
        return None

    try:
        for old_id in role_ids:
            if int(old_id) == wanted_id:
                continue
            old_role = guild.get_role(int(old_id))
            if old_role is not None and old_role in member.roles:
                await member.remove_roles(old_role, reason="تحديث رتبة التحذير")
        if wanted not in member.roles:
            await member.add_roles(wanted, reason=f"تحذير رقم {count}")
        return wanted.name
    except Exception:
        return None


async def reconcile_step_roles(bot) -> None:
    """Re-apply escalation roles from stored warnings (e.g. after restart)."""
    try:
        rows = database.all_active_warnings()
    except Exception:
        return

    seen: set[tuple] = set()
    for row in rows:
        kind = row["kind"] if "kind" in row.keys() else "normal"
        if kind not in KINDS:
            kind = "normal"
        key = (row["guild_id"], row["user_id"], kind)
        if key in seen:
            continue
        seen.add(key)
        await _sync_step_roles(bot, key[0], key[1], key[2])


async def issue_warning(
    bot,
    target,
    reason: str,
    executor,
    details: str | None = None,
    evidence: str | None = None,
    kind: str = "normal",
) -> int:
    """Store, log, DM the target and apply the escalation role."""
    kind = _normalize_kind(kind)
    info = KINDS[kind]
    details = details or info["default_details"]
    guild_id = target.guild.id if getattr(target, "guild", None) else config.GUILD_ID

    warn_id = database.add_warning(
        guild_id=guild_id,
        user_id=target.id,
        executor_id=executor.id,
        reason=reason,
        details=details,
        evidence=evidence,
        kind=kind,
    )

    embed = _log_embed(info["action"], target, reason, executor, details, evidence, warn_id=warn_id)
    await send_log(bot, embed)

    dm_message = None
    try:
        dm_message = await target.send(content=info["dm_text"], embed=embed)
    except Exception:
        pass

    if dm_message is not None:
        database.set_warning_dm(warn_id, dm_message.channel.id, dm_message.id)

    await _sync_step_roles(bot, guild_id, target.id, kind)
    await notify_max_warning(bot, target, kind)
    return warn_id


def _has_marker(message: discord.Message, warn_id: int) -> bool:
    marker = f"{DM_MARKER_PREFIX}{warn_id}"
    if marker in (message.content or ""):
        return True
    for emb in message.embeds:
        footer = getattr(emb, "footer", None)
        if footer is not None and getattr(footer, "text", None) and marker in footer.text:
            return True
    return False


async def _dm_channel_for(bot, user_id: int):
    user = bot.get_user(user_id)
    if user is None:
        try:
            user = await bot.fetch_user(user_id)
        except Exception:
            return None
    if user.dm_channel is not None:
        return user.dm_channel
    try:
        return await user.create_dm()
    except Exception:
        return None


async def _delete_dm_message(bot, record, warn_id: int, kind: str) -> bool:
    """Delete the warning DM: stored id → marker search → reason search."""
    bot_id = bot.user.id if bot.user else None

    # 1) المعرّف المخزّن
    if record["dm_channel_id"] and record["dm_message_id"]:
        try:
            channel = bot.get_channel(record["dm_channel_id"])
            if channel is None:
                channel = await bot.fetch_channel(record["dm_channel_id"])
            message = await channel.fetch_message(record["dm_message_id"])
            await message.delete()
            return True
        except Exception:
            pass

    channel = await _dm_channel_for(bot, record["user_id"])
    if channel is None:
        return False

    # 2) البحث في تاريخ الخاص عبر المعرّف المخفي داخل الـ embed
    try:
        async for message in channel.history(limit=100):
            if bot_id and message.author.id != bot_id:
                continue
            if _has_marker(message, warn_id):
                await message.delete()
                return True
    except Exception:
        pass

    # 3) تحذيرات قديمة بلا معرّف: طابق سبب التحذير
    try:
        async for message in channel.history(limit=100):
            if bot_id and message.author.id != bot_id:
                continue
            for emb in message.embeds:
                for field in getattr(emb, "fields", []):
                    if field.name == "السبب" and str(record["reason"]) in (field.value or ""):
                        await message.delete()
                        return True
    except Exception:
        pass

    return False


async def find_dm_warnings(bot, user_id: int, kind: str = "normal") -> list[dict]:
    """Find warning DMs in the user's history when no DB record exists."""
    channel = await _dm_channel_for(bot, user_id)
    if channel is None:
        return []

    kind = _normalize_kind(kind)
    wanted_title = f"📝 {KINDS[kind]['label']}"
    found: list[dict] = []
    bot_id = bot.user.id if bot.user else None
    try:
        async for message in channel.history(limit=100):
            if bot_id and message.author.id != bot_id:
                continue
            for emb in message.embeds:
                if wanted_title not in (emb.title or ""):
                    continue
                reason = "لا يوجد"
                for field in getattr(emb, "fields", []):
                    if field.name == "السبب":
                        reason = field.value or "لا يوجد"
                found.append(
                    {
                        "id": message.id,
                        "reason": reason,
                        "details": "تحذير قديم من تاريخ الخاص",
                    }
                )
                break
    except Exception:
        pass
    return found


async def remove_dm_warning(
    bot,
    message_id: int,
    executor,
    kind: str,
    guild_id: int,
    user_id: int,
) -> bool:
    """Delete a warning DM that has no DB record (e.g. after a redeploy)."""
    channel = await _dm_channel_for(bot, user_id)
    if channel is None:
        return False

    try:
        message = await channel.fetch_message(message_id)
    except Exception:
        return False

    reason = "لا يوجد"
    for emb in message.embeds:
        for field in getattr(emb, "fields", []):
            if field.name == "السبب":
                reason = field.value or "لا يوجد"

    try:
        await message.delete()
    except Exception:
        return False

    kind = _normalize_kind(kind)
    info = KINDS[kind]
    guild = bot.get_guild(guild_id)
    target = guild.get_member(user_id) if guild else None
    if target is None:
        from types import SimpleNamespace

        target = SimpleNamespace(id=user_id, mention=f"<@{user_id}>")

    embed = _log_embed(
        info["unaction"],
        target,
        f"إزالة {info['label']} قديم | السبب الأصلي: {reason}",
        executor,
        details="تم حذف رسالة التحذير من الخاص (سجل قديم)",
    )
    await send_log(bot, embed)
    return True


async def remove_warning(bot, warn_id: int, executor) -> bool:
    """Delete the warning DM, mark it removed, update roles and log it."""
    record = database.get_warning(warn_id)
    if record is None or record["removed"]:
        return False

    kind = "normal"
    try:
        if "kind" in record.keys():
            kind = _normalize_kind(record["kind"])
    except Exception:
        pass
    info = KINDS[kind]

    deleted = await _delete_dm_message(bot, record, warn_id, kind)
    database.remove_warning(warn_id)

    role_name = await _sync_step_roles(bot, record["guild_id"], record["user_id"], kind)

    guild = bot.get_guild(record["guild_id"])
    target = guild.get_member(record["user_id"]) if guild else None
    if target is None:
        from types import SimpleNamespace

        target = SimpleNamespace(id=record["user_id"], mention=f"<@{record['user_id']}>")

    details = f"حذف رسالة الخاص: {'نعم' if deleted else 'لا (غير موجودة أو تعذّر حذفها)'}"
    if role_name:
        details += f" | الرتبة الحالية: {role_name}"
    else:
        details += " | تم تحديث رتب التحذير"

    embed = _log_embed(
        info["unaction"],
        target,
        f"إزالة {info['label']} رقم #{warn_id} | السبب الأصلي: {record['reason']}",
        executor,
        details=details,
        evidence=record["evidence"],
    )
    await send_log(bot, embed)
    return deleted


async def notify_max_warning(bot, target, kind: str = "normal") -> None:
    """Post a notice in the max-warnings channel when a member reaches the limit."""
    kind = _normalize_kind(kind)
    guild_id = target.guild.id if getattr(target, "guild", None) else config.GUILD_ID
    count = len(database.active_warnings(guild_id, target.id, kind))
    if count != config.WARNING_LIMIT:
        return

    channel = bot.get_channel(config.MAX_WARNING_CHANNEL_ID)
    if channel is None:
        try:
            channel = await bot.fetch_channel(config.MAX_WARNING_CHANNEL_ID)
        except Exception:
            return

    try:
        await channel.send(
            f"⚠️ **الحد الأقصى للتحذيرات**\n"
            f"العضو {target.mention} وصل إلى **{count}** تحذيرًا. "
            f"تدخل الإدارة لمعالجة الحالة."
        )
    except Exception:
        pass


async def remove_all_warnings(bot, member: discord.Member, kind: str = "normal") -> int:
    """Remove every active warning of the given kind for the member."""
    kind = _normalize_kind(kind)
    info = KINDS[kind]
    guild_id = member.guild.id
    records = database.active_warnings(guild_id, member.id, kind)
    if not records:
        return 0

    deleted = 0
    for record in records:
        try:
            if await _delete_dm_message(bot, record, record["id"], kind):
                deleted += 1
        except Exception:
            pass
        database.remove_warning(record["id"])

    await _sync_step_roles(bot, guild_id, member.id, kind)

    target = member
    details = f"تم تصفير {len(records)} تحذيرًا | رسائل الخاص المحذوفة: {'نعم' if deleted == len(records) else 'جزئية'}"
    embed = _log_embed(
        info["unaction"],
        target,
        f"إزالة كل {info['label']} للعضو {target.mention}",
        member,
        details=details,
    )
    await send_log(bot, embed)
    return deleted
