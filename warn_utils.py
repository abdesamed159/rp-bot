"""Shared helpers for issuing and removing warnings.

Both the /menu command and the ProBot text commands use these helpers so that
every warning is stored, DMed to the target, and can be removed with `unwarn`.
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
}

ACTION_COLORS = {
    "ban": discord.Color.red(),
    "kick": discord.Color.orange(),
    "mute": discord.Color.gold(),
    "warn": discord.Color.yellow(),
    "unwarn": discord.Color.green(),
}


def _is_image_url(url: str) -> bool:
    lower = url.lower().split("?")[0]
    return lower.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"))


def _log_embed(action: str, target, reason: str, executor, details: str | None, evidence: str | None):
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
    return embed


async def send_log(bot, embed: discord.Embed) -> None:
    channel = bot.get_channel(config.LOG_CHANNEL_ID)
    if channel:
        try:
            await channel.send(embed=embed)
        except Exception:
            pass


async def issue_warning(bot, target, reason: str, executor, details: str | None = None, evidence: str | None = None) -> int:
    """Log the warning, DM the target and store the DM message id."""
    details = details or "تحذير رسمي"
    embed = _log_embed("warn", target, reason, executor, details, evidence)
    await send_log(bot, embed)

    dm_message = None
    try:
        dm_message = await target.send(
            content="⚠️ لقد تم تحذيرك داخل السيرفر. هذه تفاصيل التحذير:",
            embed=embed,
        )
    except Exception:
        pass

    return database.add_warning(
        guild_id=target.guild.id if target.guild else config.GUILD_ID,
        user_id=target.id,
        executor_id=executor.id,
        reason=reason,
        details=details,
        evidence=evidence,
        dm_channel_id=dm_message.channel.id if dm_message else None,
        dm_message_id=dm_message.id if dm_message else None,
    )


async def remove_warning(bot, warn_id: int, executor) -> bool:
    """Delete the warning DM, mark it removed, and log the unwarn action."""
    record = database.get_warning(warn_id)
    if record is None or record["removed"]:
        return False

    deleted = False
    if record["dm_channel_id"] and record["dm_message_id"]:
        try:
            channel = bot.get_channel(record["dm_channel_id"])
            if channel is None:
                channel = await bot.fetch_channel(record["dm_channel_id"])
            message = await channel.fetch_message(record["dm_message_id"])
            await message.delete()
            deleted = True
        except Exception:
            deleted = False

    database.remove_warning(warn_id)

    guild = bot.get_guild(record["guild_id"])
    target = guild.get_member(record["user_id"]) if guild else None
    if target is None:
        from types import SimpleNamespace

        target = SimpleNamespace(id=record["user_id"], mention=f"<@{record['user_id']}>")

    embed = _log_embed(
        "unwarn",
        target,
        f"إزالة التحذير رقم #{warn_id} | السبب الأصلي: {record['reason']}",
        executor,
        details=f"تم حذف رسالة التحذير من الخاص: {'نعم' if deleted else 'لا (غير موجودة أو تعذّر حذفها)'}",
        evidence=record["evidence"],
    )
    await send_log(bot, embed)
    return deleted
