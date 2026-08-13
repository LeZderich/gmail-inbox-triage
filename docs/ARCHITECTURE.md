# Architecture

## Interfaces principales (contrats)

| Interface | Fichier | Rôle |
|-----------|---------|------|
| `EmailRepository` | `domain/interfaces.py` | Lister des emails, récupérer le corps, déplacer en corbeille, ajouter un label |
| `EmailClassifier` | `domain/interfaces.py` | Décider action (KEEP/TRASH) + catégorie à partir d’un email |
| `LabelManager` | `domain/interfaces.py` | Créer/retrouver des labels (fixes + dynamiques), appliquer labels, archiver |

## Flux de données

1. **CleanInboxUseCase.run()**  
   Boucle jusqu’à `max_emails` ou fin des messages :
   - `repository.list_batch(batch_size, page_token)` → liste de `EmailSummary`
   - Pour chaque résumé : `repository.get_email(summary)` → `Email`
   - `classifier.classify(email)` → `ClassificationResult`
   - Si `action == TRASH` → `repository.move_to_trash(id)`
   - Si `action == KEEP` → `label_manager.ensure_label` / `create_dynamic_label` puis `repository.add_label(id, label_id)`

2. **Catégories fixes**  
   Définies dans `config/settings.py` (FIXED_CATEGORIES).  
   Cas particulier : **Invoices** → sous-label par expéditeur (ex. Invoices/Amazon).

3. **Catégories dynamiques**  
   Toute catégorie retournée par le classifieur qui n’est pas dans FIXED_CATEGORIES → `LabelManager.create_dynamic_label(nom)`.

## Points d’extension

- **Nouveau classifieur** : implémenter `EmailClassifier` (ex. autre modèle Ollama, règle métier).
- **Autre source d’emails** : implémenter `EmailRepository` (ex. IMAP).
- **Nouvelles catégories fixes** : ajouter un nom dans `FIXED_CATEGORIES` et gérer un cas particulier dans `DefaultBatchProcessor._resolve_label` si besoin.
- **Règles métier avant LLM** : dans `OllamaEmailClassifier.classify`, conserver les règles de conservation (pièces jointes, etc.) puis appeler le LLM pour le reste.
- **Détection de groupes similaires** : en post-traitement ou dans le batch processor, grouper par expéditeur/sujet et créer des labels dynamiques dédiés.
