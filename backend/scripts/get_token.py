"""Print a Supabase access token for manual API testing (run from backend/).

    python -m scripts.get_token admin@paruluniversity.ac.in
"""
import getpass
import json
import sys
import urllib.request

from app.core.config import settings

req = urllib.request.Request(
    f"{settings.supabase_url.rstrip('/')}/auth/v1/token?grant_type=password",
    data=json.dumps({"email": sys.argv[1], "password": getpass.getpass("Password: ")}).encode(),
    headers={"apikey": settings.supabase_anon_key, "Content-Type": "application/json"},
)
print(json.load(urllib.request.urlopen(req))["access_token"])
