#!/usr/bin/env bash
# Prepare les prix et les trades du moteur C# d'origine (dotnet 8, python 3). Usage : bash recherche_supertrend/preparer.sh <dossier de travail>
set -euo pipefail
ici=$(cd "$(dirname "$0")" && pwd); w=$(mkdir -p "$1" && cd "$1" && pwd); cd "$ici/.."
moteur=claude/hopeful-shannon-xkvqo1; outils=claude/quirky-newton-grn2rr; archive=claude/keen-babbage-r686cl
git fetch -q origin main "$moteur" "$outils" "$archive"
git archive "origin/$moteur" bot3en1 | tar -x -C "$w"; git archive "origin/$outils" bilan_robots | tar -x -C "$w"
git show "${PRIX:-origin/main}:zone/robot/nq_1min.csv.gz" > "$w/nq_main.csv.gz"
git show "origin/$archive:intraday/donnees/nasdaq100_1min.csv.gz" > "$w/nasdaq100.csv.gz"
cd "$w"; python3 bilan_robots/nettoyer.py nq_main.csv.gz nq.csv.gz; python3 bilan_robots/assembler.py nasdaq100.csv.gz nq.csv.gz nq15.csv.gz
dotnet build -v q --nologo -c Release bot3en1/Supertrend.Replay
dotnet "$(find bot3en1/Supertrend.Replay -path '*bin/Release/net8.0*' -name Supertrend.Replay.dll | head -1)" nq15.csv.gz st15.csv
