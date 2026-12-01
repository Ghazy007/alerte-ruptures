"""
Pharmacies d'Île-de-France - pour « Où trouver mon médicament ? »
-----------------------------------------------------------------
Récupère les pharmacies d'officine (catégorie FINESS 620) dans l'open data de la
Région Île-de-France et écrit pharmacies.json, chargé par le site à la demande.

Le répertoire FINESS ne contient ni e-mail ni stock : la demande automatique
aux pharmacies passera par les pharmacies inscrites (voir docs/demandes-pharmacies.md).
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import requests

from structures import nom_lisible, telephone

URL = "https://data.iledefrance.fr/api/explore/v2.1/catalog/datasets/finess/exports/json"
SORTIE = Path(__file__).resolve().parent / "pharmacies.json"


def nom_pharmacie(rs: str) -> str:
    """'SELARL PHARMACIE DU GRAND PARC' -> 'Pharmacie Du Grand Parc'."""
    nom = nom_lisible(rs)
    for forme in ("Selarl ", "Seleurl ", "Selafa ", "Selas ", "Sarl ", "Snc ", "Eurl ", "Sas ", "Spfpl ", "Sel "):
        if nom.startswith(forme):
            nom = nom[len(forme):]
    return nom


def collecter() -> None:
    reponse = requests.get(
        URL,
        params={"where": "categetab=620",
                "select": "nofinesset,rs,address,ligneacheminement,telephone,coord"},
        timeout=60,
    )
    reponse.raise_for_status()
    pharmacies = [
        [p["nofinesset"], nom_pharmacie(p["rs"] or ""),
         f"{(p.get('address') or '').title()}, {p.get('ligneacheminement') or ''}".strip(", "),
         telephone(p.get("telephone")), round(p["coord"]["lat"], 5), round(p["coord"]["lon"], 5)]
        for p in reponse.json() if p.get("coord")
    ]
    SORTIE.write_text(json.dumps({
        "source": "Répertoire FINESS, open data Région Île-de-France",
        "collecte_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "colonnes": ["id", "nom", "adresse", "tel", "lat", "lon"],
        "pharmacies": pharmacies,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    avec_tel = sum(1 for p in pharmacies if p[3])
    print(f"{len(pharmacies)} pharmacies enregistrées, dont {avec_tel} avec un téléphone.")


if __name__ == "__main__":
    collecter()
