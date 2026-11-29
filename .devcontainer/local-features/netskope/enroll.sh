#!/bin/bash
set -euo pipefail

# Lancé par la postAttachCommand de la feature netskope : (re)démarre le client
# Netskope s'il est déjà installé, sinon l'installe et l'enrôle via le portage
# Debian trixie du script amont, livré au build dans /usr/local/share/netskope/.

# Le script télécharge STAgent.run dans le répertoire courant : on l'exécute
# dans un dossier temporaire supprimé à la sortie.
trap 'rm -rf "${_WORKDIR:-}"' EXIT

# Linger : systemd démarre user@<uid> au boot, donc le service utilisateur
# stagentapp (stAgentApp). Sans lui, stAgentSvc tourne mais sans session active
# (« Failed to get Active User Session ID ») : aucun steering, rien ne sort.
# Le rebuild semblait marcher car le `su` de l'installeur ouvrait cette session,
# perdue au stop du conteneur.
sudo loginctl enable-linger "$USER"

if systemctl cat stagentd.service &>/dev/null; then
    # Le client Netskope est déjà installé (il persiste dans le conteneur entre les
    # réouvertures). À la réouverture, systemd vient de rebooter : le service peut ne
    # pas encore être actif. On le (re)démarre et on attend son activation AU LIEU de
    # conclure à tort qu'il faut ré-enrôler (ce qui redemandait l'email à chaque fois).
    sudo systemctl enable --now stagentd &>/dev/null || true
    for _i in $(seq 1 30); do
        systemctl is-active --quiet stagentd && break
        sleep 1
    done
    if systemctl is-active --quiet stagentd; then
        echo "==> Client Netskope déjà actif."
    else
        echo "==> Attention : client Netskope installé mais non actif après 30s."
    fi
else
    echo "==> Installation du client Netskope en cours..."
    export HTTP_PROXY="http://proxy-cloud.imsa.msanet:8080"
    export HTTPS_PROXY="http://proxy-cloud.imsa.msanet:8080"
    export NO_PROXY="localhost,127.0.0.1,.msanet"

    if [ -z "${PROXY_EMAIL:-}" ]; then
        read -r -t 120 -p "Adresse email (Netskope) : " PROXY_EMAIL \
            || { echo "Timeout — relancer avec PROXY_EMAIL=... $0"; exit 1; }
    fi

    # Les deps apt du client --cli (libnss3, iptables, libpam-systemd) sont
    # pré-installées AU BUILD par install.sh de cette feature : le script livré
    # n'installe rien et ne touche pas à la conf apt au runtime.
    _WORKDIR=$(mktemp -d)
    cd "$_WORKDIR"
    # </dev/null : évite que les process background de STAgent.run héritent d'un
    # fd ouvert (stdin) et empêchent bash de quitter.
    bash /usr/local/share/netskope/install-client-netskope.sh -e "$PROXY_EMAIL" </dev/null
    echo "==> Client Netskope installé."
fi
