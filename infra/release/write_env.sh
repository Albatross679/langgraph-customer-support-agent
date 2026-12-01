#!/usr/bin/env bash
# Runs on the EC2 host as root. Writes .env from SSM Parameter Store, readable by root only.
# Usage: write_env.sh <region> <settings path>, for example us-east-2 /portfolio-support-copilot-ec2/worker
# Each parameter under the path becomes one NAME=value line. The host role may read only that path.
set -Eeuo pipefail
cd "${DEPLOY_APP_DIR:-/opt/portfolio-support-copilot}"
region="${1:?AWS region required}"
path="${2:?Settings path required}"
umask 077
aws ssm get-parameters-by-path --region "$region" --path "$path" --with-decryption \
  --query "Parameters[].[Name,Value]" --output text |
  while IFS=$'\t' read -r name value; do printf '%s=%s\n' "${name##*/}" "$value"; done >.env.next
if ! grep -q "^OPENROUTER_API_KEY=." .env.next; then
  rm -f .env.next
  echo "No OPENROUTER_API_KEY parameter under $path." >&2
  exit 2
fi
mv .env.next .env
