"""Tests unitaires du modèle avec ventes synthétiques."""

import numpy as np
import pandas as pd

from modele import entrainer, evaluer, exporter_parametres, preparer_donnees


def _ventes(nb=50):
    """Construit deux groupes au-dessus du seuil de fiabilité."""
    return pd.DataFrame(
        {
            "code_commune": ["A"] * nb,
            "type_local": ["Maison" if i % 2 else "Appartement" for i in range(nb)],
            "surface_reelle_bati": [50 + i for i in range(nb)],
            "valeur_fonciere": [200_000 + i * 1_000 for i in range(nb)],
            "prix_m2": [4_000 + i * 10 for i in range(nb)],
        }
    )


def test_preparer_donnees_separe_80_20_et_mediane_train_seulement():
    """Le test contient 20 % des ventes et ne participe pas aux médianes."""
    ventes = _ventes(50)
    train, test = preparer_donnees(ventes)

    assert len(train) == 40
    assert len(test) == 10
    assert len(train) + len(test) == len(ventes)
    for type_bien in ("Appartement", "Maison"):
        prix_train = train.loc[train["type_local"] == type_bien, "prix_m2"]
        mediane = train.loc[train["type_local"] == type_bien, "prix_median_m2"]
        assert mediane.nunique() == 1
        assert mediane.iloc[0] == prix_train.median()


def test_preparer_donnees_ecarte_groupe_sous_le_seuil():
    """Une commune/type avec moins de 10 ventes train est exclue des deux jeux."""
    ventes = _ventes(50)
    ventes.loc[ventes.index[-1], "code_commune"] = "B"
    train, test = preparer_donnees(ventes)

    assert "B" not in set(train["code_commune"])
    assert "B" not in set(test["code_commune"])


def test_predictions_et_erreurs():
    """Les prédictions ont la bonne taille et les métriques sont calculées."""
    train, test = preparer_donnees(_ventes(50))
    modele = entrainer(train)
    assert modele.predict(
        pd.DataFrame(
            {
                "log_surface": np.log(test["surface_reelle_bati"].astype(float)),
                "maison": (test["type_local"] == "Maison").astype(int),
                "log_prix_median_m2": np.log(test["prix_median_m2"].astype(float)),
            }
        )
    ).shape == (len(test),)

    parametres = exporter_parametres(modele, 15.0)
    coef = parametres["coefficients"]
    index = test.index[0]
    prix_modele = np.exp(
        coef["constante"]
        + coef["log_surface"] * np.log(test.loc[index, "surface_reelle_bati"])
        + coef["maison"] * (test.loc[index, "type_local"] == "Maison")
        + coef["log_prix_median_m2"] * np.log(test.loc[index, "prix_median_m2"])
    )
    prix_sklearn = np.exp(modele.predict(
        pd.DataFrame({
            "log_surface": [np.log(test.loc[index, "surface_reelle_bati"])],
            "maison": [int(test.loc[index, "type_local"] == "Maison")],
            "log_prix_median_m2": [np.log(test.loc[index, "prix_median_m2"])],
        })
    )[0])
    assert np.isclose(prix_modele, prix_sklearn)
    assert parametres["erreur_mediane_test_pct"] == 15.0

    erreurs = evaluer(modele, train, test)
    assert len(erreurs) == 4
    assert set(erreurs["Méthode"]) == {"Méthode simple", "Modèle"}
    assert set(erreurs["Jeu"]) == {"Entraînement", "Test"}
    ligne_simple = erreurs[
        (erreurs["Méthode"] == "Méthode simple") & (erreurs["Jeu"] == "Test")
    ].iloc[0]
    attendu = np.median(
        np.abs(
            test["valeur_fonciere"]
            - test["prix_median_m2"] * test["surface_reelle_bati"]
        )
        / test["valeur_fonciere"]
        * 100
    )
    assert ligne_simple["Erreur médiane (%)"] == attendu
    assert ligne_simple["Erreur absolue moyenne (€)"] >= 0
