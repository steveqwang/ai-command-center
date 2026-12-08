#!/usr/bin/env bash
# 自测:固定 --now 使倒计时可复现(样本时间为虚构的 2027-01)
set -u
cd "$(dirname "$0")"
NOW=1800000000   # 虚构基准时间;five_hour 重置于 NOW+10800(3 小时后)
fail=0
chk(){ if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: 期望[$3] 实际[$2]"; fail=1; fi; }
j(){ python3 usage_board.py examples/$1 --json --now $NOW | python3 -c "import json,sys;d=json.load(sys.stdin);print($2)"; }
chk normal-pct  "$(j normal "d['windows']['five_hour']['utilization_pct']")" 42.0
chk normal-st   "$(j normal "d['windows']['five_hour']['status']")" ok
chk near-st     "$(j near "d['windows']['five_hour']['status']")" near
chk blocked-st  "$(j blocked "d['windows']['five_hour']['status']")" blocked
chk countdown   "$(j normal "d['windows']['five_hour']['resets_in_sec']")" 10800
python3 usage_board.py examples/empty >/dev/null 2>&1; chk empty-exit $? 3
python3 usage_board.py /no/such/dir >/dev/null 2>&1; chk missing-exit $? 2
for s in normal near blocked; do echo "--- $s (彩色条形图)"; python3 usage_board.py examples/$s --color --now $NOW; done
exit $fail
