# Passerelle de données Quantower → FLUXES

Stratégie Quantower « **FLUXES - passerelle de donnees** » (`FluxesDataBridge/FluxesDataBridge.cs`).
Elle tourne dans votre Quantower, déjà connecté à votre compte Apex via Rithmic. Pour un symbole
(ES ou MES), elle transmet à FLUXES ce que l'API Quantower expose. La liaison passe par l'adresse
locale `127.0.0.1` uniquement : rien ne sort du PC.

| Transmis | Source dans l'API Quantower (documentation officielle) |
|---|---|
| Transactions : prix, quantité, `AggressorFlag`, `TradeId`, `TickDirection`, heure | `Symbol.NewLast` → `Last` |
| Meilleur bid/ask et quantités | `Symbol.NewQuote` → `Quote` |
| Incréments du carnet : côté, prix, quantité, retrait (`Closed`), `Id`, nb d'ordres, priorité | `Symbol.NewLevel2` → `Level2Quote` |
| Instantanés du carnet poussés par Quantower | `Symbol.NewLevel2` → `DOMQuote` |
| Carnet agrégé par prix, N niveaux demandés (10 par défaut), heure par niveau | `DepthOfMarket.GetDepthOfMarketAggregatedCollections` (`ByPriceLVL`) |
| État de la connexion Quantower (Connected…), nom, fournisseur, ping | `Connection.State`, `StateChanged` |

**Elle ne fait jamais** : envoyer, modifier ou annuler un ordre, ouvrir ou fermer une position,
lire un compte. Elle n'a aucune entrée « Account ». `tests/safety/test_quantower_bridge_safety.py`
le vérifie à chaque exécution des tests.

## Ce qui est prouvé, et ce qui ne l'est pas

* **Code écrit et testé hors de Quantower.** Le code de la passerelle est compilé contre une copie
  de test de l'API (`tests/ApiStub`, signatures relevées dans la documentation officielle). Il
  est exécuté avec des données **synthétiques** (`tests/SyntheticHarness`) vers le récepteur
  Python. Résultat : protocole, numérotation, reconnexion, détection de coupure, enregistrement
  et rejeu fonctionnent (`tests/integration/test_quantower_bridge_dotnet.py`).
* **Compilation et installation vérifiées hors de votre PC.** La commande du script
  d'installation compile la passerelle sans erreur ni avertissement pour .NET 8 et pour
  .NET Framework 4.8 (tests d'intégration). Le script a été exécuté sous PowerShell 7 contre deux
  installations Quantower fictives. Il n'a été exécuté ni sous Windows PowerShell 5.1 ni contre
  votre installation réelle.
* **Non prouvé : le flux réel.** La profondeur réellement transmise, MBP ou MBO, la présence et
  la nature des horodatages, et l'origine du côté agresseur (relayé de Rithmic ou calculé par
  Quantower) ne se constatent que sur votre PC, avec `fluxes quantower recette`.
* Deux points de l'API ne figurent pas dans la documentation. Ils sont lus par réflexion et
  signalés s'ils manquent, jamais inventés : la propriété `Time` des messages et la liste des
  connexions.

## Installation (sur votre PC)

Prérequis : SDK .NET 8 (`winget install Microsoft.DotNet.SDK.8`).

```powershell
cd C:\FLUXES\fluxes
powershell -ExecutionPolicy Bypass -File .\scripts\build_quantower_bridge.ps1
```

Le script trouve Quantower, lit la version de .NET qu'il utilise, compile la passerelle puis la
copie dans `<Quantower>\Settings\Scripts\Strategies\FluxesDataBridge\`. Si votre Quantower n'est
pas dans `C:\Quantower`, ajoutez `-QuantowerRoot "D:\chemin\Quantower"`.

Autre méthode officielle : Visual Studio 2022 avec l'extension Quantower Algo. Créez un projet
« Strategy » vierge, remplacez son code par `FluxesDataBridge.cs`, puis compilez.

## Recette live (les 8 critères)

1. Lancez la recette : `.\.venv\Scripts\fluxes.exe quantower recette --duree 600 --enregistrer`.
2. Dans Quantower : *Strategies manager* → `+` → « FLUXES - passerelle de donnees ». Réglez
   Symbol = contrat ES actif et Port = 47011, puis cliquez Run. Ajoutez une deuxième instance pour MES.
3. Pendant la recette, cliquez une fois Stop puis Run (critère 8). Vous pouvez aussi déconnecter
   puis reconnecter la connexion Rithmic.
4. Le rapport s'affiche, puis il est écrit dans `reports\quantower\` (fichier local, à ne pas publier).

`--enregistrer` est votre décision explicite. Le cahier des charges ne stocke les événements
Rithmic que sous réserve des droits de stockage. Sans cette option, le critère 7 reste NON TESTÉ.
En mode réel, seule une connexion Rithmic est enregistrée.

## Protocole (v1)

Une ligne JSON par message : `hello`, `hb`, `trade`, `quote`, `l2`, `dom`, `mbp`, `conn`, `bye`.
Chaque message porte un numéro de séquence `seq`, attribué au moment de la mise en file. Toute
perte apparaît donc comme un trou de séquence. Les heures sont en ticks .NET :

* `tb` : heure de la passerelle ;
* `ts` : heure portée par le message Quantower ;
* `tk` : nature de `ts` (U = UTC, L = locale convertie, N = non spécifiée, `absent`).

Description complète : `src/fluxes/ingestion/quantower/protocol.py`.
