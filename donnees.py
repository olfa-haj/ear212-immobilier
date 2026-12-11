"""Téléchargement, chargement et nettoyage des données DVF 2024."""

import requests
import pandas as pd
from pathlib import Path

# --- Configuration -----------------------------------------------------------
DATA_DIR = Path("data")
DEPARTEMENTS = ["75", "77", "78", "91", "92", "93", "94", "95"]
URL = "https://files.data.gouv.fr/geo-dvf/latest/csv/2024/departements/{dep}.csv.gz"

COLONNES = [
    "id_mutation",
    "nature_mutation",
    "valeur_fonciere",
    "code_commune",
    "nom_commune",
    "type_local",
    "surface_reelle_bati",
]

DTYPES = {"code_commune": str}


# --- Téléchargement ----------------------------------------------------------
def telecharger():
    """Télécharge les 8 fichiers DVF 2024 dans data/ s'ils n'existent pas."""
    DATA_DIR.mkdir(exist_ok=True)
    for dep in DEPARTEMENTS:
        chemin = DATA_DIR / f"{dep}.csv.gz"
        if chemin.exists():
            print(f"  {dep} → déjà présent")
            continue
        print(f"  Téléchargement {dep}…", end=" ", flush=True)
        reponse = requests.get(URL.format(dep=dep), stream=True, timeout=120)
        reponse.raise_for_status()
        with open(chemin, "wb") as f:
            for bloc in reponse.iter_content(8192):
                f.write(bloc)
        print("✓")


# --- Chargement et nettoyage -------------------------------------------------
def charger_et_nettoyer():
    """Charge les fichiers, filtre et nettoie les ventes de logements."""
    # Concaténer les 8 départements
    cadres = []
    for dep in DEPARTEMENTS:
        chemin = DATA_DIR / f"{dep}.csv.gz"
        df = pd.read_csv(
            chemin,
            compression="gzip",
            usecols=COLONNES,
            dtype=DTYPES,
            low_memory=False,
        )
        cadres.append(df)
    df = pd.concat(cadres, ignore_index=True)

    # 1. Garder les ventes d'appartements ou maisons avec prix et surface > 0
    masque = (
        (df["nature_mutation"] == "Vente")
        & (df["type_local"].isin(["Appartement", "Maison"]))
        & (df["valeur_fonciere"] > 0)
        & (df["surface_reelle_bati"] > 0)
    )
    df = df[masque].copy()

    # 2. Supprimer les doublons exacts sur les colonnes lues
    df = df.drop_duplicates()

    # 3. Ne garder que les mutations avec exactement un logement
    #    (les dépendances sont déjà exclues par le filtre type_local)
    comptage = df.groupby("id_mutation")["type_local"].transform("size")
    df = df[comptage == 1].copy()

    return df
