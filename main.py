"""Point d'entrée : télécharge, nettoie, calcule et affiche le top 10."""

import json

from analyse import calculer_prix_m2, top_10_communes
from carte import (
    stats_par_commune,
    telecharger_contours,
    traiter_contours,
)
from donnees import charger_et_nettoyer, telecharger


def main():
    print("=== 1. Téléchargement des fichiers DVF ===")
    telecharger()

    print("\n=== 2. Chargement et nettoyage ===")
    df = charger_et_nettoyer()
    print(f"  → {len(df)} ventes de logements conservées")

    print("\n=== 3. Calcul du prix au m² ===")
    df = calculer_prix_m2(df)
    print(f"  → {len(df)} ventes après filtre des valeurs aberrantes")

    print("\n=== 4. Top 10 des communes les plus chères d'Île-de-France ===")
    top = top_10_communes(df)
    print(top.to_string(index=False))

    print("\n=== 5. Préparation des données cartographiques ===")
    telecharger_contours()

    with open("data/communes_idf.geojson", encoding="utf-8") as f:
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


if __name__ == "__main__":
    main()
