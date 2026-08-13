#!/usr/bin/env python3
"""Personal Gmail search helper — not a product command.

This script is not installed as a console entry point and is not part of
email-classificator. It hardcodes a search term for local debugging.
Do not treat it as supported public API.
"""

import base64
from googleapiclient.discovery import build
from email_classificator.adapters.gmail.auth import get_gmail_credentials

SEARCH_TERM = "example-attachment"


def main():
    creds = get_gmail_credentials()
    service = build("gmail", "v1", credentials=creds)

    # Search everywhere (inbox, trash, spam, all mail)
    queries = [
        f'filename:"{SEARCH_TERM}"',  # Search by filename
        f'has:attachment "{SEARCH_TERM}"',  # Fallback: subject/body + attachment
    ]

    found = []

    for query in queries:
        print(f"\nSearch: {query}")

        # Search all mail (including trash)
        for include_trash in [False, True]:
            label = "TRASH" if include_trash else "ALL"
            print(f"   -> In: {label}")

            try:
                if include_trash:
                    results = service.users().messages().list(
                        userId="me",
                        q=query,
                        labelIds=["TRASH"],
                        maxResults=50
                    ).execute()
                else:
                    results = service.users().messages().list(
                        userId="me",
                        q=query,
                        maxResults=50
                    ).execute()

                messages = results.get("messages", [])

                for msg in messages:
                    if msg["id"] not in [f["id"] for f in found]:
                        # Fetch details
                        full = service.users().messages().get(
                            userId="me", id=msg["id"], format="metadata",
                            metadataHeaders=["Subject", "From", "Date"]
                        ).execute()

                        headers = {h["name"]: h["value"] for h in full.get("payload", {}).get("headers", [])}
                        labels = full.get("labelIds", [])

                        found.append({
                            "id": msg["id"],
                            "subject": headers.get("Subject", "(no subject)"),
                            "from": headers.get("From", "?"),
                            "date": headers.get("Date", "?"),
                            "in_trash": "TRASH" in labels,
                            "labels": labels
                        })

            except Exception as e:
                print(f"   Error: {e}")

    # Print results
    print("\n" + "=" * 60)
    if not found:
        print("No email found with this attachment.")
    else:
        print(f"{len(found)} email(s) found:\n")
        for i, email in enumerate(found, 1):
            status = "TRASH" if email["in_trash"] else "ACTIVE"
            print(f"{i}. {status}")
            print(f"   ID: {email['id']}")
            print(f"   From: {email['from']}")
            print(f"   Subject: {email['subject']}")
            print(f"   Date: {email['date']}")
            print(f"   Labels: {', '.join(email['labels'])}")
            print()

        # Restore hints
        trash_emails = [e for e in found if e["in_trash"]]
        if trash_emails:
            print("=" * 60)
            print("To restore an email from trash, use this ID:")
            for e in trash_emails:
                print(f"  {e['id']}")
            print("\nOr open Gmail > Trash and search by subject.")


if __name__ == "__main__":
    main()
