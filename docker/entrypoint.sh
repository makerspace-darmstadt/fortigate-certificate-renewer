#!/bin/ash

# Create certificate
echo "dns_hetzner_api_token = ${HETZNER_DNS_API_KEY}" > /app/credentials.ini
mkdir -p ${CERTBOT_BASE_PATH}/config
mkdir -p ${CERTBOT_BASE_PATH}/logs
mkdir -p ${CERTBOT_BASE_PATH}/work
certbot certonly \
    --config-dir ${CERTBOT_BASE_PATH}/config \
    --work-dir ${CERTBOT_BASE_PATH}/work \
    --logs-dir ${CERTBOT_BASE_PATH}/logs \
    -d ${RENEWAL_DOMAIN} \
    --authenticator dns-hetzner \
    --dns-hetzner-credentials /app/credentials.ini \
    --dns-hetzner-propagation-seconds 60 \
    --non-interactive \
    --agree-tos \
    --no-eff-email \
    --no-redirect \
    --email 'it@makerspace-darmstadt.de'

if [ $? -ne 0 ]; then
  echo "Failed to create certificate"
  exit 1
fi

exec "$@"
