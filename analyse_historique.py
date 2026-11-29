"""
Analyse de l'historique des ruptures de médicaments (data.ansm)
---------------------------------------------------------------
Télécharge les fichiers publiés par l'ANSM (historique des déclarations de
ruptures et de risques de rupture depuis 2014), calcule les indicateurs du
tableau de bord et écrit historique.json, lu par le site.

L'ANSM met ces fichiers à jour une fois par an : le script cherche les liens
les plus récents sur la page de publication, avec une adresse de secours.

Source : https://ansm.sante.fr (data.ansm, documents transmis dans le cadre CADA)
"""

import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

PAGE_PUBLICATION = "https://ansm.sante.fr/page/documents-transmis-le-02-03-2026-data-ansm"
SECOURS = {
    "historique": "https://ansm.sante.fr/uploads/2026/03/03/260302-cada26v21-data-ansm-historique-ruptures-2026.xlsx",
    "synthese": "https://ansm.sante.fr/uploads/2026/03/03/260302-cada26v21-data-ansm-ruptures-2026.xlsx",
}
SORTIE = Path(__file__).resolve().parent / "historique.json"
ENTETES = {"User-Agent": "AccesSanteIDF/1.0 (projet etudiant)"}


# 1. TÉLÉCHARGEMENT -------------------------------------------------------------

def trouver_liens() -> dict[str, str]:
    """Cherche les fichiers xlsx les plus récents sur la page de publication."""
    liens = dict(SECOURS)
    try:
        html = requests.get(PAGE_PUBLICATION, headers=ENTETES, timeout=30).text
        for chemin in re.findall(r'href="([^"]+\.xlsx)"', html):
            url = chemin if chemin.startswith("http") else "https://ansm.sante.fr" + chemin
            if "historique-ruptures" in url:
                liens["historique"] = url
            elif url.endswith("-ruptures-" + url.split("-ruptures-")[-1]) and "historique" not in url:
                liens["synthese"] = url
    except requests.RequestException:
        pass
    return liens


def telecharger(url: str) -> pd.ExcelFile:
    reponse = requests.get(url, headers=ENTETES, timeout=60)
    reponse.raise_for_status()
    return pd.ExcelFile(io.BytesIO(reponse.content))


# 2. CALCULS --------------------------------------------------------------------

def par_annee(synthese: pd.ExcelFile) -> list[dict]:
    """Nombre de déclarations par année, réparties entre ruptures et risques."""
    df = synthese.parse("ruptures_nbDéclarations")
    tableau = df.pivot_table(index="année", columns="classification",
                             values="nb selon classification", aggfunc="sum").fillna(0)
    return [
        {"annee": int(annee), "rupture": int(ligne.get("rupture", 0)),
         "risque": int(ligne.get("risque", 0)),
         "total": int(ligne.get("rupture", 0) + ligne.get("risque", 0))}
        for annee, ligne in tableau.iterrows()
    ]


def repartition(synthese: pd.ExcelFile, feuille: str, libelle: str,
                valeur: str, maximum: int = 8) -> dict:
    """Répartition de la dernière année disponible (causes, classes, mesures)."""
    df = synthese.parse(feuille)
    annee = int(df["année"].max())
    derniere = df[df["année"] == annee].sort_values(valeur, ascending=False)
    total = int(derniere[valeur].sum())
    lignes = [{"libelle": str(r[libelle]).strip().capitalize(), "nombre": int(r[valeur])}
              for _, r in derniere.head(maximum).iterrows()]
    reste = total - sum(l["nombre"] for l in lignes)
    if reste > 0:
        lignes.append({"libelle": "Autres", "nombre": reste})
    return {"annee": annee, "total": total, "lignes": lignes}


def medicaments_recurrents(historique: pd.ExcelFile, maximum: int = 10) -> dict:
    """Médicaments qui ont fait l'objet du plus grand nombre de déclarations."""
    df = historique.parse(historique.sheet_names[0])
    df["date"] = pd.to_datetime(df["date"])
    groupes = (df.groupby(["cis", "name"])
                 .agg(declarations=("date", "size"), derniere=("date", "max"),
                      cause=("cause", lambda c: c.mode().iat[0]))
                 .reset_index()
                 .sort_values(["declarations", "derniere"], ascending=False)
                 .head(maximum))
    return {
        "periode": f"{df['date'].min():%Y} à {df['date'].max():%Y}",
        "nombre_declarations": int(len(df)),
        "nombre_medicaments": int(df["cis"].nunique()),
        "lignes": [
            {"nom": r["name"][:1].upper() + r["name"][1:], "declarations": int(r["declarations"]),
             "derniere": f"{r['derniere']:%m/%Y}", "cause": str(r["cause"])}
            for _, r in groupes.iterrows()
        ],
    }


def indicateurs(annees: list[dict]) -> dict:
    premiere, pic = annees[0], max(annees, key=lambda a: a["total"])
    derniere = annees[-1]
    return {
        "premiere_annee": premiere["annee"], "premiere_total": premiere["total"],
        "pic_annee": pic["annee"], "pic_total": pic["total"],
        "multiplication": round(pic["total"] / premiere["total"], 1),
        "derniere_annee": derniere["annee"], "derniere_total": derniere["total"],
        "part_risques_derniere": round(100 * derniere["risque"] / derniere["total"]),
    }


# 3. PROGRAMME PRINCIPAL ----------------------------------------------------------

def analyser() -> dict:
    liens = trouver_liens()
    synthese = telecharger(liens["synthese"])
    historique = telecharger(liens["historique"])
    annees = par_annee(synthese)
    return {
        "source": "ANSM, data.ansm (historique des déclarations de ruptures)",
        "fichiers": liens,
        "calcule_le": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "indicateurs": indicateurs(annees),
        "annees": annees,
        "causes": repartition(synthese, "ruptures_nbCauses", "Cause", "nbDéclarations", 6),
        "classes": repartition(synthese, "ruptures_nbDéclarations_ATC1", "Libellé ATC1", "nbDéclarations", 7),
        "mesures": repartition(synthese, "ruptures_RépartitionMesures", "Mesure", "nbDéclarations", 5),
        "recurrents": medicaments_recurrents(historique),
    }


if __name__ == "__main__":
    resultat = analyser()
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=1), encoding="utf-8")
    i = resultat["indicateurs"]
    print(f"Historique analysé : {i['premiere_total']} déclarations en {i['premiere_annee']}, "
          f"{i['pic_total']} en {i['pic_annee']} (x{i['multiplication']}).")
