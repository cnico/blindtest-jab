#!/bin/bash
set -e

# uv est installé dans le Dockerfile à /usr/local/bin/uv
su - "$_REMOTE_USER" -c 'export HTTP_PROXY="http://proxy-cloud.imsa.msanet:8080" && export HTTPS_PROXY="http://proxy-cloud.imsa.msanet:8080" && /usr/local/bin/uv tool install mistral-vibe --system-certs && /usr/local/bin/uv cache clean'
