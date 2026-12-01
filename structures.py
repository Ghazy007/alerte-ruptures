"""
Structures de santé en Île-de-France - pour la carte "médecin traitant"
-----------------------------------------------------------------------
Récupère dans le répertoire FINESS (open data de la Région Île-de-France) :
  - les maisons de santé pluriprofessionnelles,
  - les centres de santé (hors centres dentaires, ophtalmologiques, etc.),
  - les CPTS, chargées de faciliter l'accès à un médecin traitant.
Écrit structures.json, lu par la carte du site.

Source : https://data.iledefrance.fr/explore/dataset/finess/
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

URL = "https://data.iledefrance.fr/api/explore/v2.1/catalog/datasets/finess/exports/json"
SORTIE = Path(__file__).resolve().parent / "structures.json"

TYPES = {
    603: "Maison de santé",
    124: "Centre de santé",
    604: "CPTS",
}

# Centres de santé qui ne font pas de médecine générale (d'après leur nom)
SPECIALISES = re.compile(
    r"DENT|ORTHODON|IMPLANT|SMILE|SOURIRE|OPHTA|VISION|OPTIQ|YEUX|OEIL|"
    r"RADIOLOG|IMAGERIE|AUDITION|INFIRMIER",
    re.IGNORECASE,
)


def nom_lisible(nom: str) -> str:
    """'CDS MARCADET' -> 'Centre de santé Marcadet', 'MSP X' -> 'Maison de santé X'."""
    nom = nom.title()
    for abrege, complet in (("Cds ", "Centre de santé "), ("Msp ", "Maison de santé "),
                            ("Cpts ", "CPTS "), ("Cms ", "Centre médical ")):
        if nom.startswith(abrege):
            nom = complet + nom[len(abrege):]
    return nom


def telephone(numero: str | None) -> str:
    if not numero or len(numero) != 10:
        return ""
    return " ".join(numero[i:i + 2] for i in range(0, 10, 2))


def collecter() -> None:
    reponse = requests.get(
        URL,
        params={
            "where": "categetab in (124,603,604)",
            "select": "nofinesset,rs,categetab,address,ligneacheminement,telephone,coord",
        },
        timeout=60,
    )
    reponse.raise_for_status()

    structures = []
    for s in reponse.json():
        if not s.get("coord"):
            continue
        if s["categetab"] == 124 and SPECIALISES.search(s["rs"] or ""):
            continue
        structures.append({
            "id": s.get("nofinesset") or "",
            "nom": nom_lisible(s["rs"] or ""),
            "type": TYPES[s["categetab"]],
            "adresse": f"{(s.get('address') or '').title()}, {s.get('ligneacheminement') or ''}".strip(", "),
            "tel": telephone(s.get("telephone")),
            "lat": round(s["coord"]["lat"], 5),
            "lon": round(s["coord"]["lon"], 5),
        })

    structures.sort(key=lambda s: (s["type"], s["nom"]))
    SORTIE.write_text(
        json.dumps({
            "source": "Répertoire FINESS, open data Région Île-de-France",
            "collecte_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
            "structures": structures,
        }, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    nombre = {t: sum(s["type"] == t for s in structures) for t in TYPES.values()}
    print(f"{len(structures)} structures enregistrées : {nombre}")


if __name__ == "__main__":
    collecter()
