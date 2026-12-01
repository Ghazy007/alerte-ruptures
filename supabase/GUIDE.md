# Activer le partage des signalements (Supabase)

Durée : 10 minutes. Gratuit.

1. Créer un compte sur https://supabase.com et un **nouveau projet**.
   - Région : **Europe (Paris ou Frankfurt)**, pour garder les données dans l'Union européenne.
   - Noter le mot de passe de la base dans un gestionnaire de mots de passe.
2. Dans le projet : **SQL Editor → New query**, coller tout le contenu de `schema.sql`, puis **Run**.
3. Dans **Project Settings → API**, copier :
   - l'**URL du projet** (`https://xxxx.supabase.co`) ;
   - la clé **anon public**. Elle est faite pour être publique : la sécurité vient des règles de `schema.sql`.
   - Ne jamais copier la clé **service_role** dans le site.
4. Dans `index.html`, remplacer la ligne :
   ```js
   const COLLAB = { url: "", cle: "" };
   ```
   par :
   ```js
   const COLLAB = { url: "https://xxxx.supabase.co", cle: "la-cle-anon" };
   ```
5. `git add index.html`, `git commit`, `git push`. Le badge « Partage entre patients : actif » apparaît dans l'onglet Médecin traitant.

## Modération

Table Editor → `signalements` → passer `masque` à `true` sur une ligne abusive. Elle disparaît de l'affichage immédiatement.

## Conservation

Programmer la suppression des signalements de plus de 12 mois (Database → Cron) :

```sql
delete from public.signalements where jour < current_date - 365;
```
