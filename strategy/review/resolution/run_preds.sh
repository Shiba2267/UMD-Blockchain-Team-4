#!/bin/bash
cd "/c/Users/Sheam/Blockchain Project/UMD-Blockchain-Team-4/strategy"
PY="/c/Users/Sheam/Blockchain Project/.venv-quant/Scripts/python.exe"
L=review/resolution/logs
run() { PYTHONHASHSEED=0 BT_TIMING=$2 "$PY" -m backtest.run_model "$@" > "$L/pred_$1_$2_$3${4:+_$4}.log" 2>&1; echo "exit $? $*" >> $L/_status.log; }
: > $L/_status.log
for m in m1_projection m2_dynamics m3_market_blend; do
  run $m base keep &
  run $m base mask &
done
run m3_market_blend base keep mid_only &
wait
for m in m1_projection m2_dynamics m3_market_blend; do
  for t in d30 d60 late; do run $m $t keep & done
done
wait
echo ALLDONE >> $L/_status.log
