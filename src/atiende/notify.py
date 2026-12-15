"""Tell a person about a handoff: a webhook that Slack, Discord and most chat tools accept."""

from __future__ import annotations

import sys
import threading

from .http import HTTPError, Transport, urllib_transport


def webhook(url: str, transport: Transport | None = None, background: bool = True):
    """Return a function that posts a message to `url` without ever failing the customer's request."""
    send = transport or urllib_transport

    def post(message: str) -> None:
        # "text" for Slack, Mattermost, Google Chat and generic hooks, "content" for Discord.
        payload = {"text": message, "content": message[:2000]}
        try:
            send(url, {}, payload, 10.0)
        except HTTPError as exc:
            print(f"atiende: webhook failed: {exc}", file=sys.stderr)

    def notify(message: str) -> None:
        if background:
            threading.Thread(target=post, args=(message,), daemon=True).start()
        else:
            post(message)

    return notify
