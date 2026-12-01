"""Tests des fonctions clés du pipeline : lecture ANSM, détection des changements,
nettoyage des structures de santé et indicateurs historiques."""

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import alerte_ruptures as ar          # noqa: E402
import analyse_historique as ah       # noqa: E402
import structures as st               # noqa: E402
import pharmacies as ph               # noqa: E402

PAGE_ANSM = """
<table><tbody>
<tr class="product-item" data-id="1" data-href="/disponibilites/medicaments/tamiflu">
  <td class="text-warning">Tension d&#039;approvisionnement</td>
  <td data-value="2026/11/27">27/11/2026</td>
  <td>Tamiflu 6 mg/ml – [oséltamivir]</td>
  <td data-value="2026/11/29"><b></b></td>
  <td> Infectiologie </td>
</tr>
<tr class="product-item" data-id="2" data-href="/disponibilites/medicaments/tranxene">
  <td class="text-danger">Rupture de stock</td>
  <td>27/11/2026</td><td>Tranxène 20 mg</td><td></td><td>Psychiatrie</td>
</tr>
<tr class="product-item" data-id="3"><td>ligne incomplète</td></tr>
</tbody></table>
"""


# --- Lecture de la page de l'ANSM -------------------------------------------------

def test_lire_tableau_extrait_les_medicaments():
    meds = ar.lire_tableau(PAGE_ANSM)
    assert len(meds) == 2                                   # la ligne incomplète est ignorée
    assert meds[0]["statut"] == "Tension d'approvisionnement"
    assert meds[0]["domaine"] == "Infectiologie"
    assert meds[0]["lien"] == "https://ansm.sante.fr/disponibilites/medicaments/tamiflu"
    assert meds[1]["statut"] == "Rupture de stock"


def test_lire_tableau_page_vide():
    assert ar.lire_tableau("<html></html>") == []


# --- Détection des changements -----------------------------------------------------

@pytest.fixture
def base(tmp_path, monkeypatch):
    monkeypatch.setattr(ar, "BASE", tmp_path / "test.db")
    return ar.ouvrir_base()


def test_premier_passage_sans_alerte(base):
    assert ar.comparer_et_enregistrer(base, ar.lire_tableau(PAGE_ANSM)) == []


def test_changement_de_statut_detecte(base):
    meds = ar.lire_tableau(PAGE_ANSM)
    ar.comparer_et_enregistrer(base, meds)
    meds[0]["statut"] = "Remise à disposition"
    changements = ar.comparer_et_enregistrer(base, meds)
    assert len(changements) == 1
    assert changements[0]["ancien_statut"] == "Tension d'approvisionnement"
    assert changements[0]["statut"] == "Remise à disposition"
    historique = base.execute("SELECT COUNT(*) FROM historique").fetchone()[0]
    assert historique == 1


def test_medicament_retire_de_la_liste(base):
    meds = ar.lire_tableau(PAGE_ANSM)
    ar.comparer_et_enregistrer(base, meds)
    changements = ar.comparer_et_enregistrer(base, meds[:1])
    assert [c["statut"] for c in changements] == ["Retiré de la liste"]


def test_est_suivi_insensible_a_la_casse():
    assert ar.est_suivi("TAMIFLU 6 mg", ["tamiflu"])
    assert not ar.est_suivi("Doliprane", ["tamiflu"])


# --- Structures de santé ------------------------------------------------------------

@pytest.mark.parametrize("brut, attendu", [
    ("CDS MARCADET", "Centre de santé Marcadet"),
    ("MSP JULES JOFFRIN", "Maison de santé Jules Joffrin"),
    ("CPTS PARIS 18", "CPTS Paris 18"),
    ("CENTRE MEDICAL EUROPE", "Centre Medical Europe"),
])
def test_nom_lisible(brut, attendu):
    assert st.nom_lisible(brut) == attendu


def test_telephone_formate():
    assert st.telephone("0146069282") == "01 46 06 92 82"
    assert st.telephone(None) == ""
    assert st.telephone("123") == ""


def test_centres_specialises_exclus():
    assert st.SPECIALISES.search("CENTRE DENTAIRE DE LA GARE")
    assert st.SPECIALISES.search("CENTRE OPHTALMOLOGIQUE")
    assert not st.SPECIALISES.search("CENTRE MUNICIPAL DE SANTE")


# --- Indicateurs historiques -----------------------------------------------------------

def test_indicateurs_historiques():
    annees = [
        {"annee": 2014, "rupture": 345, "risque": 91, "total": 436},
        {"annee": 2023, "rupture": 1581, "risque": 3344, "total": 4925},
        {"annee": 2024, "rupture": 1076, "risque": 2733, "total": 3809},
    ]
    i = ah.indicateurs(annees)
    assert i["pic_annee"] == 2023
    assert i["multiplication"] == 11.3
    assert i["part_risques_derniere"] == 72


@pytest.mark.parametrize("brut, attendu", [
    ("SELARL PHARMACIE DU GRAND PARC", "Pharmacie Du Grand Parc"),
    ("SELEURL PHARMACIE HARCHOUCHE", "Pharmacie Harchouche"),
    ("PHARMACIE CUSTINE", "Pharmacie Custine"),
])
def test_nom_pharmacie_sans_forme_juridique(brut, attendu):
    assert ph.nom_pharmacie(brut) == attendu
