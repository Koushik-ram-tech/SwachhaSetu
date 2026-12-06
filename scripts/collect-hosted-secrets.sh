#!/bin/sh
# Run this in your own macOS Terminal (not in Cursor chat).
# Values are written only to $HOME/.config/swachhasetu/hosted.env (mode 600).
# They are not printed, not committed, and not sent to the agent.
set -eu
umask 077
OUT_DIR="${HOME}/.config/swachhasetu"
OUT="${OUT_DIR}/hosted.env"
mkdir -p "${OUT_DIR}"

if [ ! -t 0 ] || [ ! -t 1 ]; then
  echo "This script must be run in an interactive terminal." >&2
  exit 1
fi

prompt() {
  name="$1"
  hint="$2"
  printf '%s\n' "${hint}" >/dev/tty
  printf '%s: ' "${name}" >/dev/tty
  IFS= read -r value </dev/tty
  printf '\n' >/dev/tty
  if [ -z "${value}" ]; then
    echo "${name} is required." >&2
    exit 1
  fi
  printf '%s\n' "${value}"
}

secret_prompt() {
  name="$1"
  hint="$2"
  printf '%s\n' "${hint}" >/dev/tty
  printf '%s (input hidden): ' "${name}" >/dev/tty
  stty -echo </dev/tty
  IFS= read -r value </dev/tty
  stty echo </dev/tty
  printf '\n' >/dev/tty
  if [ -z "${value}" ]; then
    echo "${name} is required." >&2
    exit 1
  fi
  printf '%s\n' "${value}"
}

optional_secret() {
  name="$1"
  hint="$2"
  printf '%s\n' "${hint}" >/dev/tty
  printf '%s (input hidden, empty allowed): ' "${name}" >/dev/tty
  stty -echo </dev/tty
  IFS= read -r value </dev/tty
  stty echo </dev/tty
  printf '\n' >/dev/tty
  printf '%s\n' "${value}"
}

echo "Hosted SwachhaSetu credentials. Values stay on this Mac." >/dev/tty
URL="$(prompt SUPABASE_URL 'Project URL from Dashboard → Connect (https://<ref>.supabase.co).')"
PUB="$(secret_prompt SUPABASE_ANON_KEY 'Publishable key (sb_publishable_…). Legacy anon JWT (eyJ…) is accepted if you have not created a publishable key.')"
SEC="$(secret_prompt SUPABASE_SERVICE_ROLE_KEY 'Secret key (sb_secret_…). Legacy service_role JWT (eyJ…) is accepted if you have not created a secret key.')"
JWT="$(optional_secret SUPABASE_JWT_SECRET 'JWT Secret from JWT Keys, only if user access tokens are HS256. Leave empty for ES256/RS256 (JWKS).')"
DB="$(secret_prompt DATABASE_URL 'Session pooler URI from Connect → Session pooler (port 5432). Use the real database password, percent-encoded. Do not wrap it in brackets. Do not leave YOUR-DATABASE-PASSWORD.')"
EMAILS="$(prompt DETECTION_ALLOWED_EMAILS 'Comma-separated demo emails that may receive advisory detection (create these accounts later).')"
ACME="$(prompt ACME_EMAIL 'Email for Let’s Encrypt / Caddy (not a secret, but stored with the rest).')"

{
  printf 'SUPABASE_URL=%s\n' "${URL}"
  printf 'SUPABASE_ANON_KEY=%s\n' "${PUB}"
  printf 'SUPABASE_SERVICE_ROLE_KEY=%s\n' "${SEC}"
  printf 'SUPABASE_JWT_SECRET=%s\n' "${JWT}"
  printf 'JWT_AUDIENCE=authenticated\n'
  printf 'DATABASE_URL=%s\n' "${DB}"
  printf 'COMPLAINT_DAILY_LIMIT=20\n'
  printf 'DETECTION_ENABLED=true\n'
  printf 'DETECTION_CHECKPOINT=/weights/inference_only.pt\n'
  printf 'DETECTION_DEVICE=cpu\n'
  printf 'DETECTION_TIMEOUT_SECONDS=90\n'
  printf 'DETECTION_ALLOWED_EMAILS=%s\n' "${EMAILS}"
  printf 'ACME_EMAIL=%s\n' "${ACME}"
} >"${OUT}"
chmod 600 "${OUT}"
echo "Wrote ${OUT} (mode 600). Do not paste that file into chat." >/dev/tty
echo "Reply in Cursor that the file is ready. The agent will check that keys exist without printing values." >/dev/tty
