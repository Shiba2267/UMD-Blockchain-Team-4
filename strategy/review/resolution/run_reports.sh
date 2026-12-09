#!/bin/bash
cd "/c/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
PY="/c/Users/Sheam/Blockchain Project/.venv-quant/Scripts/python.exe"
L=review/resolution/logs
"$PY" -m backtest.baselines > $L/report_baselines.log 2>&1 &
for m in m1_projection m2_dynamics m3_market_blend; do "$PY" -m backtest.report $m > $L/report_$m.log 2>&1 & done
wait
echo REPORTS_DONE > $L/_reports_status.log
