#!/usr/bin/env bash
# Per-user Linux installer. No root and no system directories.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_SOURCE="${1:-$HERE/abramyan-exam}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_HOME="${XDG_BIN_HOME:-$HOME/.local/bin}"
APP_DIR="$DATA_HOME/abramyan-exam"
APPLICATIONS="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"

if [[ ! -f "$BIN_SOURCE" ]]; then
  echo "Не найден бинарник: $BIN_SOURCE" >&2
  echo "Запустите installer из распакованного архива." >&2
  exit 1
fi

install -d "$APP_DIR" "$BIN_HOME" "$APPLICATIONS" "$ICON_DIR"
install -m 755 "$BIN_SOURCE" "$APP_DIR/abramyan-exam"
cat > "$BIN_HOME/abramyan-exam" <<EOF
#!/usr/bin/env bash
export EXAM_DATA_DIR="\${EXAM_DATA_DIR:-\${XDG_DATA_HOME:-\$HOME/.local/share}/abramyan-exam-data}"
exec "$APP_DIR/abramyan-exam" "\$@"
EOF
chmod 755 "$BIN_HOME/abramyan-exam"

if [[ -f "$HERE/icon.svg" ]]; then
  install -m 644 "$HERE/icon.svg" "$ICON_DIR/abramyan-exam.svg"
fi

cat > "$APPLICATIONS/abramyan-exam.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Экзамен
Comment=Экзамены Абрамяна, CodeWars и Kaggle в защищённом окне
Exec=$BIN_HOME/abramyan-exam
Icon=abramyan-exam
Terminal=false
Categories=Education;Development;
StartupNotify=true
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPLICATIONS" >/dev/null 2>&1 || true
fi

echo "Установлено:"
echo "  приложение: $APP_DIR/abramyan-exam"
echo "  команда:    $BIN_HOME/abramyan-exam"
echo "  ярлык:      $APPLICATIONS/abramyan-exam.desktop"
echo "  данные:     ${XDG_DATA_HOME:-$HOME/.local/share}/abramyan-exam-data"
if ! printf '%s' ":$PATH:" | grep -q ":$BIN_HOME:"; then
  echo
  echo "Добавьте $BIN_HOME в PATH или запускайте $BIN_HOME/abramyan-exam напрямую."
fi
