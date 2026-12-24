#!/usr/bin/env bash
# Refait les tests des limites de perte du Supertrend sur 15 ans (environ deux minutes, uv requis). D'abord : bash bilan_robots/refaire.sh <dossier>
# Usage : bash bilan_robots/limites.sh <le meme dossier>
set -euo pipefail
ici=$(cd "$(dirname "$0")" && pwd); w=$(cd "$1" && pwd); archive=claude/keen-babbage-r686cl
cd "$ici/.."; git fetch -q origin "$archive"
for i in nasdaq100 sp500; do git show "origin/$archive:intraday/donnees/${i}_1min.csv.gz" > "$w/$i.csv.gz"; done
cd "$w"; python3 "$ici/assembler.py" nasdaq100.csv.gz nq.csv.gz nq_15ans.csv.gz
dotnet "$(find bot3en1/Supertrend.Replay -path '*bin/Release/net8.0*' -name Supertrend.Replay.dll | head -1)" nq_15ans.csv.gz supertrend_15ans.csv
uv run -q --no-project --python 3.13 --with numba python "$ici/limites.py" nq_15ans.csv.gz supertrend_15ans.csv sp500.csv.gz
uv run -q --no-project --python 3.13 --with numba python "$ici/soir.py" nq_15ans.csv.gz supertrend_15ans.csv nq.csv.gz supertrend.csv
