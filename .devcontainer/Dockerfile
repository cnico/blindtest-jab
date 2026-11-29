ARG IMAGE_NAME=mcr.microsoft.com/devcontainers/base
ARG VARIANT=trixie
# Un seul Dockerfile pour les deux variantes : devcontainer.json choisit l'étape
# via "build.target" ("base" ou "systemd").
FROM ${IMAGE_NAME}:${VARIANT} AS base

#Arguments pour la configuration de l'image (utilisateur, versions des outils)
ARG USERNAME
ARG PYTHON_VERSION=3.13

# Certificats CA personnalisés (couche stable, mise en cache efficace).
# curl/ca-certificates peuvent manquer sur l'image de base (ex. markdown : base:trixie),
# on les installe donc explicitement. -f : échouer si le portail renvoie une page
# d'erreur au lieu du certificat (sinon on écrirait du HTML dans le .crt sans le voir).
RUN apt-get update -qq \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && mkdir -p /usr/local/share/ca-certificates \
    && curl -fksS https://portail.ul.agora.msanet/public_files/caadmin-netskope-com.crt \
       -o /usr/local/share/ca-certificates/caadmin-netskope-com.crt \
    && update-ca-certificates \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

COPY --chown=${USERNAME}:${USERNAME} vibe/ /home/${USERNAME}/.vibe/

# Python via uv — version Python épinglée (PYTHON_VERSION) ; uv, lui, suit :latest (non épinglé)
# Par défaut uv télécharge son Python : certaines images n'ont qu'un Python Debian
# tronqué (java : python3-minimal, sans shutil). La spec python passe "only-system"
# pour réutiliser celui de l'image (un seul Python). --seed : pip dans le venv,
# sinon `pip install` viserait le Python de l'image alors que `python` est le venv.
ARG UV_PYTHON_PREFERENCE=only-managed
USER root
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/

USER ${USERNAME}
RUN /usr/local/bin/uv venv --seed --python ${PYTHON_VERSION} --system-certs /home/${USERNAME}/.venv && \
    /usr/local/bin/uv cache clean

ENV PATH="/home/${USERNAME}/.venv/bin:$PATH"

# Variante systemd : systemd en PID 1 (doit tourner en root).
FROM base AS systemd
USER root
ENTRYPOINT ["/lib/systemd/systemd"]
