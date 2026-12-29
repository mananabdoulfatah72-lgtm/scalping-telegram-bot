# Accès aux cours de nuit de Dukascopy : ce qui a été essayé (29 décembre 2026)
- Accord de l'utilisateur donné sur la fenêtre de l'environnement pour `datafeed.dukascopy.com`.
- Une seule demande, sans déguisement (un fichier d'un jour, bougies d'une minute, GASCMDUSD, 5 janvier 2021) : réponse 429, « Too Many Requests. For instructions, see: https://wiki.dukascopy.com/en/development/data-export/ ».
- Page officielle « Historical Price Data » (lue dans les résumés du moteur de recherche, la page elle-même n'est pas ouverte d'ici) : les fichiers sont dans un dépôt Amazon S3 « requester pays » (eu-west-1). Il faut un compte Amazon avec ses clés, et c'est le compte de celui qui télécharge qui est facturé.
- Des développeurs signalent la même réponse 429 « Bot blocked » pour tous les programmes.
- Décision : pas de contournement (ni faux navigateur, ni faux en-têtes), pas de dépense. Voies restantes, à la main de l'utilisateur : la page officielle d'export gratuite, ou un compte Amazon.
