#!/usr/bin/env bash
# Remove the per-user Linux installation. User data in exam-data is preserved.
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_HOME="${XDG_BIN_HOME:-$HOME/.local/bin}"
APP_DIR="$DATA_HOME/abramyan-exam"
APPLICATIONS="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"

rm -f "$BIN_HOME/abramyan-exam"
rm -f "$APPLICATIONS/abramyan-exam.desktop"
rm -f "$ICON_DIR/abramyan-exam.svg"
rm -rf "$APP_DIR"
echo "Приложение удалено. Результаты сохранены в:"
echo "  ${XDG_DATA_HOME:-$HOME/.local/share}/abramyan-exam-data"
