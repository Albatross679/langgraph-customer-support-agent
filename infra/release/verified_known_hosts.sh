#!/usr/bin/env bash
# Runs on the deploy runner. Prints a known_hosts line for the instance, but only after the
# scanned ED25519 key matches the fingerprint cloud-init wrote to the instance console, which
# AWS serves over its authenticated API.
# Usage: verified_known_hosts.sh <region> <instance id> <public ip>
set -Eeuo pipefail
region="${1:?AWS region required}"
instance_id="${2:?Instance id required}"
ip="${3:?Public IP required}"

expected=""
for _ in $(seq 1 60); do
  expected="$(aws ec2 get-console-output --region "$region" --instance-id "$instance_id" --latest \
    --query Output --output text |
    sed -n "/BEGIN SSH HOST KEY FINGERPRINTS/,/END SSH HOST KEY FINGERPRINTS/p" |
    awk '/\(ED25519\)/ {print $2}' | tail -1)"
  [[ -n "$expected" ]] && break
  sleep 10
done
[[ -n "$expected" ]] || { echo "The console never showed the host key fingerprint." >&2; exit 1; }

scanned="$(ssh-keyscan -t ed25519 "$ip" 2>/dev/null)"
actual="$(ssh-keygen -lf - <<<"$scanned" | awk '{print $2}')"
if [[ "$actual" != "$expected" ]]; then
  echo "Host key $actual does not match the console fingerprint $expected." >&2
  exit 1
fi
printf "%s\n" "$scanned"
