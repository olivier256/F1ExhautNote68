#!/bin/sh
# Construit BlastEm v1.0.0 instrumenté pour la Mega Drive, dans blastem/src.
#   1. télécharge les sources officielles (www.retrodev.com) ;
#   2. applique les patches de blastem/patches (capture PPM, mesures) ;
#   3. compile avec le 68000 interprété (NEW_CORE=1), le même cœur que sur
#      un Mac ARM : les mesures sont identiques d'une machine à l'autre.
# Résultat : blastem/blastem, un relais vers blastem/src/blastem. Pas de lien
# symbolique : sur macOS, BlastEm cherche rom.db et default.cfg à côté du
# chemin par lequel on l'a lancé, sans suivre les liens.
set -e
cd "$(dirname "$0")"
if [ ! -d src ]; then
    curl -sL -o v1.0.0.tar.gz https://www.retrodev.com/repos/blastem/archive/v1.0.0.tar.gz
    mkdir src
    tar -xzf v1.0.0.tar.gz -C src --strip-components=1
    rm v1.0.0.tar.gz
    (cd src && for p in ../patches/*.patch; do patch -p1 < "$p"; done)
fi
make -C src -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)" NEW_CORE=1 blastem
rm -f blastem
printf '#!/bin/sh\nexec "$(dirname "$0")/src/blastem" "$@"\n' > blastem
chmod +x blastem
echo "BlastEm instrumenté : blastem/blastem"
