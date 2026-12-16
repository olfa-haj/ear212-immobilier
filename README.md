# Où acheter avec mon budget en Île-de-France ?

Projet IA du cours EAR212 : Olfa Hajlaoui, décembre 2026

- 🗺️ **Application en ligne** : https://olfa-haj.github.io/ear212-immobilier/
- 📓 **Journal d'utilisation de l'IA** : [NOTES_IA.md](NOTES_IA.md)

## Objectif

Quand on veut acheter un logement en Île-de-France, la première question est souvent « avec mon budget, où est-ce possible ? ». Ce projet y répond à partir des ventes réelles de 2024.

L'utilisateur indique son budget, la surface voulue et le type de bien (appartement ou maison). Une carte des 1 285 communes d'Île-de-France (dont les 20 arrondissements de Paris) lui montre :
- en **vert**, les communes où son budget suffit
- en **rouge**, celles où il ne suffit pas
- en **gris**, celles où il y a trop peu de ventes pour conclure

En cliquant sur une commune, il voit son prix médian au m², une estimation du prix du bien et une fourchette de prix.

Le programme affiche aussi le top 10 des communes les plus chères (Paris 6e et 7e en tête) et entraîne un premier modèle de machine learning pour estimer le prix d'un bien.

## Installation

Prérequis : Python 3.12 ou plus récent (projet testé avec Python 3.15) et une connexion internet.

```bash
git clone https://github.com/olfa-haj/ear212-immobilier.git
cd ear212-immobilier
python3 -m venv .venv
source .venv/bin/activate        # sous Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

## Lancement

```bash
python main.py
```

Au premier lancement, le programme télécharge dans le dossier `data/` les ventes 2024 des 8 départements (data.gouv.fr) et les contours des communes (geo.api.gouv.fr). Cela prend quelques minutes. Les lancements suivants réutilisent ces fichiers.

Le programme affiche ensuite dans le terminal le nombre de ventes conservées, le top 10 des communes les plus chères, le nombre de communes avec des données et les résultats du modèle (coefficients et erreurs). Enfin, il génère la page `docs/index.html` et l'ouvre dans le navigateur.

Ouverte depuis l'ordinateur, la page n'a pas de fond de carte (voir « Choix et limites ») ; la version en ligne en a un.

## Architecture

Les étapes s'enchaînent ainsi : `donnees.py` → `analyse.py` → `carte.py` et `modele.py` → page web.

| Fichier | Rôle |
|---|---|
| `main.py` | Point d'entrée : lance toutes les étapes dans l'ordre |
| `donnees.py` | Télécharge, charge et nettoie les ventes DVF 2024 ; rattache les communes fusionnées |
| `analyse.py` | Calcule le prix au m², écarte les valeurs aberrantes et calcule le top 10 |
| `carte.py` | Télécharge et prépare les contours des communes, calcule les statistiques par commune et génère la page web |
| `modele.py` | Sépare les données, entraîne la régression linéaire, l'évalue et exporte ses coefficients |
| `docs/index.html` | Page web générée (carte Leaflet), publiée avec GitHub Pages |
| `tests/` | Tests pytest : `test_donnees_analyse.py`, `test_carte.py`, `test_modele.py`, `test_main.py` |
| `requirements.txt` | Bibliothèques à installer |
| `pytest.ini`, `.coveragerc` | Réglages de pytest et de la mesure de couverture |
| `NOTES_IA.md` | Journal d'utilisation de l'IA, étape par étape |
| `captures/` | Captures d'écran de ce README |
| `data/` | Données téléchargées (non envoyées sur GitHub) |

## Tests

```bash
pytest
pytest --cov
```

30 tests, sur de petites données inventées : ils ne téléchargent rien et ne lisent pas les vrais fichiers. Couverture de 95 % sur tout le code (analyse.py 100 %, modele.py 100 %, carte.py 98 %, main.py 95 %, donnees.py 87 %).

## Choix et limites

### Les données
- **Source** : ventes DVF 2024 (data.gouv.fr) des 8 départements d'Île-de-France.
- Je garde uniquement les ventes (« Vente ») d'appartements et de maisons. Les ventes de logements neufs sur plan (VEFA) sont exclues.
- Une vente (`id_mutation`) peut occuper plusieurs lignes. Je ne garde que les ventes d'un seul logement, avec éventuellement des dépendances ou des parcelles de jardin : on ne peut pas répartir le prix global d'une vente de plusieurs logements, ou d'un logement avec un local commercial.
- **Prix au m²** = valeur foncière / surface bâtie. J'écarte les logements de moins de 9 m² ou de plus de 500 m², ainsi que les prix inférieurs à 1 000 €/m² ou supérieurs à 30 000 €/m² : ce sont le plus souvent des erreurs de saisie.
- J'utilise le prix médian plutôt que la moyenne, pour qu'une vente exceptionnelle ne fausse pas le résultat, et seulement à partir de 10 ventes par commune et par type de bien.
- **Pierrefitte-sur-Seine** a fusionné avec Saint-Denis le 1er janvier 2025 : ses ventes 2024 sont rattachées à Saint-Denis, pour correspondre aux contours actuels.
- Résultat : environ 109 000 ventes conservées ; Paris 6e (14 350 €/m²) et Paris 7e (13 611 €/m²) arrivent en tête du top 10.

### La carte
- **Une page web autonome** générée par Python, avec les données intégrées et la carte Leaflet. Elle s'ouvre sans serveur et se publie gratuitement avec GitHub Pages. C'est pourquoi `docs/index.html` (2 Mo) est volontairement envoyé sur GitHub, même si la code review proposait de l'exclure.
- **Leaflet** est une bibliothèque JavaScript, chargée depuis internet à l'ouverture de la page : elle n'est donc pas dans `requirements.txt`, et la page a besoin d'une connexion pour afficher la carte. Au départ, j'avais prévu folium (une bibliothèque Python qui produit des cartes Leaflet), mais je l'ai retiré. En effet, écrire la page directement avec Leaflet permettait de recolorier la carte en direct quand l'utilisateur change son budget.
- **Le fond de carte** : les serveurs d'OpenStreetMap exigent un en-tête « Referer » que le navigateur n'envoie pas pour une page ouverte depuis un fichier local. La page n'affiche donc pas de fond de carte en local, mais affiche celui d'OpenStreetMap en ligne. J'ai écarté CARTO, qui exige une clé d'API.
- **Les couleurs** utilisent la méthode simple : le prix médian au m² × la surface, comparé au budget.

### Le modèle (étape 3)
- Une **régression linéaire** (scikit-learn) qui prédit le logarithme du prix à partir de trois features : log(surface), maison (1 ou 0) et log(prix médian au m² de la commune).
- **80 % des ventes pour l'entraînement, 20 % pour le test.** Les prix médians des communes sont calculés uniquement sur l'entraînement, pour que le test reste honnête.
- **Résultats sur le test** : erreur médiane de 15,0 % (méthode simple : 15,3 %) et erreur moyenne de 79 837 € (méthode simple : 77 918 €). Le modèle fait presque jeu égal avec la méthode simple, qui est déjà une bonne référence. Les erreurs sont presque identiques sur l'entraînement, il n'y a pas de surapprentissage.
- **Ce qu'il a appris** : le coefficient de la surface vaut 0,89, moins que 1. Doubler la surface multiplie donc le prix par 1,85 : les petites surfaces coûtent plus cher au m². Dans une commune à 5 000 €/m², il estime un 25 m² 6 % plus cher que la méthode simple, et un 100 m² 9 % moins cher.
- Sur la page, je l'utilise surtout pour donner une fourchette (± 15 %, « environ une vente sur deux ») plutôt qu'un chiffre unique.

### Limites
- Les estimations sont indicatives : elles ignorent le nombre de pièces, l'étage, l'état du logement, sa performance énergétique et sa position exacte dans la commune. D'où une erreur typique d'environ 15 %.
- Seules les ventes de 2024 sont utilisées, alors que les prix évoluent.
- Beaucoup de communes rurales sont grises faute de ventes suffisantes, surtout pour les appartements : 411 communes sur 1 285 ont un prix fiable pour les appartements, contre 686 pour les maisons.
- Pour une maison, la valeur foncière inclut le terrain, alors que le prix au m² ne compte que la surface bâtie.
- Les contours sont ceux d'aujourd'hui et les ventes celles de 2024 : seule la fusion de Pierrefitte et Saint-Denis est traitée.
- La version locale de la page n'a pas de fond de carte.

## Utilisation de l'IA

**Modèles utilisés**
- **Claude** (claude.ai) : planification, explications pas à pas (je débutais avec Git, VS Code et le terminal), relecture et vérification indépendante (il a relancé les tests sur une copie du projet), aide à la rédaction de mon journal et de ce README.
- **DeepSeek V4 Flash** (agent de VS Code, via OpenRouter) : modèle par défaut pour écrire et exécuter le code des étapes 1 et 2.
- **GPT-6 Luna** (via OpenRouter) : quand DeepSeek bloquait (tests de la carte), pour la code review, puis pour l'étape 3.

Ma méthode, celle du cours : décrire l'objectif et le résultat attendu ; laisser l'agent écrire et exécuter le code ; faire écrire les tests et mesurer la couverture ; faire relire le code par un autre modèle ; faire corriger chaque problème avec un test ; juger moi-même le résultat. Je lisais chaque commande avant de l'autoriser.

**Ce qui a marché**
- Des demandes précises, avec l'objectif, les règles et le résultat attendu.
- Découper les grosses demandes en petites étapes.
- Contrôler les résultats : Paris 6e et 7e en tête, comparaison du modèle avec la méthode simple.

**Ce qu'il a fallu corriger**
- La configuration : DeepSeek n'apparaissait pas dans VS Code, réglé par défaut sur Copilot ; il fallait passer par l'icône ✧ (mode « Local »).
- DeepSeek s'est bloqué deux fois en boucle sur des demandes trop longues : je les ai découpées, puis je suis passée à GPT-6 Luna.
- Des erreurs trouvées à la relecture : des chemins qui dépendaient du dossier d'où l'on lance le programme, un téléchargement interrompu non géré, des logements comptés après le filtrage, des maisons avec jardin écartées par erreur, une couverture de 95 % trompeuse (57 % en réalité, car carte.py n'était pas testé) et des données non échappées dans la page.
- Des chiffres à vérifier : un compteur de communes faux (1 231 au lieu de 687) et une commune fusionnée (Pierrefitte).
- Le fond de carte bloqué par OpenStreetMap en local.
- J'ai aussi refusé des propositions de l'agent : ne plus envoyer la page sur GitHub, lire tout le code de Leaflet, lire toutes les données dans la conversation.

Le détail, étape par étape, est dans [NOTES_IA.md](NOTES_IA.md).

## Captures d'écran

**La carte en ligne** (300 000 €, 50 m², appartement)

![Carte des communes accessibles avec 300 000 € pour un appartement de 50 m²](captures/carte-en-ligne.png)

**L'infobulle d'une commune**, avec la méthode simple, le modèle et la fourchette

![Infobulle d'Ivry-sur-Seine](captures/infobulle.png)

**Le terminal** : top 10 et résultats du modèle

![Sortie de python main.py dans le terminal](captures/terminal.png)