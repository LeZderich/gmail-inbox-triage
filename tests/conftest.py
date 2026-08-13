"""Pytest fixtures: keep unit tests off the developer's mailbox .env."""

import os

# Public example keep-list only — never inherit FIXED_CATEGORIES from a local .env.
os.environ.pop("FIXED_CATEGORIES", None)
os.environ["EMAIL_CLASSIFICATOR_SKIP_DOTENV"] = "1"
