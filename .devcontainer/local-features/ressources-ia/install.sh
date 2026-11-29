#!/bin/bash
set -euo pipefail

# npm passe par le proxy-cloud et le Node de la feature node (dependsOn).
ENV='export HTTP_PROXY=http://proxy-cloud.imsa.msanet:8080 HTTPS_PROXY=http://proxy-cloud.imsa.msanet:8080
export NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/caadmin-netskope-com.crt
export PATH=/usr/local/share/nvm/current/bin:$PATH'
eval "$ENV"

# CLI OpenSpec, dernière version publiée au moment du build.
npm install -g --no-fund --no-audit @fission-ai/openspec

# OpenCode : superpowers et ponytail (plugin V2 natif depuis 5.0.0) ajoutés à la
# clé « plugins » et téléchargés dès le build : au premier lancement, OpenCode
# n'attend que 5 s leur activation (`auth login` échouait). Version de ponytail
# épinglée : sans elle, OpenCode reprend un « latest » resté dans son cache.
su - "$_REMOTE_USER" -c "set -e; $ENV"'
~/.local/bin/opencode plugin add "superpowers@git+https://github.com/obra/superpowers.git" </dev/null
~/.local/bin/opencode plugin add "@dietrichgebert/ponytail@5.3.2" </dev/null'

# Claude Code (variante systemd) : plugins installés au build, l'installation
# automatique depuis .claude/settings.json ne se faisant pas dans le conteneur.
su - "$_REMOTE_USER" -c "$ENV"'
claude=~/.local/bin/claude
[ -x "$claude" ] || exit 0
"$claude" plugin marketplace add anthropics/claude-plugins-official
"$claude" plugin install superpowers@claude-plugins-official
"$claude" plugin marketplace add DietrichGebert/ponytail
"$claude" plugin install ponytail@ponytail'
