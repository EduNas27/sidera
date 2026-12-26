#!/usr/bin/env bash
# Põe o Constelação no menu, só para o seu usuário (sem sudo). ./instalar.sh --remover desfaz.
set -euo pipefail
aqui="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
dados="${XDG_DATA_HOME:-$HOME/.local/share}"; bin="$HOME/.local/bin/constelacao"
lanc="$dados/applications/local.sidera.Constelacao.desktop"; icone="$dados/icons/hicolor/scalable/apps/local.sidera.Constelacao.svg"
if [[ ${1:-} = --remover ]]; then
  systemctl --user disable --now constelacao-registro.service 2>/dev/null || true
  rm -f -- "$bin" "$lanc" "$icone" "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/constelacao-registro.service"
  systemctl --user daemon-reload || true
  echo "Removido. O histórico ficou em ${XDG_STATE_HOME:-$HOME/.local/state}/constelacao."; exit 0
fi
python3 - <<'P' || { echo "Falta algum pacote: sudo dnf install python3-gobject python3-cairo python3-pillow gtk4 libadwaita" >&2; exit 1; }
import gi, cairo, PIL
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
P
if [[ -e $bin && ! -L $bin ]]; then echo "$bin já existe e não é um link: não vou trocar." >&2; exit 1; fi
mkdir -p "$(dirname "$bin")" "$(dirname "$lanc")" "$(dirname "$icone")"
ln -sfn "$aqui/constelacao.py" "$bin"
sed "s|@BIN@|$bin|g" "$aqui/aplicativos/local.sidera.Constelacao.desktop" > "$lanc"
install -m644 "$aqui/aplicativos/local.sidera.Constelacao.svg" "$icone"
command -v update-desktop-database >/dev/null && update-desktop-database "$dados/applications" || true
echo "Pronto: Constelação no menu, e 'constelacao' ou 'constelacao terminal' no terminal."
