#!/usr/bin/env bash
# Roda um comando no contêiner das ferramentas da ISO, na conta de quem chama (sem administrador do PC).
# Uso: conteiner.sh <comando…>   SIDERA_MEMORIA=3g e SIDERA_NUCLEOS=0-3 limitam o uso (com VMs abertas).   A obra fica no volume "sidera-iso-obra" (/obra); o projeto em /projeto (só leitura).
set -euo pipefail
IMAGEM=localhost/sidera-iso-ferramentas:${SIDERA_FEDORA:-45}
raiz="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$raiz/saida"
exec podman run --rm ${SIDERA_NOME:+--name "$SIDERA_NOME"} ${SIDERA_COMPACTAR:+-e "SIDERA_COMPACTAR=$SIDERA_COMPACTAR"} ${SIDERA_MEMORIA:+--memory "$SIDERA_MEMORIA" --memory-swap "$SIDERA_MEMORIA"} --cap-add=all --security-opt label=disable --security-opt seccomp=unconfined \
    --security-opt unmask=ALL -v sidera-iso-obra:/obra -v "$raiz:/projeto:ro" -v "$raiz/saida:/saida" \
    ${SIDERA_MONTAR:+-v "$SIDERA_MONTAR"} "$IMAGEM" ${SIDERA_NUCLEOS:+taskset -c "$SIDERA_NUCLEOS"} "$@"
