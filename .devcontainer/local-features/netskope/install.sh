#!/bin/bash
set -euo pipefail

# Cette feature tourne AU BUILD (en root). Elle pré-installe tout ce qui est
# cacheable et non-runtime pour l'installeur Netskope (STAgent.run) :
#   - dépendances apt du client en mode --cli, source unique (le script livré
#     n'installe rien) :
#       * libnss3  : certutil (inclus au client) lie la pile NSS — preuve ELF ;
#       * iptables : le démon stAgentSvc pilote des règles nat/mangle.
#     Pas de pile GUI (libgtk-3, webkit2gtk, appindicator) : seul stAgentUI
#     la lie, inutilisable en --cli (soname webkit 4.0 absente de trixie,
#     aucune session graphique). Pas de netcat-openbsd (rien n'utilise nc) ni
#     de faux paquets dpkg (contrôles embarqués = mode GUI, sauté par --cli).
#   - enroll.sh et install-client-netskope.sh livrés dans /usr/local/share/netskope/
# L'enrôlement et le démarrage du service restent au runtime (postAttachCommand),
# car ils requièrent systemd PID 1, le réseau vivant et l'email utilisateur.

# Proxy explicite : Netskope n'est pas encore actif pendant le build.
PROXY="http://proxy-cloud.imsa.msanet:8080"
export http_proxy="$PROXY" https_proxy="$PROXY" HTTP_PROXY="$PROXY" HTTPS_PROXY="$PROXY"
export NO_PROXY="localhost,127.0.0.1,.msanet" no_proxy="localhost,127.0.0.1,.msanet"

# apt ne lit pas HTTP_PROXY : configurer explicitement.
printf 'Acquire::http::Proxy "%s";\nAcquire::https::Proxy "%s";\n' "$PROXY" "$PROXY" \
    > /etc/apt/apt.conf.d/99proxy

apt-get update -qq
apt-get install -y --no-install-recommends libnss3 iptables libpam-systemd

# libnss3 : certutil (inclus au client) lie la pile NSS.
# iptables : le démon stAgentSvc pilote des règles nat/mangle.
# libpam-systemd : le `su` de l'installeur Netskope démarre le gestionnaire
#   utilisateur à la demande (pam_systemd) pour son service tray — dépendance
#   que le flux précédent tirait par accident (recommandés de la pile GUI
#   installés à l'enrôlement) et que le nettoyage a retirée.

# Nettoyage : ne pas laisser le proxy apt ni les listes dans l'image.
rm -f /etc/apt/apt.conf.d/99proxy
apt-get clean && rm -rf /var/lib/apt/lists/*

install -D -m 755 "$(dirname "$0")/enroll.sh" /usr/local/share/netskope/enroll.sh
install -D -m 755 "$(dirname "$0")/install-client-netskope.sh" \
    /usr/local/share/netskope/install-client-netskope.sh
