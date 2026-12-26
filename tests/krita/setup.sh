#!/bin/bash
# Installs both Kritas on an Ubuntu 24.04 machine. Run as root. Takes about 10 minutes.
# Qt 5: Krita 5.2.2 from Ubuntu 24.04. Qt 6: Krita 6.0.5 from Ubuntu "tenacious" in a chroot.
set -e
apt-get update
apt-get install -y krita ffmpeg python3-pyqt5 dbus-x11 xvfb openbox xdotool imagemagick x11-xkb-utils debootstrap
R=/opt/ten
[ -e /usr/share/debootstrap/scripts/tenacious ] || ln -s gutsy /usr/share/debootstrap/scripts/tenacious
[ -d $R/etc ] || debootstrap --variant=minbase tenacious $R http://archive.ubuntu.com/ubuntu
echo "deb http://archive.ubuntu.com/ubuntu tenacious main universe" > $R/etc/apt/sources.list
cp /etc/resolv.conf $R/etc/
env | grep -i _proxy | sed 's/^/export /' > /tmp/proxy.sh || true
"$(dirname "$0")/mounts.sh"
cp /tmp/proxy.sh $R/tmp/
chroot $R bash -c '. /tmp/proxy.sh; apt-get update; DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends krita ffmpeg python3-pyqt6 openbox xvfb xauth libgl1-mesa-dri fonts-dejavu-core dbus-x11'
