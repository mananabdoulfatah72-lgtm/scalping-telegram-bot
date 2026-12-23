# Prêt à facturer (en pause)

Outil local qui contrôle un fichier clients avant la facture électronique : numéros SIREN, SIRET et TVA, doublons, entreprises fermées, adresses périmées.

**État au 23 décembre 2026 : le moteur existe, l'application n'est pas finie.** Il n'y a ni écran, ni export, ni tests automatiques. L'outil n'est donc pas utilisable tel quel.

| Écrit et essayé sur 42 clients imaginaires | Pas encore fait |
|---|---|
| Lecture Excel et CSV, rôle des colonnes | Écrans |
| Contrôle des numéros et de leurs clés | Exports et rapport |
| Recherche dans le registre public, avec preuves et niveau de confiance | Tests automatiques |
| Doublons, statuts, messages à copier, base SQLite | Essai complet sur de vraies données |

La démonstration utilise des entreprises imaginaires : leurs numéros commencent par 000 et leurs codes postaux par 99.
