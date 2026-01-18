#!/bin/ash

# Create certificate
mkdir -p ${CERTBOT_BASE_PATH}
echo "dns_hetzner_api_token = ${HETZNER_DNS_API_KEY}" > ${CERTBOT_BASE_PATH}/credentials.ini
mkdir -p ${CERTBOT_BASE_PATH}/config
mkdir -p ${CERTBOT_BASE_PATH}/logs
mkdir -p ${CERTBOT_BASE_PATH}/work

exec "$@"
