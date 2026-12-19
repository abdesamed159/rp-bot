"""Small HTTP health server so the bot can run as a Render Free Web Service.

Render spins down a free web service after 15 minutes without inbound traffic.
An external uptime pinger (e.g. UptimeRobot) hitting / every 5 minutes keeps it awake.
"""

import os

from aiohttp import web


async def _health(request: web.Request) -> web.Response:
    return web.Response(text="OK", status=200)


async def start_webserver() -> web.AppRunner:
    port = int(os.getenv("PORT", "10000"))
    app = web.Application()
    app.router.add_get("/", _health)
    app.router.add_get("/health", _health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()
    print(f"🌐 Health server listening on 0.0.0.0:{port}")
    return runner
