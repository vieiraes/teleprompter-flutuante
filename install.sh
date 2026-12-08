#!/usr/bin/env bash
# Instala o Teleprompter Flutuante para o usuário atual, sem sudo:
#   - executável em ~/.local/bin/teleprompter-flutuante
#   - atalho no menu de aplicativos
# Uso:  ./install.sh            (compila se ainda não existir dist/teleprompter-flutuante)
#       ./install.sh --remove
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin/teleprompter-flutuante"
DESKTOP="$HOME/.local/share/applications/teleprompter-flutuante.desktop"

if [[ "${1:-}" == "--remove" ]]; then
  rm -f "$BIN" "$DESKTOP"
  update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
  echo "Teleprompter Flutuante removido. (Configuração mantida em ~/.config/teleprompter-flutuante)"
  exit 0
fi

if [[ ! -x "$DIR/dist/teleprompter-flutuante" ]]; then
  echo "Compilando (primeira vez demora alguns minutos)..."
  (cd "$DIR" && uv run --group build build.py)
fi

mkdir -p "$(dirname "$BIN")" "$(dirname "$DESKTOP")"
install -m 755 "$DIR/dist/teleprompter-flutuante" "$BIN"

cat > "$DESKTOP" <<DESK
[Desktop Entry]
Type=Application
Name=Teleprompter Flutuante
Comment=Texto rolando numa faixa abaixo da webcam, escondida do compartilhamento de tela
Exec=$BIN %f
Icon=accessories-text-editor
Terminal=false
Categories=AudioVideo;Utility;
MimeType=text/plain;
Keywords=teleprompter;prompter;texto;live;meet;obs;
StartupWMClass=teleprompter-flutuante
DESK

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Instalado! Procure por \"Teleprompter Flutuante\" no menu de aplicativos ou rode: teleprompter-flutuante arquivo.txt"
