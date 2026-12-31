#!/bin/bash
PKG="hardware-monitor-linux_1.0_all"
mkdir -p "$PKG/DEBIAN" "$PKG/usr/local/bin" "$PKG/usr/share/applications"
cp monitor_hardware.py "$PKG/usr/local/bin/hardware-monitor"
chmod 755 "$PKG/usr/local/bin/hardware-monitor"
cat << 'CTRL' > "$PKG/DEBIAN/control"
Package: hardware-monitor-linux
Version: 1.0
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-tk, wmctrl
Maintainer: GabViana
Description: Monitor de Hardware e Logger CSV leve com Modo Gamer flutuante para Linux.
CTRL
cat << 'DESK' > "$PKG/usr/share/applications/hardware-monitor.desktop"
[Desktop Entry]
Name=Hardware Monitor & Logger
Comment=Monitora CPU, GPU, RAM e SSD em tempo real com Modo Gamer e Logs CSV
Exec=/usr/local/bin/hardware-monitor
Icon=utilities-system-monitor
Terminal=false
Type=Application
Categories=System;Monitor;
DESK
dpkg-deb --build "$PKG"
rm -rf "$PKG"
echo "✔ Pacote pronto para venda/distribuição gerado: ${PKG}.deb"
