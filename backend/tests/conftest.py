import os

os.environ.setdefault("SUPABASE_URL", "http://127.0.0.1:54321")
os.environ.setdefault("SUPABASE_ANON_KEY", "anon-test-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "unit-test-secret-not-for-production")
os.environ.setdefault("JWT_AUDIENCE", "authenticated")
os.environ.setdefault("CORS_ORIGINS", "http://127.0.0.1:5173")
os.environ.setdefault("COMPLAINT_DAILY_LIMIT", "1000")
# The labelled local demonstration clock (D46) keeps shared-window tests independent of the hour they run.
os.environ.setdefault("DEMO_CLOCK", "10:00")

# These modules test the retired simulation, optimizer, and Stage 6-8 recovery
# endpoints. The application no longer mounts those routes (decision D39). The
# files are kept for the research record.
collect_ignore = [
    "test_stage2.py",
    "test_stage31_operations.py",
    "test_stage32_roads.py",
    "test_stage3_api.py",
    "test_stage6_recovery.py",
    "test_stage61_stabilization.py",
    "test_stage7_duplicates.py",
    "test_stage81_consistency.py",
    "test_stage82_hosting.py",
    "test_stage57_live.py",
]
