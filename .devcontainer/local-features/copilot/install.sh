#!/bin/bash
set -e

# bash -s + pipefail : si curl échoue, le build casse au lieu de passer sans copilot.
su - "$_REMOTE_USER" -c 'bash -s' <<'EOF'
set -euo pipefail
export HTTP_PROXY="http://proxy-cloud.imsa.msanet:8080" HTTPS_PROXY="http://proxy-cloud.imsa.msanet:8080"
curl -fsSL https://gh.io/copilot-install | bash
EOF
