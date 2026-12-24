#!/usr/bin/env bash
# Refait le bilan des robots avec les prix et les journaux du moment (environ deux minutes, dotnet 8 et python 3 requis).
# Usage : bash bilan_robots/refaire.sh <dossier de travail>
set -euo pipefail
ici=$(cd "$(dirname "$0")" && pwd); w=$(mkdir -p "$1" && cd "$1" && pwd); moteurs=claude/hopeful-shannon-xkvqo1
cd "$ici/.."; git fetch -q origin main "$moteurs"
git archive "origin/$moteurs" bot3en1 | tar -x -C "$w"
git show origin/main:zone/robot/nq_1min.csv.gz > "$w/nq_main.csv.gz"
for f in tendance/robot/journal.csv tendance/robot/journal_melange.csv version7/robot/journal.csv zone/robot/journal.csv; do git show "origin/main:$f" > "$w/${f//\//_}"; done
python3 "$ici/nettoyer.py" "$w/nq_main.csv.gz" "$w/nq.csv.gz"
cd "$w"; fin=$(zcat nq.csv.gz | tail -1 | cut -c1-10)
for r in W1 XGBoost; do cp -r "$ici/rejeu" "rejeu_$r"; dotnet build -v q --nologo -c Release -p:Robot=$r -p:Moteurs="$w/bot3en1" "rejeu_$r" > "rejeu_$r.log" || { cat "rejeu_$r.log"; exit 1; }; done
for r in Supertrend Bot3en1; do dotnet build -v q --nologo -c Release "bot3en1/$r.Replay" > "$r.log" || { cat "$r.log"; exit 1; }; done
dll() { find "$1" -path '*bin/Release/net8.0*' -name "$2.dll" | head -1; }
dotnet "$(dll rejeu_W1 rejeu)" nq.csv.gz W1.csv & dotnet "$(dll rejeu_XGBoost rejeu)" nq.csv.gz XGBoost.csv &
dotnet "$(dll bot3en1/Supertrend.Replay Supertrend.Replay)" nq.csv.gz supertrend.csv > supertrend.log & wait
zone=$(dll bot3en1/Bot3en1.Replay Bot3en1.Replay)          # sans le filtre delta : ses donnees manquent depuis le 30 octobre 2026
SANS_FILTRE=1 dotnet "$zone" nq.csv.gz - 2025-10-01 "$fin" > zone.txt & SANS_FILTRE=1 SANS_RETOUR=1 Q1=1 dotnet "$zone" nq.csv.gz - 2025-10-01 "$fin" > zone_1er_nov.txt & wait
python3 "$ici/bilan.py" "$w"
