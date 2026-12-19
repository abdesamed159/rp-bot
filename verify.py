import discord
from discord.ext import commands
import config


class VerifyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="اضغط هنا ✅ ",
        style=discord.ButtonStyle.success,
        custom_id="persistent_verify_button",
    )
    async def verify_button(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        role = interaction.guild.get_role(config.VERIFIED_ROLE_ID)
        if not role:
            await interaction.response.send_message(
                "⚠️ لم أجد رتبة التحقق، تأكد من VERIFIED_ROLE_ID في config.py.",
                ephemeral=True,
            )
            return

        if role in interaction.user.roles:
            await interaction.response.send_message(
                "   لقد تم التحقق منك مسبقا!", ephemeral=True
            )
            return

        await interaction.user.add_roles(role, reason="تم التحقق عبر الزر")

        verify_channel = interaction.guild.get_channel(config.VERIFY_CHANNEL_ID)
        if isinstance(verify_channel, discord.TextChannel):
            await verify_channel.set_permissions(
                interaction.user,
                view_channel=False,
                reason="إخفاء روم التحقق بعد إتمام التحقق",
            )

        await interaction.response.send_message(
            "  تم التحقق  **1582456045073342556** بنجاح! 🎉", ephemeral=True
        )


async def setup(bot: commands.Bot):
    bot.add_view(VerifyView())

    @bot.command(name="setup_verify")
    @commands.has_permissions(administrator=True)
    async def setup_verify(ctx: commands.Context):
        embed = discord.Embed(
            title="  التفعيل ✅",
            description="يرجى وضع الرياكشن اسفل الرسالة لكي يتم تفعيلك وضهور الرومات .",
            color=discord.Color.green(),
        )
        await ctx.send(embed=embed, view=VerifyView())