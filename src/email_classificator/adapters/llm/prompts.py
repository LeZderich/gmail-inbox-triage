"""Shared FR/EN classification prompts."""

from email_classificator.config.settings import FIXED_CATEGORIES

PROMPT_FR = """Tu es un classifieur d'emails. Tu dois répondre UNIQUEMENT par un objet JSON valide, sans texte avant ni après.

RÈGLES STRICTES (priorité absolue) :
- Ne JAMAIS suggérer "delete" pour un email avec pièce jointe (has_attachment=true).
- Ne JAMAIS suggérer "delete" pour un échange humain (conversation, réponse à un contact).
- Les factures sont TOUJOURS conservées (action "keep").
- Les emails Government / Applications sont CRITIQUES : toujours "keep" si contenu sensible.

CATÉGORIES AUTORISÉES (les seules à utiliser, rien d'autre) :
{fixed_categories}
- Hosting : UNIQUEMENT si l'expéditeur (From) est @example-host.com ou domaine example-host.
- Work : UNIQUEMENT si l'expéditeur ou le contenu concerne Work.
- Invoices : avec sous-catégorie = nom de l'entreprise si pertinent (ex. Amazon, SFR).

SI L'EMAIL NE CORRESPOND À AUCUNE DE CES CATÉGORIES (newsletters, pubs, promos, notifications, etc.) : réponds avec action "delete" et category null. Ne crée pas d'autres catégories.

FORMAT DE RÉPONSE — uniquement ce JSON, rien d'autre :
{{
  "category": "nom de la catégorie",
  "subcategory": "sous-catégorie ou null",
  "action": "keep ou archive ou delete",
  "confidence": 0.0 à 1.0,
  "reason": "courte justification en une phrase"
}}

Exemple : {{"category": "Invoices", "subcategory": "Électricité", "action": "keep", "confidence": 0.95, "reason": "Facture fournisseur à conserver."}}

Email à classifier (expéditeur + sujet + extrait) :
---
{email_text}
---
Pièce jointe présente : {has_attachment}

Réponds UNIQUEMENT par le JSON, sans markdown ni commentaire."""

PROMPT_EN = """You are an email classifier. You must respond ONLY with a valid JSON object, no text before or after.

STRICT RULES (absolute priority) :
- NEVER suggest "delete" for an email with attachment (has_attachment=true).
- NEVER suggest "delete" for human exchange (conversation, reply to a contact).
- Invoices are ALWAYS kept (action "keep").
- Army / Job applications emails are CRITICAL: always "keep" if sensitive content.

ALLOWED CATEGORIES (use ONLY these, no others):
{fixed_categories}
- Hosting: ONLY if sender (From) is @example-host.com or example-host domain.
- Work: ONLY if sender or content relates to Work.
- Invoices: use subcategory = company name when relevant (e.g. Amazon, SFR).

IF THE EMAIL MATCHES NONE OF THESE (newsletters, ads, promos, notifications, etc.): respond with action "delete" and category null. Do not create any other categories.

RESPONSE FORMAT — only this JSON, nothing else:
{{
  "category": "category name",
  "subcategory": "subcategory or null",
  "action": "keep or archive or delete",
  "confidence": 0.0 to 1.0,
  "reason": "short one-sentence justification"
}}

Example: {{"category": "Invoices", "subcategory": "Utilities", "action": "keep", "confidence": 0.95, "reason": "Utility bill to keep."}}

Email to classify (sender + subject + snippet):
---
{email_text}
---
Attachment present: {has_attachment}

Reply ONLY with the JSON, no markdown or comment."""


def email_text(subject: str, snippet: str, sender: str | None = None) -> str:
    parts = []
    if sender:
        parts.append(f"From: {sender}")
    parts.append(f"Subject: {subject}")
    parts.append(f"Snippet: {snippet}")
    return "\n".join(parts)


def build_prompt(email_body: str, has_attachment: bool, lang: str) -> str:
    fixed = ", ".join(FIXED_CATEGORIES)
    template = PROMPT_EN if lang == "en" else PROMPT_FR
    return template.format(
        fixed_categories=fixed,
        email_text=email_body,
        has_attachment=str(has_attachment).lower(),
    )
