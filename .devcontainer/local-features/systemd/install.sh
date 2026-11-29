#!/bin/bash
set -e

apt-get update && apt-get install -y --no-install-recommends \
    systemd-sysv dbus \
&& apt-get clean && rm -rf /var/lib/apt/lists/*

# Retire les units qui ne fonctionnent pas en container
rm -f \
    /lib/systemd/system/multi-user.target.wants/* \
    /etc/systemd/system/*.wants/* \
    /lib/systemd/system/local-fs.target.wants/* \
    /lib/systemd/system/sockets.target.wants/*udev* \
    /lib/systemd/system/sockets.target.wants/*initctl* \
    /lib/systemd/system/sysinit.target.wants/systemd-tmpfiles-setup* \
    /lib/systemd/system/systemd-update-utmp* || true

# Réactive systemd-logind, retiré par le nettoyage générique ci-dessus : c'est
# lui qui démarre les gestionnaires utilisateur (user@<uid>) pour les sessions
# PAM (pam_systemd). Sans lui, « Failed to connect to user scope bus » dès
# qu'un outil tente systemctl --user (installeur Netskope : service tray).
ln -sf /lib/systemd/system/systemd-logind.service \
    /etc/systemd/system/multi-user.target.wants/systemd-logind.service
