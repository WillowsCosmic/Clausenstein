import os, sys
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(Path(__file__).resolve().parents[1] / "backend" / ".env")
key = os.getenv("GEMINI_API_KEY")
print("key set:", bool(key), "| length:", len(key or ""))

client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=20000))
try:
    names = [m.name for m in client.models.list()]
    print(len(names), "models visible")
    for n in names:
        if "flash" in n:
            print(" ", n)
    if len(sys.argv) > 1:
        r = client.models.generate_content(model=sys.argv[1], contents="Reply with OK")
        print("reply:", r.text)
except Exception as e:
    print("ERROR:", type(e).__name__, str(e)[:300])
    sys.exit(1)
