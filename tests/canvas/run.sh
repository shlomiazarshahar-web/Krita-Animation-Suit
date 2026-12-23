#!/bin/bash
# Runs test scripts inside a real Krita, all at the same time, each with its own
# display and its own settings.
#
#   tests/canvas/run.sh tests/canvas/test_*.py                      the installed Krita
#   KRITA_ROOT=/opt/k6 tests/canvas/run.sh tests/canvas/test_*.py   one in a chroot
#
# It needs xvfb and xdotool, in the chroot as well.
#
# Results, logs and screenshots go to $KAS_OUT, by default /tmp/kas-tests.
repo=$(cd "$(dirname "$0")/../.." && pwd)
root=${KRITA_ROOT:-}
out=${KAS_OUT:-/tmp/kas-tests}/$([ -n "$root" ] && basename "$root" || echo host)
mkdir -p "$out"

run_one() {
    script=$(basename "$1") name=$(basename "$1" .py)
    home=/tmp/kas-home-$name
    real=$root$home
    rm -rf "$real"
    mkdir -p "$real/.config" "$real/.local/share/krita/pykrita" "$real/tests" \
             "$real/out" "$real/run"
    chmod 700 "$real/run"
    cp -r "$repo/animator_tools" "$repo/animator_tools.desktop" \
          "$repo"/tests/canvas/driver/* "$real/.local/share/krita/pykrita/"
    mkdir -p "$real/.local/share/krita/actions"
    cp "$repo/actions/animator_tools.action" "$real/.local/share/krita/actions/"
    cp "$repo"/tests/canvas/*.py "$real/tests/"
    printf '[python]\nenable_animator_tools=true\nenable_animator_tools_test=true\n' \
        > "$real/.config/kritarc"
    # Each script gets a display of its own, so that they can't take each other's mouse.
    ${root:+chroot "$root"} env -i PATH="$PATH" HOME="$home" LANG=C.UTF-8 \
        XDG_RUNTIME_DIR="$home/run" XDG_CONFIG_HOME="$home/.config" \
        XDG_DATA_HOME="$home/.local/share" \
        QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 PYTHONUNBUFFERED=1 \
        KAS_TEST="$home/tests/$script" KAS_OUT="$home/out" \
        timeout "${KAS_TIMEOUT:-100}" xvfb-run -w 6 -n "$2" -s "-screen 0 1600x1000x24" \
        krita --nosplash > "$out/$name.log" 2>&1
    cp -r "$real/out/." "$out/" 2>/dev/null
    grep -E "^(ok|not ok|RESULT|Traceback)|Error:" "$out/$name.log"
    grep -q "^RESULT PASS" "$out/$name.log"
}

# Now and then a display does not start in time. That says nothing about the plugin.
run_twice() {
    result=$(run_one "$1" "$((RANDOM % 20000 + 100))")
    if grep -q "could not connect to display" "$out/$(basename "$1" .py).log"; then
        result=$(run_one "$1" "$((RANDOM % 20000 + 100))")
    fi
    echo "$result"
    [[ $result == *"RESULT PASS"* ]]
}

pids=()
for script in "$@"; do
    run_twice "$script" > "$out/$(basename "$script" .py).txt" 2>&1 &
    pids+=($!)
done
failed=0
i=0
for script in "$@"; do
    wait "${pids[$i]}" || failed=1
    cat "$out/$(basename "$script" .py).txt"
    grep -q "^RESULT" "$out/$(basename "$script" .py).txt" \
        || echo "RESULT FAIL $(basename "$script") (did not finish)"
    i=$((i + 1))
done
exit $failed
