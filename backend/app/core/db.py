import json

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row

from app.core.config import settings
from app.core.security import get_claims


def get_db(claims: dict = Depends(get_claims)):
    """One transaction per request as `app_api`, with the verified user id set so RLS applies.

    Commits when the request succeeds, rolls back on any exception (including HTTPException).
    shortcut: new connection per request, no app-side pool; the Supabase pooler pools for us.
    Add psycopg_pool if connect latency shows up in the final report's benchmarks.
    """
    with psycopg.connect(settings.database_url, row_factory=dict_row, prepare_threshold=None) as conn:
        claims_json = json.dumps({"sub": claims["sub"], "role": "authenticated"})
        conn.execute("select set_config('request.jwt.claims', %s, true)", (claims_json,))
        yield conn
