"""Point d'entrée : télécharge, nettoie, calcule et affiche le top 10."""

import json
import webbrowser

from analyse import calculer_prix_m2, top_10_communes
from carte import (
    generer_page,
    stats_par_commune,
    telecharger_contours,
    traiter_contours,
)
from donnees import DATA_DIR, charger_et_nettoyer, rattacher_communes_fusionnees, telecharger
from modele import FEATURES, entrainer, evaluer, exporter_parametres, preparer_donnees


def main():
    print("=== 1. Téléchargement des fichiers DVF ===")
    telecharger()

    print("\n=== 2. Chargement et nettoyage ===")
    df = charger_et_nettoyer()
    print(f"  → {len(df)} ventes de logements conservées")
    df = rattacher_communes_fusionnees(df)

    print("\n=== 3. Calcul du prix au m² ===")
    df = calculer_prix_m2(df)
    print(f"  → {len(df)} ventes après filtre des valeurs aberrantes")

    print("\n=== 4. Top 10 des communes les plus chères d'Île-de-France ===")
    top = top_10_communes(df)
    print(top.to_string(index=False))

    print("\n=== 5. Préparation des données cartographiques ===")
    telecharger_contours()

    with open(DATA_DIR / "communes_idf.geojson", encoding="utf-8") as f:
        geojson = json.load(f)
    geojson = traiter_contours(geojson)
    nb_communes = len(geojson["features"])
    print(f"  → {nb_communes} communes dans les contours")

    # Tous les codes communes des contours
    codes_contours = {f["properties"]["code"] for f in geojson["features"]}

    stats = stats_par_commune(df)
    for type_bien in ["Appartement", "Maison"]:
        st = stats[stats["type_local"] == type_bien]
        codes_avec_prix = set(st.loc[st["prix_median_m2"].notna(), "code_commune"])
        codes_insuffisant = set(st.loc[st["prix_median_m2"].isna(), "code_commune"])
        codes_sans_vente = codes_contours - codes_avec_prix - codes_insuffisant
        print(f"  → {type_bien} : {len(codes_avec_prix)} communes (≥10 ventes), "
              f"{len(codes_insuffisant)} communes (1-9 ventes), "
              f"{len(codes_sans_vente)} communes (aucune vente)")

    # Communes présentes dans les ventes mais absentes des contours
    codes_ventes = set(stats["code_commune"])
    codes_absents = sorted(codes_ventes - codes_contours)
    if codes_absents:
        pluriel = "s" if len(codes_absents) > 1 else ""
        print(f"  → {len(codes_absents)} code{pluriel} commune "
              f"sans contour : {', '.join(codes_absents)}")
    else:
        print("  → Aucun code commune absent des contours")

    print("\n=== 6. Génération de la carte interactive ===")
    train, test = preparer_donnees(df)
    modele = entrainer(train)
    erreurs = evaluer(modele, train, test)
    erreur_test = erreurs.loc[
        (erreurs["Méthode"] == "Modèle") & (erreurs["Jeu"] == "Test"),
        "Erreur médiane (%)",
    ].iloc[0]
    parametres_modele = exporter_parametres(modele, erreur_test)
    chemin_page = generer_page(geojson, stats, parametres_modele)
    taille_ko = chemin_page.stat().st_size / 1024
    print(f"  → Page générée : {chemin_page} "
          f"({format(taille_ko, ',.0f').replace(',', ' ')} Ko)")
    webbrowser.open(chemin_page.resolve().as_uri())

    print("\n=== 7. Modèle de prix ===")
    print(f"  → {len(train)} ventes d'entraînement, {len(test)} ventes de test")
    print("  Coefficients :")
    for feature, coefficient in zip(FEATURES, modele.coef_):
        print(f"    {feature} : {coefficient:.4f}")
    print(f"    constante : {modele.intercept_:.4f}")
    print("\n  Erreurs de prédiction :")
    print(evaluer(modele, train, test).to_string(index=False, formatters={
        "Erreur absolue moyenne (€)": lambda valeur: f"{valeur:,.0f} €".replace(",", " "),
        "Erreur médiane (%)": lambda valeur: f"{valeur:.1f} %",
    }))


if __name__ == "__main__":
    main()
