#!/bin/bash
set -e

# Installeur officiel V2 (binaire dans ~/.opencode/bin), lié dans ~/.local/bin
# (déjà au PATH via remoteEnv). bash -s + pipefail : si curl échoue, le build casse.
su - "$_REMOTE_USER" -c 'bash -s' <<'SCRIPT'
set -euo pipefail
export HTTP_PROXY="http://proxy-cloud.imsa.msanet:8080" HTTPS_PROXY="http://proxy-cloud.imsa.msanet:8080"
curl -fsSL https://opencode.ai/v2/install | bash -s -- --no-modify-path
mkdir -p ~/.local/bin ~/.config/opencode
ln -sf ~/.opencode/bin/opencode ~/.local/bin/opencode
SCRIPT

install -m 644 -o "$_REMOTE_USER" -g "$_REMOTE_USER" opencode.jsonc \
    "$(getent passwd "$_REMOTE_USER" | cut -d: -f6)/.config/opencode/opencode.jsonc"
