"""
Alerte ruptures de médicaments - version 1
------------------------------------------
Lit la liste officielle de l'ANSM (ruptures, tensions, remises à disposition),
l'enregistre dans une base SQLite, détecte les changements depuis le dernier
passage et prévient pour les médicaments que tu suis.

Utilisation :
    pip install requests beautifulsoup4
    python alerte_ruptures.py              # collecte + alertes
    python alerte_ruptures.py --chercher tamiflu   # chercher un médicament

Médicaments suivis : un mot-clé par ligne dans medicaments_suivis.txt
(ex. "amoxicilline", "tamiflu").

Notifications Telegram (optionnel) : définir les variables d'environnement
TELEGRAM_TOKEN et TELEGRAM_CHAT_ID. Sans elles, les alertes s'affichent
simplement dans le terminal.

Source : ANSM, Disponibilités des produits de santé (données publiques).
Ce script n'est pas un conseil médical.
"""

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL_ANSM = "https://ansm.sante.fr/disponibilites-des-produits-de-sante/medicaments"
DOSSIER = Path(__file__).resolve().parent
BASE = DOSSIER / "ruptures.db"
FICHIER_SUIVI = DOSSIER / "medicaments_suivis.txt"


# 1. COLLECTE ------------------------------------------------------------------

def telecharger_page() -> str:
    reponse = requests.get(
        URL_ANSM,
        timeout=30,
        headers={"User-Agent": "AlerteRuptures/1.0 (projet etudiant)"},
    )
    reponse.raise_for_status()
    return reponse.text


def lire_tableau(html: str) -> list[dict]:
    """Transforme le tableau HTML de l'ANSM en liste de médicaments."""
    soup = BeautifulSoup(html, "html.parser")
    medicaments = []
    for ligne in soup.select("tr.product-item"):
        cases = ligne.find_all("td")
        if len(cases) < 5:
            continue
        medicaments.append({
            "id_ansm": ligne.get("data-id"),
            "statut": cases[0].get_text(strip=True),
            "mise_a_jour": cases[1].get_text(strip=True),
            "nom": cases[2].get_text(" ", strip=True),
            "remise_dispo": cases[3].get_text(strip=True),
            "domaine": cases[4].get_text(" ", strip=True),
            "lien": "https://ansm.sante.fr" + (ligne.get("data-href") or ""),
        })
    return medicaments


# 2. BASE DE DONNÉES ---------------------------------------------------------------

def ouvrir_base() -> sqlite3.Connection:
    base = sqlite3.connect(BASE)
    base.execute("""
        CREATE TABLE IF NOT EXISTS medicaments (
            id_ansm TEXT PRIMARY KEY,
            nom TEXT, statut TEXT, mise_a_jour TEXT,
            remise_dispo TEXT, domaine TEXT, lien TEXT,
            vu_le TEXT
        )""")
    base.execute("""
        CREATE TABLE IF NOT EXISTS historique (
            date TEXT, id_ansm TEXT, nom TEXT,
            ancien_statut TEXT, nouveau_statut TEXT
        )""")
    return base


# 3. DÉTECTION DES CHANGEMENTS ---------------------------------------------------------

def comparer_et_enregistrer(base, medicaments: list[dict]) -> list[dict]:
    """Enregistre la liste et renvoie les changements depuis le dernier passage."""
    maintenant = datetime.now().isoformat(timespec="seconds")
    premier_passage = base.execute("SELECT COUNT(*) FROM medicaments").fetchone()[0] == 0
    changements = []
    ids_vus = set()

    for m in medicaments:
        ids_vus.add(m["id_ansm"])
        ancien = base.execute(
            "SELECT statut FROM medicaments WHERE id_ansm = ?", (m["id_ansm"],)
        ).fetchone()
        ancien_statut = ancien[0] if ancien else None

        if not premier_passage and ancien_statut != m["statut"]:
            changements.append({**m, "ancien_statut": ancien_statut or "nouveau"})
            base.execute(
                "INSERT INTO historique VALUES (?, ?, ?, ?, ?)",
                (maintenant, m["id_ansm"], m["nom"], ancien_statut, m["statut"]),
            )

        base.execute(
            """INSERT OR REPLACE INTO medicaments
               VALUES (:id_ansm, :nom, :statut, :mise_a_jour,
                       :remise_dispo, :domaine, :lien, :vu_le)""",
            {**m, "vu_le": maintenant},
        )

    # Un médicament qui disparaît de la liste n'est plus signalé par l'ANSM.
    if not premier_passage:
        for id_ansm, nom, statut in base.execute(
            "SELECT id_ansm, nom, statut FROM medicaments"
        ).fetchall():
            if id_ansm not in ids_vus and statut != "Retiré de la liste":
                changements.append({
                    "id_ansm": id_ansm, "nom": nom, "statut": "Retiré de la liste",
                    "ancien_statut": statut, "lien": URL_ANSM,
                })
                base.execute(
                    "UPDATE medicaments SET statut = ? WHERE id_ansm = ?",
                    ("Retiré de la liste", id_ansm),
                )
                base.execute(
                    "INSERT INTO historique VALUES (?, ?, ?, ?, ?)",
                    (maintenant, id_ansm, nom, statut, "Retiré de la liste"),
                )

    base.commit()
    return changements


# 4. ALERTES -----------------------------------------------------------------------

def lire_suivis() -> list[str]:
    if not FICHIER_SUIVI.exists():
        FICHIER_SUIVI.write_text("amoxicilline\ntamiflu\n", encoding="utf-8")
    return [
        ligne.strip().lower()
        for ligne in FICHIER_SUIVI.read_text(encoding="utf-8").splitlines()
        if ligne.strip() and not ligne.startswith("#")
    ]


def est_suivi(nom: str, suivis: list[str]) -> bool:
    nom = nom.lower()
    return any(mot in nom for mot in suivis)


def envoyer_alerte(texte: str) -> None:
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    print(texte, end="\n\n")
    if token and chat_id:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": texte},
            timeout=15,
        )


def formater(c: dict) -> str:
    return (
        f"💊 {c['nom']}\n"
        f"Statut : {c['ancien_statut']} → {c['statut']}\n"
        f"Détails et alternatives (ANSM) : {c['lien']}\n"
        f"Parlez-en à votre médecin ou pharmacien avant tout changement."
    )


def exporter_json(medicaments: list[dict]) -> None:
    """Écrit ruptures.json : le fichier que le futur site lira."""
    donnees = {
        "source": URL_ANSM,
        "collecte_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "nombre": len(medicaments),
        "medicaments": medicaments,
    }
    (DOSSIER / "ruptures.json").write_text(
        json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8"
    )


# 5. PROGRAMME PRINCIPAL ------------------------------------------------------------

def collecter() -> None:
    medicaments = lire_tableau(telecharger_page())
    if not medicaments:
        sys.exit("Aucun médicament lu : la page de l'ANSM a peut-être changé de format.")

    base = ouvrir_base()
    changements = comparer_et_enregistrer(base, medicaments)
    suivis = lire_suivis()

    par_statut: dict[str, int] = {}
    for m in medicaments:
        par_statut[m["statut"]] = par_statut.get(m["statut"], 0) + 1

    print(f"{len(medicaments)} médicaments signalés par l'ANSM :")
    for statut, nombre in sorted(par_statut.items(), key=lambda x: -x[1]):
        print(f"  - {statut} : {nombre}")
    print(f"{len(changements)} changement(s) depuis le dernier passage.\n")

    exporter_json(medicaments)

    alertes = [c for c in changements if est_suivi(c["nom"], suivis)]
    for c in alertes:
        envoyer_alerte(formater(c))
    if not alertes:
        print("Aucun changement pour tes médicaments suivis.")


def chercher(mot: str) -> None:
    base = ouvrir_base()
    lignes = base.execute(
        "SELECT nom, statut, mise_a_jour, lien FROM medicaments WHERE lower(nom) LIKE ?",
        (f"%{mot.lower()}%",),
    ).fetchall()
    if not lignes:
        print(f"« {mot} » n'est pas dans la liste de l'ANSM (lance d'abord une collecte).")
    for nom, statut, maj, lien in lignes:
        print(f"{statut:32} {maj}  {nom}\n{'':32} {lien}")


if __name__ == "__main__":
    parseur = argparse.ArgumentParser(description="Alerte ruptures de médicaments (ANSM)")
    parseur.add_argument("--chercher", help="chercher un médicament dans la base")
    args = parseur.parse_args()
    if args.chercher:
        chercher(args.chercher)
    else:
        collecter()
