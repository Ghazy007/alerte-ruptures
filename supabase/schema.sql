-- =====================================================================
-- Accès Santé IDF : base collaborative « accepte de nouveaux patients »
-- À coller dans Supabase > SQL Editor > New query > Run.
--
-- Principes :
--   * aucune donnée personnelle : ni nom, ni e-mail, ni texte libre ;
--   * le public peut AJOUTER un signalement, mais ne peut PAS lire la table brute ;
--   * le site lit uniquement une vue résumée (60 derniers jours, hors signalements masqués) ;
--   * un même appareil ne peut signaler qu'une fois par jour la même structure.
-- =====================================================================

create table if not exists public.signalements (
  id            bigint generated always as identity primary key,
  structure_id  text        not null check (structure_id ~ '^[0-9A-Z]{9}$'),     -- numéro FINESS
  resultat      text        not null check (resultat in ('accepte', 'liste_attente', 'refuse', 'sans_reponse')),
  condition     text        check (condition in ('aucune', 'secteur', 'enfants', 'adultes', 'autre')),
  appareil      text        not null check (appareil ~ '^[0-9a-f-]{36}$'),     -- identifiant aléatoire de l'appareil
  jour          date        not null default current_date,
  cree_le       timestamptz not null default now(),
  masque        boolean     not null default false,                             -- modération
  unique (structure_id, appareil, jour)
);

comment on table public.signalements is
  'Signalements anonymes de patients : la structure accepte-t-elle de nouveaux patients comme médecin traitant ?';

-- Sécurité : RLS activée, seul l'ajout est autorisé au public.
alter table public.signalements enable row level security;

drop policy if exists "ajout public" on public.signalements;
create policy "ajout public" on public.signalements
  for insert to anon
  with check (masque = false and jour = current_date);

revoke all on public.signalements from anon, authenticated;
grant insert (structure_id, resultat, condition, appareil) on public.signalements to anon;

-- Vue résumée lue par le site : un résultat agrégé par structure.
create or replace view public.signalements_resume as
select
  structure_id,
  count(*) filter (where resultat = 'accepte')        as accepte,
  count(*) filter (where resultat = 'liste_attente')  as liste_attente,
  count(*) filter (where resultat = 'refuse')         as refuse,
  count(*) filter (where resultat = 'sans_reponse')   as sans_reponse,
  max(jour)                                           as dernier,
  max(jour) filter (where resultat = 'accepte')       as dernier_accepte
from public.signalements
where not masque
  and jour >= current_date - 60
group by structure_id;

grant select on public.signalements_resume to anon;

-- Modération : pour masquer un signalement abusif, dans Table Editor ou ici :
--   update public.signalements set masque = true where id = 123;

-- Conservation : 12 mois maximum (voir la politique de confidentialité).
-- À programmer une fois par jour (Supabase > Database > Cron, extension pg_cron) :
--   delete from public.signalements where jour < current_date - 365;
