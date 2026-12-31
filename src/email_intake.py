"""Save PDF attachments from unread email into data/incoming.

Set IMAP_HOST, IMAP_USER and IMAP_PASSWORD (an app password, never your login
password in a file). Optional: IMAP_FOLDER (default INBOX).
"""
import email
import imaplib
import os
import re
import sys
from email import policy
from pathlib import Path

from pipeline import DATA, free_path


def save_attachments(message_bytes, folder):
    message = email.message_from_bytes(message_bytes, policy=policy.default)
    saved = []
    for part in message.walk():
        name = part.get_filename()
        if not name or not name.lower().endswith(".pdf"):
            continue
        content = part.get_payload(decode=True)
        if not content:
            continue
        # The sender chooses the name: drop any path and unsafe characters.
        safe = re.sub(r"[^\w.\- ]", "_", re.split(r"[/\\]", name)[-1]).lstrip(". ")[-100:]
        folder.mkdir(parents=True, exist_ok=True)
        target = free_path(folder, safe or "attachment.pdf")
        target.write_bytes(content)
        saved.append(target)
    return saved


def fetch(client, folder):
    status, _ = client.select(os.environ.get("IMAP_FOLDER", "INBOX"))
    if status != "OK":
        raise RuntimeError("cannot open mail folder")
    _, found = client.search(None, "UNSEEN")
    saved = []
    for number in found[0].split():
        status, parts = client.fetch(number, "(BODY.PEEK[])")
        if status != "OK":
            raise RuntimeError(f"cannot fetch message {number.decode()}")
        saved += save_attachments(parts[0][1], folder)
        client.store(number, "+FLAGS", "\\Seen")  # only after the files are on disk
    return saved


def main():
    missing = [v for v in ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD") if not os.environ.get(v)]
    if missing:
        print(f"set {', '.join(missing)}", file=sys.stderr)
        return 1
    with imaplib.IMAP4_SSL(os.environ["IMAP_HOST"], timeout=30) as client:
        client.login(os.environ["IMAP_USER"], os.environ["IMAP_PASSWORD"])
        saved = fetch(client, DATA / "incoming")
    print(f"saved {len(saved)} attachment(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
