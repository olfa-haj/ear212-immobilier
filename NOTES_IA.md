# Journal d'utilisation de l'IA

- Planification et accompagnement : Claude (claude.ai)
- Agent de code dans VS Code : DeepSeek V4 Flash (via OpenRouter)
- Code review : GPT-6 Luna

## Étape 0 : mise en place
- Ce qui a marché : création du dépôt GitHub et publication depuis VS Code (bouton « Publish to GitHub »).
- Ce qu'il a fallu corriger : le dossier était en « Restricted Mode » (il a fallu lui faire confiance) ; la connexion à GitHub a échoué une première fois (erreur 127.0.0.1), il a suffi de relancer la publication.

## Étape 0 bis : configuration de l'agent (11 décembre)
- Ce qui a marché : j'ai configuré l'agent de VS Code avec le fichier JSON et la clé OpenRouter envoyés par mon enseignant. Le groupe OpenRouter est apparu avec 4 modèles (DeepSeek V4 Flash, GPT-6 Luna, Qwen 3.7 Flash, Claude Haiku 4.5). Pour vérifier, j'ai demandé à DeepSeek la version de Python : il a répondu « Python 3.15.2 » sans erreur, donc la clé fonctionne.
- Ce qu'il a fallu corriger : le chat utilisait par défaut « Copilot Fusion », un modèle de GitHub, et DeepSeek n'apparaissait pas dans la liste. Avec l'aide de Claude, j'ai compris qu'une mise à jour récente de VS Code met le mode Copilot par défaut : il faut cliquer sur l'icône ✧ (mode « Local ») pour voir les modèles OpenRouter. Désormais, avant chaque nouvelle conversation, je vérifie que DeepSeek V4 Flash est bien sélectionné. Autres petits blocages : VS Code s'est rouvert sans mon dossier après une mise à jour (il a suffi de le rouvrir depuis « Recent »), et la roue dentée pour ajouter la clé n'apparaît qu'en passant la souris sur la ligne OpenRouter.

## Étape 1 : top 10 des communes les plus chères (11 décembre)
- Ce qui a marché : j'ai donné à DeepSeek V4 Flash une demande détaillée (objectif, données, règles de nettoyage, organisation en fichiers, résultat attendu). L'agent a créé donnees.py, analyse.py et main.py, téléchargé les 8 fichiers DVF 2024 et lancé le programme. Le résultat est cohérent : Paris 6e (14 382 €/m²) et Paris 7e (13 680 €/m²) sont en tête, comme attendu, et le top 10 est entièrement parisien.
- Ce qu'il a fallu corriger : la commande « python » n'existait pas dans le terminal de l'agent (erreur « python: command not found ») ; l'agent l'a vu et s'est corrigé seul en utilisant .venv/bin/python. J'ai lu chaque commande avant de l'autoriser.
- Mes choix : prix médian plutôt que moyenne, une vente = un seul logement (les achats groupés sont écartés), bornes contre les valeurs aberrantes (9 à 500 m², 1 000 à 30 000 €/m²), au moins 10 ventes par commune.

## Étape 1 (suite) : relecture, corrections et tests (11 décembre)
- Relecture : Claude a relu le code de l'agent et trouvé 4 problèmes. Le dossier data/ dépendait de l'endroit d'où l'on lance le programme ; un téléchargement interrompu laissait un fichier abîmé ; les logements d'une vente étaient comptés après le filtrage (une vente de 2 appartements pouvait passer pour 1, et les ventes avec un local commercial étaient gardées) ; enfin, il fallait vérifier qu'un même id_mutation ne pouvait pas apparaître dans deux départements.
- Ce qui a marché : j'ai demandé à DeepSeek de corriger ces points puis d'écrire les tests. Il a créé 15 tests pytest sur de petites données inventées (sans internet) et un fichier pytest.ini. Couverture : 95 % au total (analyse.py 100 %, donnees.py 84 %).
- Résultat : le top 10 reste cohérent. Les prix ont un peu baissé après correction (Paris 6e : 14 382 → 14 350 €/m² ; Paris 7e : 13 680 → 13 611 €/m²), ce qui montre que des ventes mal comptées ont été écartées.
- Vérification : Claude a relancé les tests sur une copie du projet (tous passent, 95 % confirmé) et a trouvé un nouveau problème créé par la correction : une maison vendue avec un jardin sur une deuxième parcelle (ligne sans type de bien) était écartée. DeepSeek l'a corrigé et a ajouté un test : 16 tests passent, la couverture reste à 95 %, et 6 671 ventes ont été réintégrées (109 171 au lieu de 102 500). Le top 10 ne change pas.

## Étape 2, partie 1 : données de la carte (13 décembre)
- Ce qu'il a fallu corriger : ma première demande pour l'étape 2 était trop longue (données, page web et tests en même temps). DeepSeek a tourné en rond dans sa réflexion (« let me write the complete code now » répété) et s'est arrêté sans écrire de code. J'ai découpé le travail en 3 demandes plus petites, et la première a fonctionné du premier coup.
- Ce qui a marché : carte.py télécharge les contours des communes (1 285, avec les 20 arrondissements de Paris à la place de Paris entier) et calcule le prix médian au m² par commune et par type de bien.
- Vérification : le chiffre « 1 231 communes avec des données pour Maison » m'a paru trop élevé. En le faisant vérifier, l'agent a reconnu qu'il comptait aussi les communes de moins de 10 ventes. Vrais chiffres : Appartement, 412 communes avec un prix fiable (317 avec 1 à 9 ventes, 557 sans vente) ; Maison, 687 (544 avec 1 à 9 ventes, 55 sans vente).

## Étape 2, partie 2 : la page web (13 décembre)
- Ce qui a marché : DeepSeek a créé la page docs/index.html avec Leaflet : un formulaire (budget, surface, type de bien) et une carte des 1 285 communes, en vert si le budget suffit, en rouge sinon, en gris si les données sont insuffisantes. Il a testé lui-même le formulaire dans le navigateur intégré (budget vide, nul ou négatif refusé). Par exemple, pour 300 000 € et 50 m² en appartement, 368 communes sont accessibles et Paris est en rouge.
- Ce qu'il a fallu corriger :
  - La commande « python » n'existait pas dans le terminal de l'agent : je lui ai donné la consigne d'utiliser toujours .venv/bin/python.
  - Le fond de carte OpenStreetMap affichait « Access blocked » : ses serveurs exigent un en-tête Referer, que le navigateur n'envoie pas pour une page ouverte depuis un fichier local. Un essai avec les fonds CARTO, proposé par Claude, a échoué (clé d'API exigée, ce que le cours déconseille). Solution retenue : pas de fond de carte en local, et le fond OpenStreetMap seulement quand la page est en ligne. L'agent l'a vérifié avec un petit serveur local : 6 tuiles sur 6 chargées, sans blocage.
  - Le code 93059, sans contour, était Pierrefitte-sur-Seine, qui a fusionné avec Saint-Denis (93066) le 1er janvier 2025 : ses ventes sont maintenant rattachées à Saint-Denis (3 tests ajoutés, 19 tests passent).
  - J'ai refusé deux demandes inutiles et coûteuses de l'agent : lire tout le code source de Leaflet, et lire le contenu de ma page, qui contient toutes les données des communes.

## Étape 2, partie 3 : tests de la carte (13 décembre)
- Vérification : en relançant la couverture sur tous les fichiers, Claude a montré que les 95 % annoncés étaient trompeurs, car l'outil ne mesurait que les fichiers importés par les tests. carte.py et main.py étaient à 0 %, et le total réel n'était que de 57 %.
- Ce qu'il a fallu corriger : DeepSeek s'est bloqué une deuxième fois (il répétait « let me now write all the files » sans rien écrire). J'ai changé pour GPT-6 Luna, comme le recommande le cours quand DeepSeek bloque, et il a terminé en 1 min 30.
- Ce qui a marché : GPT-6 Luna a ajouté un fichier .coveragerc pour mesurer tout le projet, des tests pour carte.py et un test de main.py avec des téléchargements simulés. Résultat : 26 tests réussis et 90 % de couverture réelle (analyse.py 100 %, carte.py 88 %, donnees.py 87 %, main.py 93 %).

## Mise en ligne (13 décembre)
- L'application est en ligne avec GitHub Pages : https://olfa-haj.github.io/ear212-immobilier/ (Settings → Pages → branche main, dossier /docs). En ligne, le fond OpenStreetMap s'affiche correctement, comme prévu.

## Code review (16 décembre)
- Relecture par un autre modèle : comme le recommande le cours, j'ai demandé à GPT-6 Luna une code review (bugs, cas limites, sécurité, consignes du rendu), en lui demandant de lister les problèmes sans rien modifier. Il en a trouvé 4.
- Points corrigés, avec des tests : (1) les données et les noms de communes insérés dans la page n'étaient pas échappés, ce qui aurait pu permettre d'injecter du code ; (2) main.py ouvrait le fichier des contours avec un chemin qui dépendait du dossier d'où l'on lance le programme (Claude avait repéré le même problème de son côté) ; (4) telecharger_contours() ne créait pas le dossier data/ s'il n'existait pas.
- Point refusé : (3) GPT-6 Luna proposait de ne plus envoyer docs/index.html sur GitHub. J'ai refusé, car c'est la page publiée sur GitHub Pages et sa taille (2 Mo) est raisonnable.
- Résultat : 27 tests réussis, couverture totale de 94 %, page régénérée.

## Étape 3, partie 1 : un premier modèle (16 décembre)
- Ce qui a marché : avec GPT-6 Luna (choisi d'emblée, car DeepSeek s'était bloqué deux fois sur des demandes en plusieurs parties), j'ai entraîné une régression linéaire qui prédit le prix d'un bien à partir de la surface, du type de bien et du prix médian au m² de la commune : 80 % des ventes pour l'entraînement (82 128) et 20 % pour le test (20 433). Les prix médians des communes sont calculés uniquement sur l'entraînement, pour que le test reste honnête. 30 tests réussis, 95 % de couverture.
- Ce qu'il a fallu corriger : l'agent a voulu utiliser un outil qui modifie la configuration de l'environnement Python ; j'ai refusé et fait installer scikit-learn avec .venv/bin/pip.
- Résultats : sur le test, le modèle fait presque jeu égal avec la méthode simple (erreur médiane de 15,0 % contre 15,3 %, mais erreur moyenne de 79 837 € contre 77 918 €). Les erreurs sont presque identiques sur l'entraînement et sur le test : pas de surapprentissage.
- Ce que le modèle a appris : le coefficient de la surface (0,89, inférieur à 1) montre que doubler la surface ne double pas le prix (×1,85) : les petites surfaces coûtent plus cher au m². Dans une commune à 5 000 €/m², il estime un 25 m² à 132 000 € (+6 % par rapport à la méthode simple) et un 100 m² à 454 000 € (−9 %). Le prix médian de la commune reste le facteur principal (coefficient 0,97, proche de 1).

## Étape 3, partie 2 : le modèle sur la page (16 décembre)
- Ce qui a marché : l'infobulle de chaque commune affiche maintenant trois informations : la méthode simple, l'estimation du modèle (calculée dans le navigateur avec les 4 coefficients exportés) et une fourchette « environ une vente sur deux » de ±15 %, tirée de l'erreur médiane mesurée sur le test. Les couleurs de la carte restent basées sur la méthode simple. Un test vérifie que la formule exportée donne le même résultat que scikit-learn.
- Vérification sur la page : à Ivry-sur-Seine (4 822 €/m²), pour 50 m², le modèle estime 236 518 € contre 241 100 € avec la méthode simple (−2 %) ; pour 25 m², il estime 127 523 € contre 120 550 € (+6 %). C'est cohérent avec ce que le modèle a appris : les petites surfaces coûtent plus cher au m².
- Mon choix : comme le modèle ne fait pas nettement mieux que la méthode simple, je l'utilise surtout pour donner une fourchette honnête plutôt qu'un chiffre unique.

## Test à blanc (16 décembre)
- J'ai cloné mon dépôt depuis GitHub dans un dossier vide (test-rendu) et suivi mon README à la lettre dans le Terminal du Mac : création de l'environnement, pip install -r requirements.txt, python main.py, puis pytest.
- Résultat : le projet se lance sans erreur. Le programme a retéléchargé les données, affiché le même top 10 (Paris 6e et 7e en tête) et les mêmes résultats du modèle, puis généré la page. Les 30 tests passent.