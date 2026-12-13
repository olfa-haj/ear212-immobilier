"""Tests unitaires pour les fonctions de donnees.py et analyse.py."""

import pandas as pd
import pytest
from unittest.mock import patch, MagicMock, ANY

from donnees import nettoyer_df, rattacher_communes_fusionnees, telecharger
from analyse import calculer_prix_m2, top_10_communes


# ── Données de base (usine) ──────────────────────────────────────────────────

def _d():
    """Retourne un DataFrame minimal brut pour les tests."""
    return pd.DataFrame({
        "id_mutation":        ["M1", "M1", "M2", "M3", "M4", "M4", "M5"],
        "code_departement":   ["75", "75", "75", "75", "75", "75", "75"],
        "nature_mutation":    ["Vente", "Vente", "Vente", "Vente", "Vente",
                               "Vente", "Vente"],
        "valeur_fonciere":    [300_000, 300_000, 200_000, 500_000, 400_000,
                               400_000, 150_000],
        "code_commune":       ["1", "1", "1", "2", "1", "1", "3"],
        "nom_commune":        ["Alpha", "Alpha", "Alpha", "Beta", "Alpha",
                               "Alpha", "Gamma"],
        "type_local":         ["Appartement", "Dépendance", "Maison",
                               "Appartement", "Appartement", "Dépendance",
                               "Appartement"],
        "surface_reelle_bati": [50, 10, 80, 100, 60, 8, 45],
    })


# ── Tests : nettoyage (donnees.nettoyer_df) ──────────────────────────────────

class TestNettoyerDf:
    def test_filtre_type_local(self):
        """Seuls Appartement et Maison sont conservés."""
        df = _d().copy()
        # Ajouter une mutation avec un local commercial
        autre = pd.DataFrame({
            "id_mutation":        ["M99"],
            "code_departement":   ["75"],
            "nature_mutation":    ["Vente"],
            "valeur_fonciere":    [200_000],
            "code_commune":       ["9"],
            "nom_commune":        ["Zeta"],
            "type_local":         ["Local industriel"],
            "surface_reelle_bati": [100],
        })
        df = pd.concat([df, autre], ignore_index=True)
        result = nettoyer_df(df)
        assert "Local industriel" not in result["type_local"].values
        assert "Appartement" in result["type_local"].values or "Maison" in result["type_local"].values

    def test_filtre_nature_mutation(self):
        """Seules les lignes nature_mutation == 'Vente' passent."""
        df = _d().copy()
        df.loc[0, "nature_mutation"] = "Expropriation"
        result = nettoyer_df(df)
        assert "Expropriation" not in result["nature_mutation"].values

    def test_vente_deux_logements_ecartee(self):
        """Une mutation avec 2 logements (et pas d'autre local) est écartée."""
        df = _d().copy()
        # M100 : 2 logements, 0 autre, 0 dépendance → doit être écartée
        deux_logements = pd.DataFrame({
            "id_mutation":        ["M100", "M100"],
            "code_departement":   ["75", "75"],
            "nature_mutation":    ["Vente", "Vente"],
            "valeur_fonciere":    [500_000, 300_000],
            "code_commune":       ["1", "1"],
            "nom_commune":        ["Alpha", "Alpha"],
            "type_local":         ["Appartement", "Maison"],
            "surface_reelle_bati": [50, 60],
        })
        df = pd.concat([df, deux_logements], ignore_index=True)
        result = nettoyer_df(df)
        assert "M100" not in result["id_unique"].values

    def test_vente_avec_dependance_gardee(self):
        """Une mutation avec 1 logement + dépendance(s) est gardée."""
        df = _d().copy()
        result = nettoyer_df(df)
        # M1 a 1 Appartement + 1 Dépendance → doit être gardée
        ids = result["id_unique"].values
        assert "75_M1" in ids

    def test_local_commercial_ecarte(self):
        """Une mutation avec 1 logement + un local non-dépendance est écartée."""
        df = _d().copy()
        # M200 : 1 Appartement + 1 commerce
        commercial = pd.DataFrame({
            "id_mutation":        ["M200", "M200"],
            "code_departement":   ["75", "75"],
            "nature_mutation":    ["Vente", "Vente"],
            "valeur_fonciere":    [600_000, 0],
            "code_commune":       ["1", "1"],
            "nom_commune":        ["Alpha", "Alpha"],
            "type_local":         ["Appartement", "Local industriel"],
            "surface_reelle_bati": [80, 200],
        })
        df = pd.concat([df, commercial], ignore_index=True)
        result = nettoyer_df(df)
        assert "75_M200" not in result["id_unique"].values

    def test_prix_et_surface_positifs(self):
        """Les lignes avec valeur_fonciere <= 0 ou surface <= 0 sont écartées."""
        df = _d().copy()
        # M300 : surface nulle
        nul = pd.DataFrame({
            "id_mutation":        ["M300"],
            "code_departement":   ["75"],
            "nature_mutation":    ["Vente"],
            "valeur_fonciere":    [100_000],
            "code_commune":       ["1"],
            "nom_commune":        ["Alpha"],
            "type_local":         ["Appartement"],
            "surface_reelle_bati": [0],
        })
        df = pd.concat([df, nul], ignore_index=True)
        result = nettoyer_df(df)
        assert "75_M300" not in result["id_unique"].values

    def test_doublons_exacts_supprimes(self):
        """Les doublons exacts sur toutes les colonnes lues sont supprimés."""
        df = _d().copy()
        # Dupliquer la première ligne (M1 / Appartement)
        doublon = df.iloc[[0]].copy()
        df = pd.concat([df, doublon], ignore_index=True)
        result = nettoyer_df(df)
        # Vérifier que le nombre de lignes pour M1 est bien 1 (pas 2)
        lignes_m1 = result[result["id_unique"] == "75_M1"]
        assert len(lignes_m1) == 1

    def test_vente_avec_parcelle_sans_type_local_gardee(self):
        """Une mutation avec 1 Maison + 1 ligne sans type_local (jardin) est
        gardée : une parcelle vide n'est pas un 'autre local' indésirable."""
        df = _d().copy()
        # M400 : une maison + une parcelle sans type_local
        parcelle = pd.DataFrame({
            "id_mutation":        ["M400", "M400"],
            "code_departement":   ["75", "75"],
            "nature_mutation":    ["Vente", "Vente"],
            "valeur_fonciere":    [250_000, 0],
            "code_commune":       ["1", "1"],
            "nom_commune":        ["Alpha", "Alpha"],
            "type_local":         ["Maison", None],
            "surface_reelle_bati": [90, None],
        })
        df = pd.concat([df, parcelle], ignore_index=True)
        result = nettoyer_df(df)
        assert "75_M400" in result["id_unique"].values


# ── Tests : rattachement des communes fusionnées ─────────────────────────────

class TestRattacherCommunesFusionnees:
    def test_ventes_93059_rattachees_a_saint_denis(self):
        """Pierrefitte-sur-Seine (93059) est rattachée à Saint-Denis (93066)."""
        df = pd.DataFrame({
            "code_commune":  ["93059", "93059", "93066"],
            "nom_commune":   ["Pierrefitte-sur-Seine", "Pierrefitte-sur-Seine",
                              "Saint-Denis"],
            "prix_m2":       [4000, 4200, 4100],
        })
        result = rattacher_communes_fusionnees(df)
        assert "93059" not in set(result["code_commune"])
        assert list(result["code_commune"]) == ["93066", "93066", "93066"]
        assert set(result["nom_commune"]) == {"Saint-Denis"}
        assert len(result) == 3

    def test_autres_communes_inchangees(self):
        """Les communes hors fusion ne sont pas modifiées."""
        df = pd.DataFrame({
            "code_commune":  ["75101", "93001"],
            "nom_commune":   ["Paris 1er Arrondissement", "Aubervilliers"],
        })
        result = rattacher_communes_fusionnees(df)
        pd.testing.assert_frame_equal(result, df)

    def test_dataframe_origine_non_modifie(self):
        """Le DataFrame d'origine n'est pas modifié en place."""
        df = pd.DataFrame({
            "code_commune": ["93059"],
            "nom_commune":  ["Pierrefitte-sur-Seine"],
        })
        rattacher_communes_fusionnees(df)
        assert df["code_commune"].iloc[0] == "93059"
        assert df["nom_commune"].iloc[0] == "Pierrefitte-sur-Seine"


# ── Tests : analyse (calculer_prix_m2) ───────────────────────────────────────

class TestCalculerPrixM2:
    def test_calcul_prix_m2(self):
        """Le prix au m² est bien valeur_fonciere / surface."""
        df = pd.DataFrame({
            "valeur_fonciere":    [200_000],
            "surface_reelle_bati": [100],
        })
        result = calculer_prix_m2(df)
        assert result["prix_m2"].iloc[0] == 2000

    def test_surface_hors_limites_ecartee(self):
        """Surface en dehors de [9, 500] est écartée."""
        df = pd.DataFrame({
            "valeur_fonciere":    [200_000, 100_000, 500_000],
            "surface_reelle_bati": [3, 600, 50],
        })
        result = calculer_prix_m2(df)
        assert len(result) == 1  # seule la 3e ligne (50 m²) passe
        assert result["surface_reelle_bati"].iloc[0] == 50

    def test_prix_m2_hors_limites_ecarte(self):
        """Prix au m² hors [1000, 30 000] est écarté."""
        df = pd.DataFrame({
            "valeur_fonciere":    [50_000, 3_500_000, 200_000],
            "surface_reelle_bati": [100, 100, 50],
        })
        result = calculer_prix_m2(df)
        assert len(result) == 1  # seule la 3e ligne passe (prix_m2 = 4000)
        assert result["prix_m2"].iloc[0] == 4000


# ── Tests : analyse (top_10_communes) ────────────────────────────────────────

class TestTop10Communes:
    def test_seuil_10_ventes(self):
        """Les communes avec moins de 10 ventes sont exclues."""
        df = pd.DataFrame({
            "code_commune":  ["A"] * 10 + ["B"] * 5 + ["C"] * 12,
            "nom_commune":   ["Alpha"] * 10 + ["Beta"] * 5 + ["Gamma"] * 12,
            "prix_m2":       [5000] * 10 + [6000] * 5 + [4000] * 12,
        })
        top = top_10_communes(df)
        communes = top["nom_commune"].values
        assert "Beta" not in communes  # seulement 5 ventes
        assert "Alpha" in communes
        assert "Gamma" in communes

    def test_ordre_top_10(self):
        """Le top 10 est trié par prix median décroissant."""
        df = pd.DataFrame({
            "code_commune":  ["A"] * 10 + ["B"] * 10 + ["C"] * 10,
            "nom_commune":   ["Alpha"] * 10 + ["Beta"] * 10 + ["Gamma"] * 10,
            "prix_m2":       [5000] * 10 + [8000] * 10 + [3000] * 10,
        })
        top = top_10_communes(df)
        assert list(top["nom_commune"]) == ["Beta", "Alpha", "Gamma"]

    def test_rang_et_nb_ventes_presents(self):
        """Les colonnes rang, nom_commune, prix_median_m2, nb_ventes existent."""
        df = pd.DataFrame({
            "code_commune":  ["A"] * 12,
            "nom_commune":   ["Alpha"] * 12,
            "prix_m2":       [5000] * 12,
        })
        top = top_10_communes(df)
        assert list(top.columns) == ["rang", "nom_commune", "prix_median_m2",
                                     "nb_ventes"]
        assert top["nb_ventes"].iloc[0] == 12


# ── Tests : téléchargement (donnees.telecharger) ─────────────────────────────

class TestTelecharger:
    @patch("donnees.requests.get")
    @patch("donnees.Path.exists", return_value=True)
    def test_fichier_deja_present(self, mock_exists, mock_get):
        """Ne télécharge pas un fichier déjà présent."""
        telecharger()
        mock_get.assert_not_called()

    @patch("donnees.requests.get")
    @patch("donnees.Path.exists", return_value=False)
    @patch("donnees.tempfile.NamedTemporaryFile")
    @patch("donnees.shutil.move")
    def test_telecharge_fichier_manquant(self, mock_move, mock_tmp,
                                         mock_exists, mock_get):
        """Télécharge un fichier manquant."""
        mock_resp = MagicMock()
        mock_resp.iter_content.return_value = [b"data"]
        mock_get.return_value = mock_resp
        # Simuler un fichier temporaire
        tmp_mock = MagicMock()
        tmp_mock.name = "/tmp/xyz.tmp"
        mock_tmp.return_value.__enter__.return_value = tmp_mock
        telecharger()
        assert mock_get.call_count == 8  # 8 départements