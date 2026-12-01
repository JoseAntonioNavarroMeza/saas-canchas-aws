#!/usr/bin/env bash
# Preparación de la instancia EC2 (Amazon Linux 2023). Ejecutar con sudo, revisando cada paso.
set -euo pipefail

dnf install -y python3.12 python3.12-pip nginx git postgresql16
# Usuario de ejecución SIN privilegios administrativos ni shell de login
id saasapp &>/dev/null || useradd --system --home /opt/saas-canchas --shell /sbin/nologin saasapp

mkdir -p /opt/saas-canchas /etc/saas-canchas /opt/saas-canchas/certs
git clone https://github.com/JoseAntonioNavarroMeza/saas-canchas-aws.git /opt/saas-canchas/src || true
cp -r /opt/saas-canchas/src/backend /opt/saas-canchas/backend
python3.12 -m venv /opt/saas-canchas/venv
/opt/saas-canchas/venv/bin/pip install -r /opt/saas-canchas/backend/requirements.txt

# Bundle de certificados de RDS para sslmode=verify-full
curl -fsSL https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem -o /opt/saas-canchas/certs/global-bundle.pem

# Variables (copiar de .env.example y editar). Solo root y saasapp pueden leerlas.
[ -f /etc/saas-canchas/app.env ] || cp /opt/saas-canchas/backend/.env.example /etc/saas-canchas/app.env
chown -R saasapp:saasapp /opt/saas-canchas
chown root:saasapp /etc/saas-canchas/app.env && chmod 640 /etc/saas-canchas/app.env

cp /opt/saas-canchas/src/deploy/ec2/saas-canchas.service /etc/systemd/system/
cp /opt/saas-canchas/src/deploy/ec2/nginx-saas-canchas.conf /etc/nginx/conf.d/saas-canchas.conf
systemctl daemon-reload
echo "Edita /etc/saas-canchas/app.env y el dominio en nginx; luego:"
echo "  systemctl enable --now saas-canchas nginx"
echo "  journalctl -u saas-canchas -f     # registros de la aplicación"
