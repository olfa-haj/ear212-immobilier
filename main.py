"""Point d'entrée : télécharge, nettoie, calcule et affiche le top 10."""

from donnees import telecharger, charger_et_nettoyer
from analyse import calculer_prix_m2, top_10_communes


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


if __name__ == "__main__":
    main()
