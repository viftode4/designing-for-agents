#!/usr/bin/env bash
# Builds the made-up fleet this case reads. The same command gives the same fleet every time.
set -eu
python3 "$(dirname "$0")/../../examples/make_fleet.py" ./fleet --variant harbor --seed 11 >/dev/null
