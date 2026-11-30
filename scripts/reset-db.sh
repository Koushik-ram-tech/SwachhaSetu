#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec supabase db reset
