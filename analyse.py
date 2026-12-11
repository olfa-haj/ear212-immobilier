"""Calcul du prix au m² et top 10 des communes les plus chères."""

import pandas as pd


def calculer_prix_m2(df):
    """Calcule le prix au m² et filtre les valeurs aberrantes."""
    df = df.copy()
    df["prix_m2"] = df["valeur_fonciere"] / df["surface_reelle_bati"]

    # Écarter les surfaces hors 9-500 m² et prix au m² hors 1 000-30 000 €
    masque = df["surface_reelle_bati"].between(9, 500) & df["prix_m2"].between(
        1000, 30000
    )
    df = df[masque].copy()
    return df


def top_10_communes(df):
    """Calcule le prix médian au m² par commune et retourne le top 10."""
    stats = (
        df.groupby(["code_commune", "nom_commune"], as_index=False)
        .agg(prix_median_m2=("prix_m2", "median"), nb_ventes=("prix_m2", "count"))
    )

    # Au moins 10 ventes
    stats = stats[stats["nb_ventes"] >= 10]

    # Classement
    stats = stats.sort_values("prix_median_m2", ascending=False)
    stats["rang"] = range(1, len(stats) + 1)
    stats["prix_median_m2"] = stats["prix_median_m2"].round(0).astype(int)
    stats = stats[["rang", "nom_commune", "prix_median_m2", "nb_ventes"]]

    return stats.head(10)
