"""Préparation des données cartographiques pour la carte des prix."""

import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd
import requests

DOSSIER_PROJET = Path(__file__).resolve().parent
DATA_DIR = DOSSIER_PROJET / "data"

URL_CONTOURS = (
    "https://geo.api.gouv.fr/communes"
    "?codeRegion=11"
    "&type=arrondissement-municipal,commune-actuelle"
    "&format=geojson"
    "&geometry=contour"
)


def telecharger_contours():
    """Télécharge les contours des communes d'Île-de-France une seule fois.

    Écriture atomique : fichier temporaire puis renommage.
    """
    chemin = DATA_DIR / "communes_idf.geojson"
    if chemin.exists():
        print("  Contours déjà présents")
        return

    print("  Téléchargement des contours…", end=" ", flush=True)
    reponse = requests.get(URL_CONTOURS, stream=True, timeout=120)
    reponse.raise_for_status()

    with tempfile.NamedTemporaryFile(dir=DATA_DIR, delete=False, suffix=".tmp") as tmp:
        for bloc in reponse.iter_content(8192):
            tmp.write(bloc)
        tmp_path = Path(tmp.name)
    shutil.move(str(tmp_path), str(chemin))
    print("✓")


def _arrondir_coords(coords, precision=4):
    """Arrondit récursivement les coordonnées d'une géométrie GeoJSON."""
    if isinstance(coords, list):
        if coords and isinstance(coords[0], (int, float)):
            return [round(c, precision) for c in coords]
        return [_arrondir_coords(c, precision) for c in coords]
    return coords


def traiter_contours(geojson):
    """Retire Paris commune (75056) et arrondit les coordonnées à 4 décimales.

    Paramètres
    ----------
    geojson : dict
        Dictionnaire GeoJSON (FeatureCollection) des contours.

    Retour
    ------
    dict
        GeoJSON modifié.
    """
    features = []
    for feature in geojson["features"]:
        code = feature["properties"]["code"]
        # Garder les arrondissements parisiens, retirer Paris commune
        if code == "75056":
            continue
        # Arrondir les coordonnées
        feature["geometry"]["coordinates"] = _arrondir_coords(
            feature["geometry"]["coordinates"]
        )
        features.append(feature)

    geojson["features"] = features
    return geojson


def stats_par_commune(df):
    """Calcule le prix médian au m² et le nombre de ventes par commune et type.

    En dessous de 10 ventes, le prix médian est laissé vide (None).

    Paramètres
    ----------
    df : DataFrame
        Ventes nettoyées avec la colonne ``prix_m2``.

    Retour
    ------
    DataFrame
        Colonnes : code_commune, nom_commune, type_local,
        prix_median_m2, nb_ventes.
    """
    stats = (
        df.groupby(["code_commune", "nom_commune", "type_local"], as_index=False)
        .agg(prix_median_m2=("prix_m2", "median"), nb_ventes=("prix_m2", "count"))
    )

    # En dessous de 10 ventes, le prix médian est laissé vide
    stats.loc[stats["nb_ventes"] < 10, "prix_median_m2"] = None

    return stats
