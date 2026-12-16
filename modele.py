"""Modèle linéaire de prix immobilier et évaluation sans fuite de données."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split

SEUIL_VENTES = 10
FEATURES = ["log_surface", "maison", "log_prix_median_m2"]


def preparer_donnees(df):
    """Sépare les ventes puis ajoute les médianes apprises sur l'entraînement.

    Les groupes commune/type de bien avec moins de 10 ventes d'entraînement
    sont exclus des deux jeux, ainsi que les communes sans médiane fiable.
    Retourne les DataFrames d'entraînement et de test, chacun avec
    ``prix_median_m2``.
    """
    train, test = train_test_split(df.copy(), test_size=0.2, random_state=42)
    medianes = (
        train.groupby(["code_commune", "type_local"])["prix_m2"]
        .agg(prix_median_m2="median", nb_ventes="count")
        .reset_index()
    )
    medianes = medianes[medianes["nb_ventes"] >= SEUIL_VENTES]
    cles = ["code_commune", "type_local"]

    def ajouter_mediane(jeu):
        jeu = jeu.merge(medianes[cles + ["prix_median_m2"]], on=cles, how="inner")
        return jeu

    return ajouter_mediane(train), ajouter_mediane(test)


def _construire_features(df):
    """Construit les trois variables explicatives logarithmiques ou binaires."""
    return pd.DataFrame(
        {
            "log_surface": np.log(df["surface_reelle_bati"].astype(float)),
            "maison": (df["type_local"] == "Maison").astype(int),
            "log_prix_median_m2": np.log(df["prix_median_m2"].astype(float)),
        },
        index=df.index,
    )[FEATURES]


def entrainer(train):
    """Ajuste une régression linéaire sur le logarithme du prix de vente."""
    modele = LinearRegression()
    modele.fit(_construire_features(train), np.log(train["valeur_fonciere"].astype(float)))
    return modele


def exporter_parametres(modele, erreur_mediane_test):
    """Prépare les coefficients et l'erreur du test pour la page web."""
    return {
        "coefficients": {
            "constante": float(modele.intercept_),
            **{
                nom: float(coefficient)
                for nom, coefficient in zip(FEATURES, modele.coef_)
            },
        },
        "erreur_mediane_test_pct": float(erreur_mediane_test),
    }


def evaluer(modele, train, test):
    """Compare la médiane au m² à la régression, en entraînement et en test.

    Retourne un DataFrame avec la méthode, le jeu évalué, l'erreur absolue
    moyenne en euros et l'erreur médiane absolue en pourcentage.
    """
    lignes = []
    for nom_jeu, jeu in (("Entraînement", train), ("Test", test)):
        reel = jeu["valeur_fonciere"].to_numpy(dtype=float)
        predictions = {
            "Méthode simple": (
                jeu["prix_median_m2"] * jeu["surface_reelle_bati"]
            ).to_numpy(dtype=float),
            "Modèle": np.exp(modele.predict(_construire_features(jeu))),
        }
        for methode, predit in predictions.items():
            lignes.append(
                {
                    "Méthode": methode,
                    "Jeu": nom_jeu,
                    "Erreur absolue moyenne (€)": float(np.mean(np.abs(reel - predit))),
                    "Erreur médiane (%)": float(
                        np.median(np.abs(reel - predit) / reel) * 100
                    ),
                }
            )
    return pd.DataFrame(lignes)
