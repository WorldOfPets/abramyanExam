#!/usr/bin/env bash
# Package the Linux binary, the per-user installer and an optional .deb.
# Run after scripts/build_linux.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
VERSION="1.7.2"
BIN="$ROOT/release/abramyan-exam-linux-x86_64"
ARCHIVE="$ROOT/release/abramyan-exam-linux-x86_64.tar.gz"
DEB="$ROOT/release/abramyan-exam_${VERSION}_amd64.deb"

if [[ ! -f "$BIN" ]]; then
  echo "Build the binary first: bash scripts/build_linux.sh" >&2
  exit 1
fi

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
install -m 755 "$BIN" "$STAGE/abramyan-exam"
install -m 755 "$ROOT/installer/linux/install-user.sh" "$STAGE/install-user.sh"
install -m 755 "$ROOT/installer/linux/uninstall-user.sh" "$STAGE/uninstall-user.sh"
install -m 644 "$ROOT/app/static/icon.svg" "$STAGE/icon.svg"
install -m 644 "$ROOT/README.md" "$STAGE/README.md"
install -m 644 "$ROOT/release/README.md" "$STAGE/README-USER.md"
install -d "$STAGE/LICENSES"
install -m 644 "$ROOT/app/static/vendor/codemirror/LICENSE" "$STAGE/LICENSES/CodeMirror.txt"
install -m 644 "$ROOT/installer/LICENSES/PyMiniRacer.txt" "$STAGE/LICENSES/PyMiniRacer.txt"
install -m 644 "$ROOT/installer/LICENSES/V8.txt" "$STAGE/LICENSES/V8.txt"
install -m 644 "$ROOT/installer/THIRD-PARTY.md" "$STAGE/LICENSES/THIRD-PARTY.md"
(cd "$STAGE" && sha256sum abramyan-exam > SHA256SUMS)
tar -czf "$ARCHIVE" -C "$STAGE" .

DEB_ROOT="$(mktemp -d)"
trap 'rm -rf "$STAGE" "$DEB_ROOT"' EXIT
install -d "$DEB_ROOT/DEBIAN" \
  "$DEB_ROOT/usr/lib/abramyan-exam" \
  "$DEB_ROOT/usr/bin" \
  "$DEB_ROOT/usr/share/applications" \
  "$DEB_ROOT/usr/share/icons/hicolor/scalable/apps" \
  "$DEB_ROOT/usr/share/doc/abramyan-exam"
install -m 755 "$BIN" "$DEB_ROOT/usr/lib/abramyan-exam/abramyan-exam"
ln -s ../lib/abramyan-exam/abramyan-exam "$DEB_ROOT/usr/bin/abramyan-exam"
install -m 644 "$ROOT/app/static/icon.svg" "$DEB_ROOT/usr/share/icons/hicolor/scalable/apps/abramyan-exam.svg"
install -m 644 "$ROOT/installer/THIRD-PARTY.md" "$DEB_ROOT/usr/share/doc/abramyan-exam/THIRD-PARTY.md"
install -m 644 "$ROOT/release/README.md" "$DEB_ROOT/usr/share/doc/abramyan-exam/README-USER.md"
install -m 644 "$ROOT/app/static/vendor/codemirror/LICENSE" "$DEB_ROOT/usr/share/doc/abramyan-exam/CodeMirror.txt"
install -m 644 "$ROOT/installer/LICENSES/PyMiniRacer.txt" "$DEB_ROOT/usr/share/doc/abramyan-exam/PyMiniRacer.txt"
install -m 644 "$ROOT/installer/LICENSES/V8.txt" "$DEB_ROOT/usr/share/doc/abramyan-exam/V8.txt"
cat > "$DEB_ROOT/usr/share/applications/abramyan-exam.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Экзамен
Comment=Экзамены Абрамяна, CodeWars и Kaggle в защищённом окне
Exec=/usr/bin/abramyan-exam
Icon=abramyan-exam
Terminal=false
Categories=Education;Development;
StartupNotify=true
EOF
cat > "$DEB_ROOT/DEBIAN/control" <<EOF
Package: abramyan-exam
Version: ${VERSION}
Section: education
Priority: optional
Architecture: amd64
Maintainer: abramyanExam
Depends: libc6 (>= 2.35)
Recommends: chromium | google-chrome-stable | microsoft-edge-stable | firefox-esr | firefox
Description: Protected desktop exams for Abramyan, CodeWars and Kaggle tasks
 A local Python exam application with three offline task packs, a 30, 60 or
 90 minute timer, hidden tests, and a native kiosk guard for Windows and Linux.
EOF
mkdir -p "$ROOT/release"
dpkg-deb --build --root-owner-group "$DEB_ROOT" "$DEB" >/dev/null

(cd "$ROOT/release" && sha256sum "$(basename "$ARCHIVE")" "$(basename "$DEB")" > SHA256SUMS-release)
echo "==> $ARCHIVE"
ls -lh "$ARCHIVE"
echo "==> $DEB"
ls -lh "$DEB"
echo "==> SHA256"
cat "$ROOT/release/SHA256SUMS-release"
