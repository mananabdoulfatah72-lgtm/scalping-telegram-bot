# Test : prospects à Djibouti

**But du test** : voir, sans rien dépenser, s'il existe à Djibouti assez d'entreprises sans site, joignables et intéressées. La France reste le marché principal : la liste française (`suivi/prospects.csv`) n'est pas touchée.

## Ce qui est prêt
- **La liste** : `suivi/prospects-djibouti.csv`. Elle reste sur ton PC et n'est jamais envoyée sur GitHub.
  - Pour la créer ou la compléter : `uv run outils/prospects_overture.py --pays djibouti`. Le script télécharge environ 60 Mo. Les statuts déjà notés ne bougent pas.
  - Source : les données ouvertes d'**Overture Maps** (version du 16/12/2026). À Djibouti, elles viennent surtout des pages Facebook des commerces.
  - Licences : CDLA-Permissive-2.0, Apache-2.0 ou CC0. L'usage commercial est permis ([attribution](https://docs.overturemaps.org/attribution/)).
  - Gardé : les entreprises privées sans site indiqué (restaurants, hôtels, boutiques, garages, BTP, beauté, santé privée, écoles privées…).
  - Écarté : nature, administrations, écoles publiques, banques, aéroport, chaînes et grandes marques, commerces du camp militaire Lemonnier, lieux fermés ou douteux, doublons.
  - **Résultat au 22/12/2026 : 267 entreprises, dont 220 avec un numéro et 139 avec un e-mail.**
- **La vérification**, comme pour la France :
  ```
  uv run equerre tri --fichier suivi\prospects-djibouti.csv
  ```
  - Google Maps s'ouvre sur l'entreprise, à Djibouti. Sa page Facebook est affichée quand elle est connue.
  - Le numéro trouvé dans les données est proposé : Entrée le garde, 0 veut dire « aucun ».
  - Les numéros de Djibouti à 8 chiffres sont acceptés et notés en +253.

## Limites
- **« Sans site indiqué » ne veut pas dire « sans site »** : la vérification sur Google Maps reste indispensable.
- **Couverture partielle** : ces données comptent environ 1 100 lieux pour tout le pays. Google Maps en montre beaucoup plus. Pour en trouver d'autres, cherche à la main sur Google Maps (« garage Djibouti », « restaurant Balbala »…) et note-les. Jamais avec un robot : les conditions d'utilisation de Google l'interdisent.
- Les numéros viennent des pages Facebook : certains peuvent être anciens.

## Ce qui n'est pas prêt
À faire seulement si le test est bon :
- **Le prix en francs Djibouti**, à fixer d'après les prix locaux. Demande-les aux prospects.
- **Un script d'appel adapté** : le script français cite des règles françaises.
- **Le contrat, les CGV et les mentions légales des sites** : ils sont écrits pour la France (SIRET, médiateur de la consommation, RGPD). Pour un client djiboutien, il faut les adapter au droit de Djibouti (**à vérifier**).
- **Le paiement** : virement international ou paiement mobile (D-Money, Waafi). Les frais sont **à vérifier**.

## Contacter depuis la France
- **Coût** : un appel vers un numéro en +253 n'est souvent pas compris dans les forfaits français. Vérifie le tien avant d'appeler. Un appel WhatsApp est gratuit avec internet.
- **Heure** : Djibouti a 2 heures d'avance sur Paris en hiver, 1 heure en été. Appeler de 8 h à 12 h à Djibouti, c'est appeler de 6 h à 10 h à Paris en hiver.
- **Jour de repos** : le vendredi. Évite d'appeler ce jour-là.
- **Données personnelles** : tu travailles depuis la France, donc le RGPD s'applique à ta liste, comme pour les prospects français :
  - ne garde que des informations professionnelles ;
  - dis d'où viennent les coordonnées : « votre page Facebook » ;
  - un refus est définitif.

## Décider après le test
Critères proposés, à fixer **avant** de commencer pour ne pas les ajuster après coup :
1. **Après 50 entreprises vérifiées** : combien sont vraiment sans site, et joignables ?
2. **Après 20 contacts** : combien acceptent de voir une maquette gratuite ?
3. **Moins de 2 intéressés sur 20** : on revient à la France. **2 ou plus** : on prépare le prix, le script et les documents pour Djibouti.
