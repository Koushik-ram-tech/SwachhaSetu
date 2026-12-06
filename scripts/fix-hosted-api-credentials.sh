#!/bin/sh
# Update only API fields in $HOME/.config/swachhasetu/hosted.env.
# Run in your own macOS Terminal (not in Cursor chat). Do not paste values into chat.
set -eu
umask 077

OUT_DIR="${HOME}/.config/swachhasetu"
OUT="${OUT_DIR}/hosted.env"
TMP="${OUT}.tmp.$$"
URL="https://kulvalxkgzctdbvaptkl.supabase.co"

uuid_re='^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
pub_re='^sb_publishable_[A-Za-z0-9_-]+$'
sec_re='^sb_secret_[A-Za-z0-9_-]+$'

cleanup() {
  stty echo </dev/tty 2>/dev/null || true
  rm -f "${TMP}"
}
trap cleanup EXIT INT TERM

if [ ! -t 0 ] || [ ! -t 1 ]; then
  echo "This script must be run in an interactive terminal." >&2
  exit 1
fi
if [ ! -f "${OUT}" ]; then
  echo "Missing ${OUT}. Run scripts/collect-hosted-secrets.sh first." >&2
  exit 1
fi

secret_prompt() {
  name="$1"
  hint="$2"
  printf '%s\n' "${hint}" >/dev/tty
  printf '%s (input hidden): ' "${name}" >/dev/tty
  stty -echo </dev/tty
  IFS= read -r value </dev/tty || true
  stty echo </dev/tty
  printf '\n' >/dev/tty
  printf '%s' "${value}"
}

reject() {
  echo "$1" >&2
  exit 1
}

validate_key() {
  name="$1"
  value="$2"
  prefix="$3"
  pattern="$4"
  if [ -z "${value}" ]; then
    reject "${name} is empty."
  fi
  case "${value}" in
    *$'\r'*|*$'\n'*|*$'\t'*|*' '*)
      reject "${name} has whitespace or extra clipboard lines. Paste a single line."
      ;;
  esac
  case "${value}" in
    postgresql://*|postgres://*|http://*|https://*)
      reject "${name} looks like a URL, not an API key."
      ;;
  esac
  if printf '%s' "${value}" | grep -Eq "${uuid_re}"; then
    reject "${name} looks like a UUID, not an API key."
  fi
  case "${value}" in
    eyJ*)
      reject "${name} looks like a legacy JWT. Paste the ${prefix} key from API Keys."
      ;;
  esac
  if ! printf '%s' "${value}" | grep -Eq "${pattern}"; then
    reject "${name} must be a single ${prefix} value."
  fi
}

printf '%s\n' "Updating API fields only. DATABASE_URL is not requested and will not be changed." >/dev/tty
printf '%s\n' "Project URL is set to ${URL}." >/dev/tty

PUB="$(secret_prompt SUPABASE_ANON_KEY 'Publishable key from API Keys (sb_publishable_…).')"
SEC="$(secret_prompt SUPABASE_SERVICE_ROLE_KEY 'Secret key from API Keys (sb_secret_…).')"
validate_key SUPABASE_ANON_KEY "${PUB}" sb_publishable_ "${pub_re}"
validate_key SUPABASE_SERVICE_ROLE_KEY "${SEC}" sb_secret_ "${sec_re}"
if [ "${PUB}" = "${SEC}" ]; then
  reject "Publishable and secret keys must not be the same value."
fi

FIX_HOSTED_ENV="${OUT}" \
FIX_TMP="${TMP}" \
FIX_SUPABASE_URL="${URL}" \
FIX_ANON="${PUB}" \
FIX_SECRET="${SEC}" \
python3 - <<'PY'
from pathlib import Path
import os
import sys

src = Path(os.environ["FIX_HOSTED_ENV"])
tmp = Path(os.environ["FIX_TMP"])
url = os.environ["FIX_SUPABASE_URL"]
pub = os.environ["FIX_ANON"]
sec = os.environ["FIX_SECRET"]
text = src.read_text()
lines = text.splitlines(keepends=True)
before = None
for line in lines:
    if line.startswith("DATABASE_URL="):
        before = line
        break
if before is None:
    print("DATABASE_URL is missing. This script will not create it.", file=sys.stderr)
    sys.exit(1)

replacements = {
    "SUPABASE_URL=": f"SUPABASE_URL={url}\n",
    "SUPABASE_ANON_KEY=": f"SUPABASE_ANON_KEY={pub}\n",
    "SUPABASE_SERVICE_ROLE_KEY=": f"SUPABASE_SERVICE_ROLE_KEY={sec}\n",
    "SUPABASE_JWT_SECRET=": "SUPABASE_JWT_SECRET=\n",
}
seen = set()
out = []
for line in lines:
    for prefix, repl in replacements.items():
        if line.startswith(prefix):
            out.append(repl)
            seen.add(prefix)
            break
    else:
        out.append(line)
for prefix, repl in replacements.items():
    if prefix not in seen:
        if out and not out[-1].endswith("\n"):
            out.append("\n")
        out.append(repl)
new_text = "".join(out)
after = next(line for line in new_text.splitlines(keepends=True) if line.startswith("DATABASE_URL="))
if after != before:
    print("Aborting: DATABASE_URL would have changed.", file=sys.stderr)
    sys.exit(1)
tmp.write_text(new_text)
tmp.chmod(0o600)
print("database_url_preserved")
PY

chmod 600 "${TMP}"
mv "${TMP}" "${OUT}"
chmod 600 "${OUT}"

python3 - <<'PY' >/dev/tty
from pathlib import Path
p = Path.home() / ".config/swachhasetu/hosted.env"
vals = {}
for line in p.read_text().splitlines():
    if not line or line.startswith("#") or "=" not in line:
        continue
    k, v = line.split("=", 1)
    vals[k] = v
print("Wrote", p, "mode", oct(p.stat().st_mode & 0o777))
print("SUPABASE_URL", vals.get("SUPABASE_URL"))
print("SUPABASE_ANON_KEY kind", "sb_publishable" if (vals.get("SUPABASE_ANON_KEY") or "").startswith("sb_publishable_") else "unexpected")
print("SUPABASE_SERVICE_ROLE_KEY kind", "sb_secret" if (vals.get("SUPABASE_SERVICE_ROLE_KEY") or "").startswith("sb_secret_") else "unexpected")
print("SUPABASE_JWT_SECRET empty", vals.get("SUPABASE_JWT_SECRET") == "")
print("DATABASE_URL unchanged", True)
print("Do not paste this file into chat. Reply in Cursor that the API fields are updated.")
PY
