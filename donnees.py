"""Téléchargement, chargement et nettoyage des données DVF 2024."""

import shutil
import tempfile

import pandas as pd
import requests
from pathlib import Path

# --- Configuration -----------------------------------------------------------
DOSSIER_PROJET = Path(__file__).resolve().parent
DATA_DIR = DOSSIER_PROJET / "data"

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

# Communes absorbées par une fusion : {ancien code: (nouveau code, nouveau nom)}
FUSIONS_COMMUNES = {"93059": ("93066", "Saint-Denis")}


# --- Téléchargement atomique -------------------------------------------------
def telecharger():
    """Télécharge les 8 fichiers DVF 2024 dans data/ (écriture atomique)."""
    DATA_DIR.mkdir(exist_ok=True)
    for dep in DEPARTEMENTS:
        chemin = DATA_DIR / f"{dep}.csv.gz"
        if chemin.exists():
            print(f"  {dep} → déjà présent")
            continue
        print(f"  Téléchargement {dep}…", end=" ", flush=True)
        reponse = requests.get(URL.format(dep=dep), stream=True, timeout=120)
        reponse.raise_for_status()
        # Écrire d'abord dans un fichier temporaire, puis renommer
        with tempfile.NamedTemporaryFile(dir=DATA_DIR, delete=False, suffix=".tmp") as tmp:
            for bloc in reponse.iter_content(8192):
                tmp.write(bloc)
            tmp_path = Path(tmp.name)
        shutil.move(str(tmp_path), str(chemin))
        print("✓")


# --- Vérification des identifiants -------------------------------------------
def _verifier_id_mutation(df):
    """Vérifie si un même id_mutation apparaît dans plusieurs départements."""
    ids_par_dep = df.groupby("id_mutation")["code_departement"].nunique()
    doublons = (ids_par_dep > 1).sum()
    if doublons > 0:
        print(
            f"  Info : {doublons} id_mutation partagés entre départements"
            " → clé composite utilisée"
        )
    return doublons


# --- Nettoyage (logique métier) ----------------------------------------------
def nettoyer_df(df):
    """Nettoie un DataFrame DVF brut : filtrage, comptage des logements, etc.

    Paramètres
    ----------
    df : DataFrame
        Doit contenir les colonnes id_mutation, code_departement, nature_mutation,
        valeur_fonciere, type_local, surface_reelle_bati.

    Retour
    ------
    DataFrame nettoyé avec les lignes de logements valides.
    """
    # 1. Supprimer les doublons exacts
    df = df.drop_duplicates()

    # 2. Vérifier les id_mutation partagés entre départements
    _verifier_id_mutation(df)

    # 3. Identifiant unique de mutation (département + id)
    df["id_unique"] = df["code_departement"] + "_" + df["id_mutation"].astype(str)

    # 4. Ne garder que les ventes
    df = df[df["nature_mutation"] == "Vente"].copy()

    # 5. Compter les types de locaux par mutation (AVANT le filtre surface/prix)
    df["est_logement"] = df["type_local"].isin(["Appartement", "Maison"])
    # Un local compté comme "autre" doit avoir un type_local renseigné
    # et ne pas être Appartement, Maison ou Dépendance (ex. parcelle de terrain
    # sans type_local n'est pas un local indésirable).
    df["est_autre"] = df["type_local"].notna() & ~df["type_local"].isin(
        ["Appartement", "Maison", "Dépendance"]
    )

    nb_logements = df.groupby("id_unique")["est_logement"].transform("sum")
    nb_autres = df.groupby("id_unique")["est_autre"].transform("sum")

    # 6. Garder les mutations avec exactement 1 logement et aucun autre local
    df = df[(nb_logements == 1) & (nb_autres == 0)]

    # 7. Ne garder que la ligne du logement (pas les dépendances)
    df = df[df["type_local"].isin(["Appartement", "Maison"])].copy()

    # 8. Appliquer les filtres de prix et surface
    df = df[(df["valeur_fonciere"] > 0) & (df["surface_reelle_bati"] > 0)]

    return df


def rattacher_communes_fusionnees(df, fusions=None):
    """Rattache les ventes des communes fusionnées à leur commune d'accueil.

    Pierrefitte-sur-Seine (93059) a fusionné avec Saint-Denis (93066) le
    1er janvier 2025 : ses ventes 2024 doivent être comptées avec celles de
    Saint-Denis, sinon elles forment une commune sans contour sur la carte.

    Paramètres
    ----------
    df : DataFrame
        Ventes nettoyées, avec les colonnes code_commune et nom_commune.
    fusions : dict, optional
        ``{ancien_code: (nouveau_code, nouveau_nom)}``. Par défaut
        :data:`FUSIONS_COMMUNES`.

    Retour
    ------
    DataFrame
        Copie du DataFrame avec les codes et noms remplacés.
    """
    fusions = FUSIONS_COMMUNES if fusions is None else fusions
    df = df.copy()
    for ancien, (nouveau, nom) in fusions.items():
        lignes = df["code_commune"] == ancien
        if not lignes.any():
            continue
        nb = int(lignes.sum())
        df.loc[lignes, "code_commune"] = nouveau
        df.loc[lignes, "nom_commune"] = nom
        print(f"  → {nb} ventes {ancien} rattachées à {nouveau} ({nom})")
    return df


# --- Chargement et nettoyage -------------------------------------------------
def charger_et_nettoyer():
    """Charge les fichiers, filtre et nettoie les ventes de logements."""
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
        df["code_departement"] = dep
        cadres.append(df)
    df = pd.concat(cadres, ignore_index=True)

    return nettoyer_df(df)
