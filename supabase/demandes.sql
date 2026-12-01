-- =====================================================================
-- Accès Santé IDF : demandes de disponibilité aux pharmacies (EN PRÉPARATION)
--
-- Le patient connecté envoie UNE demande pour un médicament en rupture ou en
-- tension. Le moteur la transmet aux pharmacies PARTENAIRES proches, qui
-- répondent en un clic : disponible, commandable pour une date, ou non.
--
-- Règles anti-spam (appliquées dans la base, pas seulement dans le site) :
--   1. seuls les médicaments en rupture ou en tension (liste ANSM) ;
--   2. 3 demandes par jour et 10 par semaine et par patient ;
--   3. 5 pharmacies au maximum par demande, dans un rayon de 10 km au plus ;
--   4. une réponse de pharmacie vaut 4 heures pour TOUS les patients : pas de nouvel envoi ;
--   5. les demandes identiques sont regroupées : la pharmacie reçoit UN message
--      (« 3 patients cherchent ce médicament »), pas trois ;
--   6. chaque pharmacie fixe son plafond de messages par jour et peut tout suspendre.
--
-- Aucun stock n'est publié : on transmet la réponse ponctuelle d'une pharmacie
-- à une question précise, datée, aux seuls patients qui l'ont posée.
-- =====================================================================

-- Liste des médicaments éligibles, synchronisée par le robot de collecte.
create table if not exists public.medicaments_eligibles (
  id_ansm  text primary key,
  nom      text not null,
  statut   text not null check (statut in ('Rupture de stock', 'Tension d''approvisionnement'))
);

-- Pharmacies inscrites (opt-in). Le contact n'est JAMAIS lisible par le public.
create table if not exists public.pharmacies_partenaires (
  finess        text primary key check (finess ~ '^[0-9A-Z]{9}$'),
  nom           text not null,
  lat           double precision not null,
  lon           double precision not null,
  canal         text not null check (canal in ('email', 'sms')),
  contact       text not null,
  max_par_jour  int  not null default 15 check (max_par_jour between 1 and 100),
  actif         boolean not null default true,
  inscrite_le   timestamptz not null default now()
);

-- Demandes des patients. La position est arrondie (~1 km) pour la confidentialité.
create table if not exists public.demandes (
  id            bigint generated always as identity primary key,
  patient       uuid not null,
  medicament    text not null references public.medicaments_eligibles (id_ansm),
  lat           numeric(6,2) not null,
  lon           numeric(6,2) not null,
  rayon_km      int  not null default 3 check (rayon_km between 1 and 10),
  creee_le      timestamptz not null default now()
);

-- Une ligne par (demande, pharmacie) : qui a été sollicité.
create table if not exists public.sollicitations (
  demande       bigint not null references public.demandes (id) on delete cascade,
  pharmacie     text   not null references public.pharmacies_partenaires (finess),
  message       bigint,                             -- message groupé qui l'a portée
  primary key (demande, pharmacie)
);

-- Messages réellement envoyés aux pharmacies (un message peut couvrir plusieurs demandes).
create table if not exists public.messages (
  id            bigint generated always as identity primary key,
  pharmacie     text not null references public.pharmacies_partenaires (finess),
  medicament    text not null references public.medicaments_eligibles (id_ansm),
  nb_patients   int  not null,
  jeton         uuid not null default gen_random_uuid() unique,   -- lien de réponse en un clic
  envoye_le     timestamptz not null default now()
);

-- Réponses des pharmacies, valables 4 heures.
create table if not exists public.reponses (
  id            bigint generated always as identity primary key,
  pharmacie     text not null references public.pharmacies_partenaires (finess),
  medicament    text not null references public.medicaments_eligibles (id_ansm),
  reponse       text not null check (reponse in ('disponible', 'commandable', 'indisponible')),
  disponible_le timestamptz,
  repondu_le    timestamptz not null default now(),
  valable_jusqu timestamptz not null default now() + interval '4 hours',
  check (reponse <> 'commandable' or disponible_le is not null)
);

-- Distance en km (formule de haversine).
create or replace function public.distance_km(lat1 double precision, lon1 double precision,
                                               lat2 double precision, lon2 double precision)
returns double precision language sql immutable as $$
  select 12742 * asin(sqrt(
    power(sin(radians(lat2 - lat1) / 2), 2) +
    cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lon2 - lon1) / 2), 2)));
$$;

-- Règle 2 : quotas par patient.
create or replace function public.verifier_quota() returns trigger language plpgsql as $$
begin
  if exists (select 1 from public.demandes
             where patient = new.patient and medicament = new.medicament
               and creee_le > now() - interval '1 day') then
    raise exception 'Vous avez déjà une demande en cours pour ce médicament.';
  end if;
  if (select count(*) from public.demandes
      where patient = new.patient and creee_le > now() - interval '1 day') >= 3 then
    raise exception 'Quota atteint : 3 demandes par jour au maximum.';
  end if;
  if (select count(*) from public.demandes
      where patient = new.patient and creee_le > now() - interval '7 days') >= 10 then
    raise exception 'Quota atteint : 10 demandes par semaine au maximum.';
  end if;
  return new;
end $$;

drop trigger if exists quota_demandes on public.demandes;
create trigger quota_demandes before insert on public.demandes
  for each row execute function public.verifier_quota();

-- Le moteur : prépare les messages à envoyer, en appliquant les règles 3 à 6.
-- Appelé toutes les 15 minutes (pg_cron) ; un service d'envoi (e-mail, SMS)
-- lit ensuite les messages créés et les expédie.
--   * réponse encore valable      -> le patient la reçoit, AUCUN message envoyé ;
--   * message envoyé il y a < 4 h -> le patient est rattaché à ce message, AUCUN nouvel envoi ;
--   * sinon                       -> UN message groupé par (pharmacie, médicament).
create or replace function public.preparer_messages() returns setof public.messages
language plpgsql as $$
declare
  cible record;
  nouveau public.messages;
begin
  create temp table if not exists candidats (demande bigint, pharmacie text, medicament text) on commit drop;
  truncate candidats;

  -- Les 5 pharmacies actives les plus proches de chaque demande récente (règle 3),
  -- en excluant celles déjà associées à cette demande.
  insert into candidats
  select d.id, p.finess, d.medicament
  from public.demandes d
  cross join lateral (
    select ph.finess
    from public.pharmacies_partenaires ph
    where ph.actif and public.distance_km(d.lat, d.lon, ph.lat, ph.lon) <= d.rayon_km
    order by public.distance_km(d.lat, d.lon, ph.lat, ph.lon)
    limit 5
  ) p
  where d.creee_le > now() - interval '1 day'
    and not exists (select 1 from public.sollicitations s where s.demande = d.id and s.pharmacie = p.finess);

  -- Règle 4 : une réponse valable existe -> on la partage, sans rien envoyer.
  insert into public.sollicitations (demande, pharmacie, message)
  select c.demande, c.pharmacie, null from candidats c
  where exists (select 1 from public.reponses r where r.pharmacie = c.pharmacie
                and r.medicament = c.medicament and r.valable_jusqu > now());
  delete from candidats c using public.sollicitations s
  where s.demande = c.demande and s.pharmacie = c.pharmacie;

  -- Message récent sans réponse -> on rattache le patient à ce message.
  insert into public.sollicitations (demande, pharmacie, message)
  select c.demande, c.pharmacie,
         (select m.id from public.messages m where m.pharmacie = c.pharmacie and m.medicament = c.medicament
            and m.envoye_le > now() - interval '4 hours' order by m.envoye_le desc limit 1)
  from candidats c
  where exists (select 1 from public.messages m where m.pharmacie = c.pharmacie
                and m.medicament = c.medicament and m.envoye_le > now() - interval '4 hours');
  update public.messages m set nb_patients = (select count(*) from public.sollicitations s where s.message = m.id)
  where m.envoye_le > now() - interval '4 hours';
  delete from candidats c using public.sollicitations s
  where s.demande = c.demande and s.pharmacie = c.pharmacie;

  -- Règle 5 : un seul message par (pharmacie, médicament), quel que soit le nombre de patients.
  for cible in
    select c.pharmacie, c.medicament, count(*) as nb, array_agg(c.demande) as demandes
    from candidats c group by c.pharmacie, c.medicament order by c.pharmacie, c.medicament
  loop
    -- Règle 6 : plafond quotidien choisi par la pharmacie (réessayé au passage suivant).
    if (select count(*) from public.messages m
        where m.pharmacie = cible.pharmacie and m.envoye_le > now() - interval '1 day')
       >= (select max_par_jour from public.pharmacies_partenaires where finess = cible.pharmacie) then
      continue;
    end if;
    insert into public.messages (pharmacie, medicament, nb_patients)
    values (cible.pharmacie, cible.medicament, cible.nb) returning * into nouveau;
    insert into public.sollicitations (demande, pharmacie, message)
    select unnest(cible.demandes), cible.pharmacie, nouveau.id;
    return next nouveau;
  end loop;
end $$;

-- Réponse en un clic depuis le lien reçu par la pharmacie (sans compte).
create or replace function public.repondre(p_jeton uuid, p_reponse text, p_disponible_le timestamptz default null)
returns void language plpgsql security definer as $$
declare m public.messages;
begin
  select * into m from public.messages where jeton = p_jeton and envoye_le > now() - interval '24 hours';
  if not found then raise exception 'Lien expiré ou invalide.'; end if;
  insert into public.reponses (pharmacie, medicament, reponse, disponible_le)
  values (m.pharmacie, m.medicament, p_reponse, p_disponible_le);
end $$;

-- Ce que voit un patient : les réponses valables pour SES demandes uniquement.
create or replace view public.mes_reponses as
select d.id as demande, d.medicament, ph.nom as pharmacie, r.reponse, r.disponible_le, r.repondu_le
from public.demandes d
join public.sollicitations s on s.demande = d.id
join public.pharmacies_partenaires ph on ph.finess = s.pharmacie
join public.reponses r on r.pharmacie = s.pharmacie and r.medicament = d.medicament
                      and r.valable_jusqu > now()
where d.patient = auth.uid();
