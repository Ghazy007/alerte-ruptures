-- Tests du moteur de demandes aux pharmacies (supabase/demandes.sql).
-- Lancés par l'intégration continue sur un PostgreSQL neuf ; un échec arrête tout.
\set ON_ERROR_STOP on

create schema if not exists auth;
create or replace function auth.uid() returns uuid language sql
  as $$ select '00000000-0000-0000-0000-000000000001'::uuid $$;
\i supabase/demandes.sql

insert into medicaments_eligibles values ('M1', 'Amoxicilline', 'Rupture de stock');
insert into pharmacies_partenaires (finess, nom, lat, lon, canal, contact, max_par_jour, actif) values
  ('750000001','P1',48.892,2.348,'email','a@x',15,true), ('750000002','P2',48.893,2.349,'email','b@x',15,true),
  ('750000003','P3',48.890,2.350,'email','c@x',15,true), ('750000004','P4',48.889,2.344,'email','d@x',15,true),
  ('750000005','P5',48.887,2.352,'email','e@x',15,true), ('750000006','P6',48.886,2.345,'email','f@x',15,true),
  ('750000007','P7',48.891,2.347,'email','g@x',15,false);

do $$
declare n int;
begin
  -- Règle 1 : médicament hors liste refusé
  begin
    insert into demandes (patient, medicament, lat, lon) values (gen_random_uuid(), 'X9', 48.89, 2.35);
    raise exception 'ECHEC : médicament non éligible accepté';
  exception when foreign_key_violation then null; end;

  -- 3 patients, même médicament, même quartier
  insert into demandes (patient, medicament, lat, lon) values
    ('00000000-0000-0000-0000-000000000001','M1',48.89,2.35),
    ('00000000-0000-0000-0000-000000000002','M1',48.89,2.35),
    ('00000000-0000-0000-0000-000000000003','M1',48.89,2.35);

  -- Doublon refusé
  begin
    insert into demandes (patient, medicament, lat, lon) values ('00000000-0000-0000-0000-000000000001','M1',48.89,2.35);
    raise exception 'ECHEC : doublon accepté';
  exception when raise_exception then
    if sqlerrm like 'ECHEC%' then raise; end if;
  end;

  -- Passage 1 : 5 messages groupés (P7 inactive exclue), 3 patients chacun
  select count(*) into n from preparer_messages();
  assert n = 5, format('attendu 5 messages, obtenu %s', n);
  assert (select bool_and(nb_patients = 3) from messages), 'messages non groupés';
  assert not exists (select 1 from messages where pharmacie = '750000007'), 'pharmacie inactive sollicitée';

  -- Passage 2 immédiat : aucun nouveau message
  select count(*) into n from preparer_messages();
  assert n = 0, 'messages envoyés en double';

  -- P1 répond, un 4e patient arrive : aucun nouveau message, réponse partagée
  perform repondre((select jeton from messages where pharmacie = '750000001'), 'commandable', now() + interval '1 day');
  insert into demandes (patient, medicament, lat, lon) values ('00000000-0000-0000-0000-000000000004','M1',48.89,2.35);
  select count(*) into n from preparer_messages();
  assert n = 0, format('4e patient : %s message(s) en trop', n);
  assert (select count(*) from messages) = 5, 'plus de 5 messages au total';
  assert (select max(c) from (select count(*) c from sollicitations group by demande) t) <= 5, 'plus de 5 pharmacies par demande';
  assert exists (select 1 from sollicitations s join demandes d on d.id = s.demande
                 where d.patient = '00000000-0000-0000-0000-000000000004' and s.pharmacie = '750000001' and s.message is null),
         'réponse de P1 non partagée avec le 4e patient';

  -- Lien de réponse invalide refusé
  begin
    perform repondre(gen_random_uuid(), 'disponible');
    raise exception 'ECHEC : lien invalide accepté';
  exception when raise_exception then
    if sqlerrm like 'ECHEC%' then raise; end if;
  end;

  -- Quota : 3 demandes par jour
  insert into medicaments_eligibles values ('M2','B','Rupture de stock'), ('M3','C','Rupture de stock'), ('M4','D','Rupture de stock');
  insert into demandes (patient, medicament, lat, lon) values
    ('00000000-0000-0000-0000-000000000009','M2',48.89,2.35),
    ('00000000-0000-0000-0000-000000000009','M3',48.89,2.35),
    ('00000000-0000-0000-0000-000000000009','M1',48.89,2.35);
  begin
    insert into demandes (patient, medicament, lat, lon) values ('00000000-0000-0000-0000-000000000009','M4',48.89,2.35);
    raise exception 'ECHEC : quota journalier dépassé';
  exception when raise_exception then
    if sqlerrm like 'ECHEC%' then raise; end if;
  end;

  raise notice 'TOUS LES TESTS DU MOTEUR SONT PASSÉS';
end $$;
