"""Préparation des données cartographiques pour la carte des prix."""

import copy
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
    DATA_DIR.mkdir(parents=True, exist_ok=True)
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


def _simplifier_anneau(points, tolerance):
    """Simplifie un anneau de coordonnées (Douglas-Peucker)."""
    if len(points) < 4:
        return points

    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norme = (dx * dx + dy * dy) ** 0.5

    distance_max, indice_max = 0.0, 0
    for i in range(1, len(points) - 1):
        x0, y0 = points[i]
        if norme == 0:
            distance = ((x0 - x1) ** 2 + (y0 - y1) ** 2) ** 0.5
        else:
            distance = abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / norme
        if distance > distance_max:
            distance_max, indice_max = distance, i

    if distance_max > tolerance:
        gauche = _simplifier_anneau(points[: indice_max + 1], tolerance)
        droite = _simplifier_anneau(points[indice_max:], tolerance)
        return gauche[:-1] + droite

    return [points[0], points[-1]]


def _simplifier_geometrie(geometrie, tolerance):
    """Applique la simplification à un Polygon ou MultiPolygon."""
    def anneau(points):
        simplifie = _simplifier_anneau([tuple(p) for p in points], tolerance)
        # Un anneau valide garde au moins 4 points (fermeture comprise)
        return simplifie if len(simplifie) >= 4 else [tuple(p) for p in points]

    if geometrie["type"] == "Polygon":
        geometrie["coordinates"] = [anneau(a) for a in geometrie["coordinates"]]
    elif geometrie["type"] == "MultiPolygon":
        geometrie["coordinates"] = [
            [anneau(a) for a in polygone] for polygone in geometrie["coordinates"]
        ]
    return geometrie


def _contours_alleges(contours, tolerance=0.0002):
    """Version compacte des contours pour l'intégration dans la page.

    Seul le code commune est conservé dans les propriétés et les géométries
    sont simplifiées (tolérance en degrés, ~20 m) pour limiter le poids.
    """
    features = []
    for feature in contours["features"]:
        features.append(
            {
                "type": "Feature",
                "properties": {"code": feature["properties"]["code"]},
                "geometry": _simplifier_geometrie(
                    copy.deepcopy(feature["geometry"]), tolerance
                ),
            }
        )
    return {"type": "FeatureCollection", "features": features}


def _donnees_communes(stats):
    """Construit le dictionnaire des données à intégrer dans la page.

    Retour
    ------
    dict
        ``{code_commune: {"nom": str, "types": {type: {"p": int|None, "n": int}}}}``
        où ``p`` est le prix médian au m² et ``n`` le nombre de ventes.
    """
    communes = {}
    for row in stats.itertuples(index=False):
        code = row.code_commune
        commune = communes.setdefault(code, {"nom": row.nom_commune, "types": {}})
        prix = row.prix_median_m2
        commune["types"][row.type_local] = {
            "p": int(round(prix)) if pd.notna(prix) else None,
            "n": int(row.nb_ventes),
        }
    return communes


GABARIT_PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prix immobiliers en Île-de-France — 2024</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
       color:#1f2933;background:#f4f6f8;line-height:1.4}
  .conteneur{max-width:1150px;margin:0 auto;padding:0 16px}
  header{background:#fff;border-bottom:1px solid #dfe3e8;padding:18px 0}
  h1{margin:0;font-size:1.35rem}
  .sous-titre{margin:6px 0 0;font-size:.9rem;color:#616e7c}
  form{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end;padding:16px 0 4px}
  .champ{display:flex;flex-direction:column;flex:1 1 160px;min-width:0}
  .champ label{font-size:.82rem;color:#52606d;margin-bottom:4px;font-weight:600}
  .champ input,.champ select{width:100%;padding:9px 11px;font-size:1rem;
       border:1px solid #cbd2d9;border-radius:6px;background:#fff;color:inherit}
  .champ input:focus,.champ select:focus{outline:2px solid #3182ce;outline-offset:1px}
  .erreur{display:none;margin:8px 0 0;padding:9px 12px;border-radius:6px;
       background:#fdecea;color:#b3261e;border:1px solid #f5c2c0;font-size:.9rem}
  .erreur.visible{display:block}
  #carte{height:62vh;min-height:380px;margin-top:14px;border-radius:8px;
       border:1px solid #dfe3e8;background:#e9edf1}
  .infos{display:flex;flex-wrap:wrap;gap:8px 24px;padding:12px 0 0;font-size:.9rem}
  .legende{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;
       padding:10px 0;font-size:.88rem;color:#3e4c59}
  .legende b{font-weight:600}
  .pastille{display:inline-block;width:15px;height:15px;border-radius:3px;
       border:1px solid #ffffff;box-shadow:0 0 0 1px #cbd2d9;vertical-align:-2px;margin-right:6px}
  .source{margin:0 0 24px;font-size:.8rem;color:#7b8794}
  .leaflet-tooltip{font-size:.85rem;line-height:1.35}
  @media (max-width:600px){
    h1{font-size:1.1rem}
    form{gap:10px}
    .champ{flex:1 1 100%}
    #carte{height:55vh;min-height:320px}
  }
</style>
</head>
<body>
<header>
  <div class="conteneur">
    <h1>Prix immobiliers en Île-de-France — 2024</h1>
    <p class="sous-titre">Comparez le prix estimé d'un bien au budget de votre choix, commune par commune.</p>
  </div>
</header>

<main class="conteneur">
  <form id="recherche" novalidate>
    <div class="champ">
      <label for="budget">Budget (€)</label>
      <input id="budget" name="budget" type="number" inputmode="numeric" value="300000" min="1" step="1000">
    </div>
    <div class="champ">
      <label for="surface">Surface (m²)</label>
      <input id="surface" name="surface" type="number" inputmode="numeric" value="50" min="1" step="1">
    </div>
    <div class="champ">
      <label for="type">Type de bien</label>
      <select id="type" name="type">
        <option value="Appartement">Appartement</option>
        <option value="Maison">Maison</option>
      </select>
    </div>
  </form>

  <p class="erreur" id="erreur" role="alert"></p>

  <div id="carte"></div>

  <div class="infos">
    <span>Communes dans le budget : <strong id="nb-accessibles">–</strong></span>
    <span>Communes affichées : <strong id="nb-communes">–</strong></span>
  </div>

  <div class="legende">
    <b>Légende :</b>
    <span><span class="pastille" style="background:#2e7d32"></span>Prix estimé inférieur ou égal au budget</span>
    <span><span class="pastille" style="background:#c62828"></span>Prix estimé supérieur au budget</span>
    <span><span class="pastille" style="background:#9e9e9e"></span>Données insuffisantes (moins de 10 ventes)</span>
  </div>

  <p class="source">
    Le modèle de régression combine la surface, le type de bien et le prix médian au m²
    de la commune. La fourchette indicative utilise l'erreur médiane mesurée sur le jeu de test.
    Source : ventes DVF 2024, data.gouv.fr. Ces estimations ne remplacent pas une évaluation immobilière.
  </p>
</main>

<script>
const COMMUNES = __DONNEES__;
const CONTOURS = __CONTOURS__;
const MODELE = __MODELE__;

const formateur = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 });

function euros(valeur) {
  return formateur.format(Math.round(valeur)) + ' €';
}

const carte = L.map('carte', { scrollWheelZoom: true }).setView([48.85, 2.4], 10);

// Depuis un fichier local (file://), les serveurs de tuiles refusent la requête
// faute d'en-tête Referer : on se contente alors d'un fond gris uni.
if (location.protocol !== 'file:') {
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    referrerPolicy: 'strict-origin-when-cross-origin',
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  }).addTo(carte);
}

let choix = { budget: 300000, surface: 50, type: 'Appartement' };

function statCommune(code) {
  const commune = COMMUNES[code];
  if (!commune) return null;
  const stat = commune.types[choix.type];
  if (!stat || stat.p === null || stat.p === undefined) {
    return { nom: commune.nom, prix: null, estime: null, ventes: stat ? stat.n : 0 };
  }
  const estimeSimple = stat.p * choix.surface;
  const logPrixModele = MODELE.coefficients.constante
  + MODELE.coefficients.log_surface * Math.log(choix.surface)
  + MODELE.coefficients.maison * (choix.type === 'Maison' ? 1 : 0)
  + MODELE.coefficients.log_prix_median_m2 * Math.log(stat.p);
  const estimeModele = Math.exp(logPrixModele);
  const marge = estimeModele * MODELE.erreur_mediane_test_pct / 100;
  return {
  nom: commune.nom,
  prix: stat.p,
  estime: estimeSimple,
  estimeModele: estimeModele,
  minimum: estimeModele - marge,
  maximum: estimeModele + marge,
  ventes: stat.n
  };
}

function dansBudget(info) {
  return info !== null && info.estime !== null && info.estime <= choix.budget;
}

function styleCommune(feature) {
  const info = statCommune(feature.properties.code);
  if (info === null || info.estime === null) {
    return { fillColor: '#9e9e9e', fillOpacity: 0.55, color: '#ffffff', weight: 1 };
  }
  const couleur = dansBudget(info) ? '#2e7d32' : '#c62828';
  return { fillColor: couleur, fillOpacity: 0.62, color: '#ffffff', weight: 1 };
}

function contenuInfo(code) {
  const info = statCommune(code);
  if (info === null) return document.createTextNode('Commune non référencée');
  const contenu = document.createElement('div');
  const titre = document.createElement('strong');
  titre.textContent = info.nom;
  contenu.appendChild(titre);
  const lignes = [];
  if (info.prix === null) {
    lignes.push('Données insuffisantes pour ce type de bien');
    lignes.push('Ventes : ' + formateur.format(info.ventes));
  } else {
    lignes.push('Prix médian : ' + euros(info.prix) + ' / m²');
    lignes.push('Méthode simple : ' + euros(info.estime));
    lignes.push('Modèle (régression linéaire) : ' + euros(info.estimeModele));
    lignes.push('Environ une vente sur deux se situe entre ' + euros(info.minimum)
      + ' et ' + euros(info.maximum));
    lignes.push('Ventes : ' + formateur.format(info.ventes));
  }
  lignes.forEach(function (ligne) {
    contenu.appendChild(document.createElement('br'));
    contenu.appendChild(document.createTextNode(ligne));
  });
  return contenu;
}

const couche = L.geoJSON(CONTOURS, {
  style: styleCommune,
  onEachFeature: function (feature, layer) {
    const code = feature.properties.code;
    layer.bindTooltip(function () { return contenuInfo(code); }, { sticky: true, direction: 'top' });
    layer.bindPopup(function () { return contenuInfo(code); });
    layer.on('popupopen', function () { layer.setPopupContent(contenuInfo(code)); });
  }
}).addTo(carte);

const champBudget = document.getElementById('budget');
const champSurface = document.getElementById('surface');
const champType = document.getElementById('type');
const zoneErreur = document.getElementById('erreur');

function afficherErreur(message) {
  zoneErreur.textContent = message;
  zoneErreur.classList.toggle('visible', Boolean(message));
}

function rafraichir() {
  let accessibles = 0;
  couche.eachLayer(function (layer) {
    const code = layer.feature.properties.code;
    layer.setStyle(styleCommune(layer.feature));
    if (dansBudget(statCommune(code))) accessibles += 1;
    if (layer.getTooltip()) layer.getTooltip().setContent(contenuInfo(code));
    if (layer.isPopupOpen()) layer.setPopupContent(contenuInfo(code));
  });
  document.getElementById('nb-accessibles').textContent = formateur.format(accessibles);
  document.getElementById('nb-communes').textContent = String(couche.getLayers().length);
  return accessibles;
}

function lireValeurs() {
  const brutBudget = champBudget.value.trim();
  const brutSurface = champSurface.value.trim();
  if (brutBudget === '' || brutSurface === '') {
    afficherErreur('Veuillez saisir un budget et une surface.');
    return null;
  }
  const budget = Number(brutBudget);
  const surface = Number(brutSurface);
  if (!Number.isFinite(budget) || !Number.isFinite(surface)) {
    afficherErreur('Le budget et la surface doivent être des nombres.');
    return null;
  }
  if (budget <= 0 || surface <= 0) {
    afficherErreur('Le budget et la surface doivent être strictement positifs.');
    return null;
  }
  return { budget: budget, surface: surface, type: champType.value };
}

function mettreAJour() {
  const valeurs = lireValeurs();
  if (valeurs === null) return;
  afficherErreur('');
  choix = valeurs;
  rafraichir();
}

[champBudget, champSurface, champType].forEach(function (element) {
  element.addEventListener('input', mettreAJour);
  element.addEventListener('change', mettreAJour);
});

rafraichir();
</script>
</body>
</html>
"""


def generer_page(contours, stats, parametres_modele, chemin_sortie=None):
    """Crée une page HTML autonome avec une carte Leaflet interactive.

    Les contours et les statistiques sont intégrés en JSON dans la page.
    Un formulaire (budget, surface, type de bien) recolore la carte : vert si
    le prix estimé tient dans le budget, rouge sinon, gris si les données
    sont insuffisantes.

    Paramètres
    ----------
    contours : dict
        GeoJSON FeatureCollection des contours des communes.
    stats : DataFrame
        Statistiques par commune et type de bien (colonnes : code_commune,
        nom_commune, type_local, prix_median_m2, nb_ventes).
    parametres_modele : dict, optional
        Coefficients de la régression et erreur médiane en pourcentage sur le test.

    chemin_sortie : Path, optional
        Chemin de sortie. Par défaut, ``docs/index.html``.

    Retour
    ------
    Path
        Chemin du fichier HTML écrit.
    """
    communes = _donnees_communes(stats)
    contours_alleges = _contours_alleges(contours)

    html = (
        GABARIT_PAGE.replace(
            "__DONNEES__",
            json.dumps(communes, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c"),
        ).replace(
            "__CONTOURS__",
            json.dumps(contours_alleges, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c"),
        ).replace(
            "__MODELE__",
            json.dumps(parametres_modele, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c"),
        )
    )

    chemin = (
        Path(chemin_sortie)
        if chemin_sortie
        else DOSSIER_PROJET / "docs" / "index.html"
    )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(html, encoding="utf-8")
    return chemin
