"""Save the API description that the frontend's TypeScript types are generated from."""

import json

from app.core.config import REPO_ROOT
from app.main import create_app

target = REPO_ROOT / "frontend" / "openapi.json"
target.write_text(json.dumps(create_app().openapi(), indent=2) + "\n", "utf-8", newline="\n")
print(f"Wrote {target}")
