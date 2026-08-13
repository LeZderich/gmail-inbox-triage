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

    # Chercher partout (inbox, trash, spam, all mail)
    queries = [
        f'filename:"{SEARCH_TERM}"',  # Recherche par nom de fichier
        f'has:attachment "{SEARCH_TERM}"',  # Backup: sujet/corps + pièce jointe
    ]

    found = []

    for query in queries:
        print(f"\n🔍 Recherche: {query}")
        
        # Chercher dans tous les emails (y compris corbeille)
        for include_trash in [False, True]:
            label = "TRASH" if include_trash else "ALL"
            print(f"   -> Dans: {label}")
            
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
                        # Récupérer les détails
                        full = service.users().messages().get(
                            userId="me", id=msg["id"], format="metadata",
                            metadataHeaders=["Subject", "From", "Date"]
                        ).execute()
                        
                        headers = {h["name"]: h["value"] for h in full.get("payload", {}).get("headers", [])}
                        labels = full.get("labelIds", [])
                        
                        found.append({
                            "id": msg["id"],
                            "subject": headers.get("Subject", "(sans sujet)"),
                            "from": headers.get("From", "?"),
                            "date": headers.get("Date", "?"),
                            "in_trash": "TRASH" in labels,
                            "labels": labels
                        })
                        
            except Exception as e:
                print(f"   Erreur: {e}")

    # Afficher les résultats
    print("\n" + "=" * 60)
    if not found:
        print("❌ Aucun email trouvé avec cette pièce jointe.")
    else:
        print(f"✅ {len(found)} email(s) trouvé(s):\n")
        for i, email in enumerate(found, 1):
            status = "🗑️ CORBEILLE" if email["in_trash"] else "📧 ACTIF"
            print(f"{i}. {status}")
            print(f"   ID: {email['id']}")
            print(f"   De: {email['from']}")
            print(f"   Sujet: {email['subject']}")
            print(f"   Date: {email['date']}")
            print(f"   Labels: {', '.join(email['labels'])}")
            print()
        
        # Instructions pour restaurer
        trash_emails = [e for e in found if e["in_trash"]]
        if trash_emails:
            print("=" * 60)
            print("Pour restaurer un email de la corbeille, utilise cet ID:")
            for e in trash_emails:
                print(f"  {e['id']}")
            print("\nOu va dans Gmail > Corbeille et cherche le sujet.")


if __name__ == "__main__":
    main()
