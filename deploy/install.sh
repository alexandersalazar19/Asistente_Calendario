#!/usr/bin/env bash
# instala los servicios de systemd usando la carpeta actual del proyecto
set -e
projectDir="$(cd "$(dirname "$0")/.." && pwd)"
runUser="${SUDO_USER:-$USER}"

for name in asistente-calendario asistente-calendario-web; do
    sed -e "s|__USER__|$runUser|g" -e "s|__DIR__|$projectDir|g" "$projectDir/deploy/$name.service" \
        | sudo tee "/etc/systemd/system/$name.service" > /dev/null
done

sudo systemctl daemon-reload
sudo systemctl enable --now asistente-calendario asistente-calendario-web
echo "servicios instalados y encendidos"