#!/usr/bin/env bash
# Runs on the EC2 host, only after an approved promotion. Usage:
#   promote.sh <server digest> <worker digest> <frontend digest>
# deploy.yml first copies compose.yaml, db/ and this script into incoming/.
# PROMOTE_FIRST_RELEASE=1 allows the very first release, when nothing exists to roll back to.
set -Eeuo pipefail
cd "${DEPLOY_APP_DIR:-/opt/portfolio-support-copilot}"

readonly PREFIX="ghcr.io/albatross679/langgraph-customer-support-agent"
# The earlier releases ran from this directory, so their volumes carry this project name.
readonly PROJECT="portfolio-support-copilot"
readonly APPS=(server worker frontend)

is_digest() { [[ "$2" =~ ^${PREFIX}-$1@sha256:[a-f0-9]{64}$ ]]; }

server_image="${1:-}"
worker_image="${2:-}"
frontend_image="${3:-}"
if ! { is_digest server "$server_image" && is_digest worker "$worker_image" &&
  is_digest frontend "$frontend_image"; }; then
  echo "Each image must be an immutable digest of ${PREFIX}-<server|worker|frontend>." >&2
  exit 2
fi
[[ -f .env && -f incoming/compose.yaml && -d incoming/db/migrations ]] || {
  echo 'The host .env or the incoming release files are missing.' >&2
  exit 2
}
# Never read, print, overwrite or transfer .env here.

first_release=0
if [[ -f release.env ]]; then
  if ! { is_digest server "$(sed -n 's/^SERVER_IMAGE=//p' release.env)" &&
    is_digest worker "$(sed -n 's/^WORKER_IMAGE=//p' release.env)" &&
    is_digest frontend "$(sed -n 's/^FRONTEND_IMAGE=//p' release.env)"; }; then
    echo 'The current release needs an approved immutable baseline before rollback is possible.' >&2
    exit 2
  fi
elif [[ "${PROMOTE_FIRST_RELEASE:-0}" == 1 ]]; then
  first_release=1
else
  echo 'No current release exists. Set PROMOTE_FIRST_RELEASE=1 only for an approved first release.' >&2
  exit 2
fi

compose() { docker compose -p "$PROJECT" --env-file release.env -f compose.yaml "$@"; }

healthy() {
  for _ in $(seq 1 30); do
    if curl --fail --silent --max-time 5 http://127.0.0.1:8000/api/ready >/dev/null &&
       compose exec -T worker arq --check main.WorkerSettings >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  return 1
}

restore_previous_files() {
  rm -rf db
  cp -R previous/db db
  cp previous/compose.yaml compose.yaml
  cp previous/release.env release.env
}

rollback() {
  trap - ERR
  if (( first_release )); then
    echo 'The first release failed and there is nothing to roll back to; stopping it.' >&2
    compose stop "${APPS[@]}" || true
    exit 1
  fi
  echo 'Promotion failed; restoring the prior immutable release.' >&2
  restore_previous_files
  compose up -d --no-build --no-deps "${APPS[@]}" || {
    echo 'Rollback restoration failed; operator intervention required.' >&2
    exit 1
  }
  healthy || { echo 'Rollback health failed; operator intervention required.' >&2; exit 1; }
  exit 1
}

if (( ! first_release )); then
  rm -rf previous
  mkdir previous
  cp compose.yaml release.env previous/
  cp -R db previous/db
fi
trap rollback ERR

cp incoming/compose.yaml compose.yaml
rm -rf db
cp -R incoming/db db
printf 'SERVER_IMAGE=%s\nWORKER_IMAGE=%s\nFRONTEND_IMAGE=%s\n' \
  "$server_image" "$worker_image" "$frontend_image" > release.env

compose pull "${APPS[@]}" migrate
compose up -d --wait db redis
# Migrations must stay compatible with the previous release, which a rollback runs again.
compose run --rm --no-deps migrate
compose up -d --no-build --no-deps "${APPS[@]}"
healthy
trap - ERR
compose ps
