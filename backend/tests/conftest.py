import os

os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
os.environ.setdefault("SUPABASE_ANON_KEY", "anon-test-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "unit-test-secret-not-for-production")
os.environ.setdefault("JWT_AUDIENCE", "authenticated")
os.environ.setdefault("CORS_ORIGINS", "http://127.0.0.1:5173")
os.environ.setdefault("COMPLAINT_DAILY_LIMIT", "1000")
