#!/bin/bash
set -euo pipefail

# Le proxy-cloud bloque claude.ai (403), donc claude.ai/install.sh est inaccessible.
# downloads.claude.ai, d'où cet installeur tire le binaire, passe : on reproduit
# son flux (dernière version, checksum du manifest, puis `claude install`).
su - "$_REMOTE_USER" -c 'bash -s' <<'EOF'
set -euo pipefail
export HTTP_PROXY="http://proxy-cloud.imsa.msanet:8080" HTTPS_PROXY="http://proxy-cloud.imsa.msanet:8080"
BASE=https://downloads.claude.ai/claude-code-releases
case "$(uname -m)" in
    x86_64)  p=linux-x64 ;;
    aarch64) p=linux-arm64 ;;
    *) echo "Architecture non supportée : $(uname -m)" >&2; exit 1 ;;
esac
v=$(curl -fsSL "$BASE/latest")
sum=$(curl -fsSL "$BASE/$v/manifest.json" | tr -d '\n ' | grep -o "\"$p\":{[^}]*" | grep -o '[a-f0-9]\{64\}')
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
curl -fsSL -o "$tmp" "$BASE/$v/$p/claude"
echo "$sum  $tmp" | sha256sum -c -
chmod +x "$tmp"
"$tmp" install
EOF
