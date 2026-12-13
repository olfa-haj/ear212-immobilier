"""Tests des fonctions de préparation de la carte, sans accès réseau."""

import pandas as pd

import carte


def _feature(code, geometry=None):
    return {
        "type": "Feature",
        "properties": {"code": code, "nom": "Commune"},
        "geometry": geometry or {
            "type": "Polygon",
            "coordinates": [[[0.123456, 1.123456], [1.123456, 1.123456],
                             [1.123456, 2.123456], [0.123456, 2.123456],
                             [0.123456, 1.123456]]],
        },
    }


def _stats(prix=2500, nb=10):
    return pd.DataFrame({
        "code_commune": ["75001", "75002"],
        "nom_commune": ["Paris 1er", "Commune test"],
        "type_local": ["Appartement", "Maison"],
        "prix_median_m2": [prix, None],
        "nb_ventes": [nb, 4],
    })


def test_traiter_contours_retire_paris_commune_et_arrondit():
    geojson = {"type": "FeatureCollection", "features": [
        _feature("75056"), _feature("75101"), _feature("77001")
    ]}

    result = carte.traiter_contours(geojson)

    assert [f["properties"]["code"] for f in result["features"]] == ["75101", "77001"]
    coords = result["features"][0]["geometry"]["coordinates"]
    assert coords[0][0] == [0.1235, 1.1235]


def test_stats_par_commune_par_type_et_seuil():
    df = pd.DataFrame({
        "code_commune": ["A"] * 10 + ["A"] * 3 + ["B"] * 2,
        "nom_commune": ["Alpha"] * 13 + ["Beta"] * 2,
        "type_local": ["Appartement"] * 10 + ["Maison"] * 3 + ["Appartement"] * 2,
        "prix_m2": list(range(1000, 1010)) + [3000, 5000, 7000, 2000, 4000],
    })

    result = carte.stats_par_commune(df).set_index(["code_commune", "type_local"])

    assert result.loc[("A", "Appartement"), "prix_median_m2"] == 1004.5
    assert result.loc[("A", "Appartement"), "nb_ventes"] == 10
    assert pd.isna(result.loc[("A", "Maison"), "prix_median_m2"])
    assert result.loc[("A", "Maison"), "nb_ventes"] == 3
    assert pd.isna(result.loc[("B", "Appartement"), "prix_median_m2"])


def test_simplification_conserve_anneau_ferme_dau_moins_quatre_points():
    geometry = {"type": "Polygon", "coordinates": [[
        [0, 0], [1, 0.001], [2, 0], [2, 2], [0, 2], [0, 0]
    ]]}

    simplifie = carte._simplifier_geometrie(geometry, tolerance=10)
    anneau = simplifie["coordinates"][0]

    assert len(anneau) >= 4
    assert anneau[0] == anneau[-1]


def test_contours_alleges_preserve_multipolygon_rings():
    contours = {"type": "FeatureCollection", "features": [_feature(
        "75001", {"type": "MultiPolygon", "coordinates": [[[
            [0, 0], [1, 0.001], [2, 0], [2, 2], [0, 2], [0, 0]
        ]], [[
            [3, 3], [4, 3.001], [5, 3], [5, 5], [3, 5], [3, 3]
        ]]]}
    )]}

    result = carte._contours_alleges(contours, tolerance=10)

    assert result["features"][0]["properties"] == {"code": "75001"}
    for polygon in result["features"][0]["geometry"]["coordinates"]:
        for ring in polygon:
            assert len(ring) >= 4
            assert ring[0] == ring[-1]


def test_donnees_communes_et_generer_page(tmp_path):
    communes = carte._donnees_communes(_stats())
    assert communes["75001"]["types"]["Appartement"] == {"p": 2500, "n": 10}
    assert communes["75002"]["types"]["Maison"] == {"p": None, "n": 4}

    destination = tmp_path / "sous-dossier" / "carte.html"
    contours = {"type": "FeatureCollection", "features": [_feature("75001")]}
    page = carte.generer_page(contours, _stats(), chemin_sortie=destination)
    html = page.read_text(encoding="utf-8")

    assert page == destination
    assert "Prix immobiliers en Île-de-France — 2024" in html
    assert '"75001":{"nom":"Paris 1er"' in html
    assert '"Appartement":{"p":2500,"n":10}' in html
    assert "if (location.protocol !== 'file:')" in html
    assert "tile.openstreetmap.org" in html


def test_telecharger_contours_ne_telecharge_pas_fichier_present(tmp_path, monkeypatch):
    fichier = tmp_path / "communes_idf.geojson"
    fichier.write_text("{}", encoding="utf-8")
    appels = []
    monkeypatch.setattr(carte, "DATA_DIR", tmp_path)
    monkeypatch.setattr(carte.requests, "get", lambda *args, **kwargs: appels.append(args))

    carte.telecharger_contours()

    assert fichier.read_text(encoding="utf-8") == "{}"
    assert appels == []
