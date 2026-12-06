#!/bin/sh
set -eu
if [ -z "${SUPABASE_URL:-}" ] || [ -z "${SUPABASE_ANON_KEY:-}" ] || [ -z "${API_BASE_URL:-}" ]; then
  echo "SUPABASE_URL, SUPABASE_ANON_KEY, and API_BASE_URL are required" >&2
  exit 1
fi
# same-origin / "." → browser origin (Caddy), not a baked localhost:8000/8080 URL.
if [ "${API_BASE_URL}" = "same-origin" ] || [ "${API_BASE_URL}" = "." ]; then
  API_BASE_JS="window.location.origin"
else
  API_BASE_JS="\"${API_BASE_URL}\""
fi
cat > /usr/share/nginx/html/config.js <<EOF
window.__SWACHHASETU_CONFIG__ = {
  supabaseUrl: "${SUPABASE_URL}",
  supabaseAnonKey: "${SUPABASE_ANON_KEY}",
  apiBaseUrl: ${API_BASE_JS}
}
EOF
exec nginx -g "daemon off;"
