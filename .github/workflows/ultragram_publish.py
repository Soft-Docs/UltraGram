#!/usr/bin/env python3
"""Post the signed APK to the updates channel in the format the in-app updater reads."""
import asyncio, os, sys
from telethon import TelegramClient
from telethon.sessions import StringSession

CHANNEL = "UItraGram"  # capital i: channel username only


async def main(apk):
    tag = "#prerelease" if os.environ.get("PRERELEASE") == "true" else "#release"
    label = "beta" if tag == "#prerelease" else "release"
    # the updater parses: the hashtag and "UltraGram <version> · release <n>"
    caption = f"{tag}\nUltraGram {os.environ['VERSION']} · {label} {os.environ['NUMBER']}"
    client = TelegramClient(StringSession(), int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await client.start(bot_token=os.environ["TG_BOT_TOKEN"])
    try:
        await client.send_file(CHANNEL, apk, caption=caption, force_document=True, parse_mode=None)
    finally:
        await client.disconnect()
    print("posted to @" + CHANNEL)


asyncio.run(main(sys.argv[1]))
