#!/bin/bash
# exec.sh 5|6 script.py [seconds] : runs a script inside the running Krita, prints its output.
# Globals stay between calls. Between two calls, Krita returns to its event loop.
H=/work/h$1; rm -f $H/out.txt; cp $2 $H/cmd.tmp; mv $H/cmd.tmp $H/cmd.py
for i in $(seq $((${3:-60} * 10))); do [ -f $H/out.txt ] && { cat $H/out.txt; exit; }; sleep 0.1; done
echo "TIMEOUT. The log is /work/log$1"
