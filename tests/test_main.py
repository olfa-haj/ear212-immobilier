"""Tests du flux principal avec téléchargements et navigateur simulés."""

import builtins
import io
import json

import pandas as pd

import carte
import main


def test_main_genere_page_sans_io_externe(tmp_path, monkeypatch):
    df = pd.DataFrame({
        "code_commune": ["75001"] * 50,
        "nom_commune": ["Paris 1er"] * 50,
        "type_local": ["Appartement"] * 50,
        "valeur_fonciere": [200_000 + i * 1_000 for i in range(50)],
        "surface_reelle_bati": [50 + i for i in range(50)],
    })
    geojson = {"type": "FeatureCollection", "features": [{
        "type": "Feature",
        "properties": {"code": "75001"},
        "geometry": {"type": "Polygon", "coordinates": [[
            [2, 48], [2.1, 48], [2.1, 48.1], [2, 48.1], [2, 48]
        ]]},
    }]}
    generated = tmp_path / "index.html"
    data_dir = tmp_path / "data"
    monkeypatch.setattr(main, "DATA_DIR", data_dir)
    real_open = builtins.open
    opened_urls = []

    monkeypatch.setattr(main, "telecharger", lambda: None)
    monkeypatch.setattr(main, "charger_et_nettoyer", lambda: df.copy())
    monkeypatch.setattr(main, "telecharger_contours", lambda: None)
    monkeypatch.setattr(main, "generer_page", lambda contours, stats, parametres_modele: carte.generer_page(
        contours, stats, parametres_modele, chemin_sortie=generated
    ))
    monkeypatch.setattr(main.webbrowser, "open", opened_urls.append)

    def simulated_open(path, *args, **kwargs):
        if path == main.DATA_DIR / "communes_idf.geojson":
            return io.StringIO(json.dumps(geojson))
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", simulated_open)

    main.main()

    assert generated.exists()
    assert "Paris 1er" in generated.read_text(encoding="utf-8")
    assert len(opened_urls) == 1
    assert opened_urls[0].startswith("file://")
