from collections.abc import Sequence
from http.cookiejar import CookieJar
from typing import TYPE_CHECKING, override

import discord.ui
import httpx
import httpx_aiohttp
from discord import Interaction
from discord.abc import MISSING
from discord.ext.commands import Context

from chuni_penguin.adapters.chunithm_net._hooks import _AUTHENTICATION_URL
from chuni_penguin.logging import logger

from ._pagination import FormatPageReturn, PaginationView
from .embeds import EmbedPageSource

if TYPE_CHECKING:
    from chuni_penguin.bot import ChuniBot


class SegaIDLoginModal(discord.ui.Modal, title="Login with SEGA ID"):
    username = discord.ui.TextInput(label="SEGA ID username", min_length=1)
    password = discord.ui.TextInput(label="SEGA ID password", min_length=1)
    otp = discord.ui.TextInput(
        label="Two-factor authentication code (if enabled)",
        min_length=6,
        max_length=6,
        required=False,
    )

    def __init__(
        self,
        code: str,
        *,
        title: str = MISSING,
        timeout: float | None = None,
        custom_id: str = MISSING,
    ) -> None:
        super().__init__(title=title, timeout=timeout, custom_id=custom_id)

        self.code = code

    # The client attached to the interaction is definitely ChuniBot.
    @override
    async def on_submit(self, interaction: Interaction["ChuniBot"]) -> None:
        await interaction.response.defer(ephemeral=True)

        jar = CookieJar()

        async with httpx.AsyncClient(
            cookies=jar,
            timeout=httpx.Timeout(timeout=60.0),
            transport=httpx_aiohttp.AIOHTTPTransport(retries=5),
        ) as client:
            await client.get(_AUTHENTICATION_URL)

            resp = await client.post(
                "https://lng-tgk-aime-gw.am-all.net/common_auth/login/sid",
                data={
                    "retention": "1",
                    "sid": self.username.value,
                    "password": self.password.value,
                },
                follow_redirects=False,
            )

            location = resp.headers.get("location")
            correct_username_password = False

            if location == "https://lng-tgk-aime-gw.am-all.net/common_auth/login/otp":
                correct_username_password = True

                if not self.otp.value:
                    await interaction.followup.send(
                        embed=discord.Embed(
                            color=discord.Color.red(),
                            title="Error",
                            description="Two-factor authentication was enabled, but a code was not provided.",
                        ),
                        ephemeral=True,
                    )
                    return

                resp = await client.post(
                    "https://lng-tgk-aime-gw.am-all.net/common_auth/login/otpauth",
                    data={"password": self.otp.value},
                    follow_redirects=False,
                )
                location = resp.headers.get("location")

            if location is None or "https://chunithm-net-eng.com" not in location:
                if correct_username_password:
                    description = "Invalid two-factor authentication code."
                else:
                    description = "Invalid username or password."

                await interaction.followup.send(
                    embed=discord.Embed(
                        color=discord.Color.red(),
                        title="Error",
                        description=description,
                    ),
                    ephemeral=True,
                )
                return

            clal = client.cookies.get("clal", domain="lng-tgk-aime-gw.am-all.net")

            if clal is None:
                await interaction.followup.send(
                    embed=discord.Embed(
                        color=discord.Color.red(),
                        title="Error",
                        description="Login was successful, but could not retrieve token.",
                    ),
                    ephemeral=True,
                )
                return

            interaction.client.dispatch(f"chunithm_login_{self.code}", clal)

            await interaction.followup.send(
                embed=discord.Embed(
                    color=discord.Color.green(),
                    title="Success",
                    description="Login successful.",
                ),
                ephemeral=True,
            )

    @override
    async def on_error(self, interaction: Interaction, error: Exception, /) -> None:
        if isinstance(error, discord.NotFound):
            return

        await logger.aexception(
            "error in SEGA ID login modal",
            tag="error_sega_id_login_modal",
            exc_info=error,
        )


class LoginWithSegaIDView(discord.ui.View):
    def __init__(self, code: str, *, timeout: float | None = 180):
        super().__init__(timeout=timeout)

        self.code = code

    @discord.ui.button(label="Login with SEGA ID", style=discord.ButtonStyle.green)
    async def login_with_sega_id(self, interaction: Interaction, _: discord.ui.Button):
        await interaction.response.send_modal(
            SegaIDLoginModal(self.code, timeout=self.timeout)
        )


class LoginFlowPageSource(EmbedPageSource):
    def __init__(self, code: str, server: str | None) -> None:
        entries: list[discord.Embed] = [
            discord.Embed(
                color=discord.Color.yellow(),
                title="How to login",
                description=(
                    "**Step 1:**\n"
                    "Log into [CHUNITHM-NET](https://chunithm-net-eng.com) in an incognito/private window.\n"
                    "\n"
                    "**Remember to enable auto login!**"
                ),
            ).set_image(
                url="https://chuni-penguin.beerpsi.cc/assets/images/enable-auto-login.png"
            ),
            discord.Embed(
                color=discord.Color.yellow(),
                title="How to login",
                description=(
                    "**Step 2**:\n"
                    "Copy [this link](https://lng-tgk-aime-gw.am-all.net/common_auth/) and paste it in the incognito window.\n"
                    'The website should display "Not found".'
                ),
            ).set_image(
                url="https://chuni-penguin.beerpsi.cc/assets/images/login-not-found.png"
            ),
            discord.Embed(
                color=discord.Color.yellow(),
                title="How to login",
                description=(
                    "**Step 3 (Chrome, Edge, Brave, Vivaldi, Helium, and other variants)**:\n"
                    "*(Instructions for Firefox are on the next page)*\n"
                    "\n"
                    "Open your browser's DevTools by pressing **Ctrl+Shift+I**, or right click anywhere on the page and choose **Inspect**.\n"
                    "\n"
                    'Navigate to Application -> Cookies -> https://lng-tgk-aime-gw.am-all.net -> Find the row with name "clal" -> Copy value'
                ),
            ).set_image(
                url="https://chuni-penguin.beerpsi.cc/assets/images/chrome-clal.gif"
            ),
            discord.Embed(
                color=discord.Color.yellow(),
                title="How to login",
                description=(
                    "**Step 3 (Firefox)**:\n"
                    "\n"
                    "Open your browser's DevTools by pressing **Ctrl+Shift+I**, or right click anywhere on the page and choose **Inspect**.\n"
                    "\n"
                    'Navigate to Storage -> Cookies -> https://lng-tgk-aime-gw.am-all.net -> Find the row with name "clal" -> Copy value'
                ),
            ).set_image(
                url="https://chuni-penguin.beerpsi.cc/assets/images/firefox-clal.gif"
            ),
            discord.Embed(
                color=discord.Color.yellow(),
                title="How to login",
                description=(
                    "**Step 4**:\n"
                    "\n"
                    'With your "clal" cookie, run `c>login`. For example:\n'
                    "```\n"
                    "c>login adtg45akeecagly1f4ndgrcplavdsorv3xxsjr579bnxvjl1he7wl7hz2r1a1zse"
                    "```\n"
                    "\n"
                    "(replace with the cookie value you got from step 3)"
                )
            )
        ]

        super().__init__(entries, per_page=1)

    async def format_page(
        self, menu: "PaginationView", page: Sequence[discord.Embed]
    ) -> FormatPageReturn:
        result = await super().format_page(menu, page)

        assert isinstance(result, dict)
        result["content"] = ""

        return result


class LoginFlowView(PaginationView):
    def __init__(self, ctx: Context, code: str, server: str | None = None):
        super().__init__(
            ctx,
            LoginFlowPageSource(code, server),
        )
        self.code = code
        self.add_item(self.login_with_sega_id)

    @override
    async def show_page(self, interaction: Interaction, page_index: int):
        if page_index != 0:
            self.remove_item(self.login_with_sega_id)
        else:
            self.add_item(self.login_with_sega_id)

        return await super().show_page(interaction, page_index)

    @discord.ui.button(
        label="Login with SEGA ID", style=discord.ButtonStyle.danger, row=1
    )
    async def login_with_sega_id(self, interaction: Interaction, _: discord.ui.Button):
        await interaction.response.send_message(
            content=(
                "If you use SEGA ID to log in, you can use this method instead of the normal login process.\n"
                "\n"
                "**Your username and password will not be stored, logged, or shared, and is only kept in temporary memory "
                "for the duration of the login process. If you wish, you may inspect the [source code](https://github.com/beer-psi/chuni-penguin).**\n"
                "\n"
                "If you do not feel safe, please continue with the normal login process."
            ),
            ephemeral=True,
            view=LoginWithSegaIDView(self.code, timeout=self.timeout),
        )
