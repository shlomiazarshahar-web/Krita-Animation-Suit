#!/bin/bash
# The mounts of the chroot. They are lost when the container restarts, so run.sh repeats this.
mkdir -p /work /opt/ten/work /opt/ten/tmp/.X11-unix /tmp/.X11-unix
for m in proc dev work tmp/.X11-unix; do
    mountpoint -q /opt/ten/$m || mount --rbind /$m /opt/ten/$m
done
