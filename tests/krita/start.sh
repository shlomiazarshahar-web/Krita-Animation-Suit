#!/bin/bash
# start.sh 5|6 [keep] : copies the plugin into a test profile and (re)starts that Krita.
# With "keep" it starts the plugin that is installed there, as after test_update.py.
v=$1; here=$(cd "$(dirname "$0")" && pwd); root=$here/../..
H=/work/h$v; D=$((85 + v)); P=""
"$here/mounts.sh"
[ $v = 6 ] && P="chroot /opt/ten"
for p in $(pgrep -x krita); do
    tr '\0' '\n' 2>/dev/null < /proc/$p/environ | grep -qx "HOME=$H" || continue
    kill $p
    # A new Krita exits at once if the old one is still closing.
    for i in $(seq 100); do kill -0 $p 2>/dev/null || break; sleep 0.1; done
done
S=$H/.local/share/krita; mkdir -p $S/pykrita $S/actions $H/.config
rm -f $H/out.txt $H/cmd.py
# The last run's autosave opens a recovery dialog, which takes the focus.
rm -f $H/krita-*-autosave.kra $H/.krita-*-autosave.kra /tmp/.krita-*-autosave.kra
if [ "$2" != keep ]; then
    rm -rf $S/pykrita/animator_tools
    cp -r $root/animator_tools $root/animator_tools.desktop $here/probe $here/probe.desktop $S/pykrita/
    cp $root/actions/*.action $S/actions/
fi
grep -q '^\[python\]' $H/.config/kritarc 2>/dev/null ||
    printf '[python]\nenable_animator_tools=true\nenable_probe=true\n' >> $H/.config/kritarc
if ! pgrep -f "Xvfb :$D " > /dev/null; then
    rm -f /tmp/.X$D-lock /tmp/.X11-unix/X$D
    setsid Xvfb :$D -screen 0 1600x1000x24 > /dev/null 2>&1 &
    sleep 1.5
    DISPLAY=:$D setsid openbox > /dev/null 2>&1 &
fi
sleep 1
setsid $P env HOME=$H XDG_CONFIG_HOME=$H/.config XDG_DATA_HOME=$H/.local/share \
    XDG_RUNTIME_DIR=/tmp DISPLAY=:$D LIBGL_ALWAYS_SOFTWARE=1 QT_QPA_PLATFORM=xcb \
    dbus-run-session krita --nosplash > /work/log$v 2>&1 &
# Wait until the plugins run.
echo 'print("ready")' > /work/ready.py
"$here/exec.sh" $v /work/ready.py 40
