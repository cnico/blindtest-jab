#!/bin/bash
set -euo pipefail

# Installeur du client Netskope pour le CONTENEUR Debian trixie de la
# variante systemd — toujours en mode headless --cli. Périmètre délibérément
# étroit : ce n'est PAS un script standalone.
#   - les deps apt vivent au build (install.sh de la feature : libnss3 pour
#     certutil, iptables pour le démon, libpam-systemd pour le `su` de
#     l'installeur) — ce script n'installe rien et ne
#     touche pas à la conf apt ;
#   - pas de pile GUI : seul stAgentUI en dépend, inutilisable en --cli
#     (soname libwebkit2gtk-4.0 absente de trixie, aucune session graphique) ;
#   - exécuté par enroll.sh (postAttachCommand) dans un dossier temporaire.
# Origine : portage du script public du portail iMSA
# (portail.ul.agora.msanet/public_files/install-client-netskope.sh), copie
# figée — l'organisation et la clé d'enrôlement ci-dessous ne suivent plus le
# portail. À terme, ce portage y sera publié et récupéré par curl comme avant.
# Regressions : tests/06-netskope-script.bats (TEST_DOCKER=1).

# Fonction d'affichage de l'usage en cas d'erreur
usage() {
    echo "Usage: $0 -e email@imsa.msa.fr"
    exit 1
}

# Vérifier si aucun argument n'est fourni
if [[ $# -eq 0 ]]; then
    usage
fi

# Initialiser une variable pour stocker l'email
email=""

# Lire les arguments avec getopts
while getopts "e:" opt; do
    case $opt in
        e)
            email="$OPTARG"
            ;;
        *)
            usage
            ;;
    esac
done

# Vérifier que l'email a bien été fourni
if [[ -z "$email" ]]; then
    echo "Erreur: L'option -e est obligatoire."
    usage
fi

# Vérifier si l'email est au bon format (finissant par .msa.fr)
if [[ ! "$email" =~ ^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.msa\.fr$ ]]; then
    echo "Erreur: L'email fourni n'est pas valide ou ne se termine pas par .msa.fr"
    exit 1
fi

# Afficher un message de succès
echo "Email valide: $email"

# Garde-fou : conteneur Debian trixie uniquement. Sur toute autre
# distribution, refuser AVANT toute action système.
. /etc/os-release
if [ "${ID:-}" != debian ] || [ "${VERSION_CODENAME:-}" != trixie ]; then
    echo "Erreur : ce script est prévu pour le conteneur Debian trixie (détecté : ${PRETTY_NAME:-inconnu})."
    exit 1
fi

# Réseau iMSA requis pour le téléchargement du client et l'enrôlement.
# /dev/tcp (bash pur) : aucune dépendance, et le conteneur n'installe rien.
if timeout 2 bash -c 'exec 3<>/dev/tcp/proxy-cloud.imsa.msanet/8080' 2>/dev/null; then
    echo "Réseau iMSA joignable :)."
else
    echo "Erreur : réseau iMSA requis (proxy-cloud injoignable) — VPN ou sur site."
    exit 1
fi

echo "Installation du client netskope"
# -f : une erreur HTTP échoue ici au lieu d'écrire une page HTML exécutée
# ensuite en root. TLS vérifié : la CA Netskope est dans le magasin système.
curl -fS --progress-bar https://download-csegura.eu.goskope.com/dlr/linux/get -o STAgent.run
chmod +x STAgent.run

run_Netskope() {
    local reversed_ascii_string="941018420115946525755599201793565899965350500135751545750599999900179"
    local lengths="23222222222322222222322222223232"
    local authentification=""
    local pos=0

    ascii_string=$(echo "$reversed_ascii_string" | rev)

    for (( i=0; i<${#lengths}; i++ )); do
        len=${lengths:i:1}
        ascii_code=${ascii_string:pos:len}
        pos=$((pos + len))

        authentification+=$(printf "\\$(printf "%03o" "$ascii_code")")
    done

    local reversed_ascii_string2="00120165011473794879631175157589795884"
    local lengths2="22222223222223233"
    local organization=""
    local pos2=0

    ascii_string2=$(echo "$reversed_ascii_string2" | rev)

    for (( i=0; i<${#lengths2}; i++ )); do
        len=${lengths2:i:1}
        ascii_code2=${ascii_string2:pos2:len}
        pos2=$((pos2 + len))

        organization+=$(printf "\\$(printf "%03o" "$ascii_code2")")
    done

    # --cli : mode headless du conteneur — sans lui, STAgent attend un GUI.
    # NB : le service tray utilisateur amont (systemctl --user stagentapp)
    # réussit silencieusement — son `su` démarre le gestionnaire utilisateur
    # à la demande (pam_systemd via libpam-systemd au build + systemd-logind
    # réactivé au boot par la feature systemd).
    sudo ./STAgent.run --cli -H msa.eu.goskope.com -o $organization -m $email -a $authentification

}

run_Netskope

# Suppression du fichier d'installation téléchargé par ce script
rm ./STAgent.run

# L'activation du client Netskope est à coupler à la désactivation de l'accès au proxy explicite via les variables d'environnement par défaut du conteneur pour éviter la double proxification.

# Ajouts idempotents : une relance (enrôlement interrompu) ne duplique rien.
if ! grep -qx 'http_proxy=' /etc/environment 2>/dev/null; then
    sudo sh -c 'printf "%s\n" "" "# Proxy Netskope désactivé car on passe par le client netskope : service stagentd.service" "http_proxy=" "https_proxy=" "HTTP_PROXY=" "HTTPS_PROXY=" >> /etc/environment'
    echo "Fichier /etc/environment mis à jour"
fi

# grep -v ^PATH= : /etc/environment peut figer un PATH qui écraserait celui du
# shell (~/.local/bin, remoteEnv, VS Code) au moment du source.
_source_line='source <(grep -v ^PATH= /etc/environment)'
if ! grep -qxF "$_source_line" ~/.bashrc 2>/dev/null; then
    printf '%s\n' "" "# Activation des variables d'environnement pour passer par le client netskope installé" "$_source_line" >> ~/.bashrc
    echo "Fichier ~/.bashrc mis à jour"
fi

echo "Installation du client netskope terminée avec succès."
