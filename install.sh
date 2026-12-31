#!/bin/bash
echo "Instalando dependências..."
sudo apt update && sudo apt install -y python3-tk wmctrl
sudo cp monitor_hardware.py /usr/local/bin/hardware-monitor
sudo chmod +x /usr/local/bin/hardware-monitor
cat << 'DESK' | sudo tee /usr/share/applications/hardware-monitor.desktop > /dev/null
[Desktop Entry]
Name=Hardware Monitor & Logger
Comment=Monitora CPU, GPU, RAM e SSD em tempo real com Modo Gamer e Logs CSV
Exec=/usr/local/bin/hardware-monitor
Icon=utilities-system-monitor
Terminal=false
Type=Application
Categories=System;Monitor;
DESK
echo "✔ Instalação concluída! Procure por 'Hardware Monitor' no menu de aplicativos."
