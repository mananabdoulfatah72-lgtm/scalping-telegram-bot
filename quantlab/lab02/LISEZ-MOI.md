# LAB-02 : que fait le prix après une purge de positions ?

**Règle scellée le 28 décembre 2026 à 17:20:42 (heure universelle). Le test n'est pas lancé : il attend l'accord écrit de la personne. Aucun gain de cette règle n'a été calculé sur de vrais prix.**

| Fichier | Contenu |
|---|---|
| `PROTOCOLE_LAB02.md` | La règle définitive : signal, entrée, sortie, frais, seuils, verdicts, limites |
| `SCEAU.json` | L'empreinte du texte, de 17 programmes et réglages, et de 95 fichiers de prix |
| `essai/` | Le programme du test, et ses contrôles sur prix inventés |
| `second/second.py` | Un second programme, écrit à part à partir du texte seul |
| `puissance/` | La chance que le test voie l'effet, s'il existe (`chances.json`), et l'effet qu'il faudrait dans un compte 50K (`cr1.json`, `cr2.json`, gains inventés) |
| `controle/` | Le résultat de tous les contrôles faits avant le sceau |
| `rendus/` | Les objections de la personne chargée de réfuter, et les notes du second programme |

Empreinte SHA-256 du protocole : `0b12743c9673596c33e1898e08df561f57ab76033d9bc9e0ce969b6fb25ef38c`

Un premier sceau, posé à 17:15:24, a été remplacé avant toute présentation. Deux phrases du texte ont changé (le rappel du seuil de 3,70, et un arrondi : 21 points de base au lieu de 22). Les programmes et les prix sont les mêmes. L'ancien sceau est gardé dans `SCEAU_1_REMPLACE.json`.

## Vérifier le sceau

Depuis ce dossier :

```bash
sha256sum PROTOCOLE_LAB02.md essai/*.py essai/parametres.json second/second.py ../roi/moteur.py ../roi/offres.py
```

Chaque code doit être celui de `SCEAU.json`. Les programmes de `essai/` absents du sceau servent aux contrôles, pas au test.

Les prix ne sont pas ici : ils ne sont pas redistribués. Seules leurs empreintes sont publiées.

## Ce qui a été contrôlé avant le sceau

- **Deux répétitions générales** : vraies dates de purges, prix inventés, du sceau jusqu'au verdict. Sans effet, les deux sens sont rejetés. Avec un retour planté exprès, le retour est reconnu et la continuation rejetée. Voir `controle/repetition_sans_effet.txt` et `controle/repetition_effet_plante.txt`.
- **Deux programmes indépendants** : mêmes gains, purge par purge, sur cinq jeux de prix inventés. Une vraie différence a été trouvée et réglée avant le sceau : deux purges à l'heure où une cryptomonnaie est retirée.
- **Regard vers le futur** : changer tous les prix après une heure donnée ne change rien au signal de cette heure.
- **Mesure** : la première version, une moyenne par jour, était faussée. Elle a été abandonnée avant tout calcul sur de vrais prix. Voir `controle/biais_moyenne.txt`.
