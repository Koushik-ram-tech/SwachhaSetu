#!/bin/sh
set -eu
if [ -z "${SUPABASE_URL:-}" ] || [ -z "${SUPABASE_ANON_KEY:-}" ] || [ -z "${API_BASE_URL:-}" ]; then
  echo "SUPABASE_URL, SUPABASE_ANON_KEY, and API_BASE_URL are required" >&2
  exit 1
fi
cat > /usr/share/nginx/html/config.js <<EOF
window.__SWACHHASETU_CONFIG__ = {
  supabaseUrl: "${SUPABASE_URL}",
  supabaseAnonKey: "${SUPABASE_ANON_KEY}",
  apiBaseUrl: "${API_BASE_URL}"
}
EOF
exec nginx -g "daemon off;"
