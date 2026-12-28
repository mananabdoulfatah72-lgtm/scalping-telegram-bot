# LAB-01 : nuit contre jour sur sept matières premières

**Règle scellée le 28 décembre 2026 à 13:27:17 (heure universelle), puis testée une seule fois à 15:43, sur accord écrit. Les deux sens sont rejetés :** t avant frais de −0,34 (retour) et de +0,34 (continuation), pour un minimum de 2.

| Fichier | Contenu |
|---|---|
| `RAPPORT_RESULTATS.md` | **Les résultats complets, avec leurs limites** |
| `resultats/` | Les résultats bruts en chiffres agrégés, et les contrôles faits après le test |
| `PROTOCOLE_LAB01.md` | La règle définitive, les seuils, les limites |
| `SCEAU.json` | L'empreinte du texte, de 14 programmes et de 57 fichiers de prix |
| `essai/` | Le programme du test |
| `second/second.py` | Un second programme, écrit à part à partir du texte |
| `controle/` | Le contrôle de la qualité des prix |
| `rendus/` | L'avis du statisticien, le résultat des contrôles, et l'audit du rapport |

Empreinte SHA-256 du protocole : `05ed8e7d99bf95536146a354971e1d4690040a4bfe629c6d9c3d26f0bc98eab1`

## Vérifier le sceau

Depuis ce dossier :

```bash
sha256sum PROTOCOLE_LAB01.md essai/*.py essai/parametres.json second/second.py ../roi/moteur.py ../roi/offres.py
```

Chaque code doit être celui de `SCEAU.json`. Les programmes `inventes.py`, `essai_invente.py`, `controles.py`, `puissance.py` et `comptes.py` ne sont pas scellés : ils servent aux contrôles, pas au test.

Les prix ne sont pas ici : leur licence n'autorise pas la redistribution. Seules leurs empreintes sont publiées.

## Refaire les contrôles, sur prix inventés

```bash
cd essai
export INVENTES=/chemin/vers/un/dossier ROI=../../roi DONNEES=/chemin/vers/les/prix
python3 controles.py regle
```

Les autres parties sont `regard`, `melange`, `melange_ailleurs`, `compte`, `coffre`, `lancement` et `hasard`. `inventes.py` fabrique les prix inventés, mais il a besoin du calendrier des vrais fichiers.
