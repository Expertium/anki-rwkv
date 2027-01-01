#!/usr/bin/env python
"""Send one Discord message to the team thread as RWKV research (used by run_watcher.py)."""
import sys

sys.path.insert(0, r"C:\Users\Andrew\goose-discord-mcp\src")
from goose_discord_mcp.config import load_config  # noqa: E402
from goose_discord_mcp.discord_client import DiscordClient  # noqa: E402
from goose_discord_mcp.service import send_message  # noqa: E402

if __name__ == "__main__":
    text = sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()
    cfg = load_config()
    client = DiscordClient(cfg.require_token())
    print(send_message(cfg, client, content=text, target="Clanki", sender="RWKV research",
                       mention_andrew=False, tags=None, attachments=None))
