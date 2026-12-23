#!/bin/bash
# run.sh 5|6 test.py... : new document, then helpers.py, then each test in its own step.
v=$1; shift; here=$(cd "$(dirname "$0")" && pwd)
"$here/exec.sh" $v $here/document.py | grep -A9 'Traceback\|TIMEOUT'
sleep 1.5
"$here/exec.sh" $v $here/helpers.py | grep -A9 'Traceback\|TIMEOUT'
for t in "$@"; do echo "--- $(basename $t)"; "$here/exec.sh" $v $t 90; sleep 1; done
