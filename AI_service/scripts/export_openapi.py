"""Write docs/integration/openapi.json from the FastAPI app; --check exits 1 when it is stale.

No network and no model calls: building the schema only imports the routes.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "integration" / "openapi.json"


def render() -> str:
    sys.path.insert(0, str(ROOT))
    from app.main import app

    schema = app.openapi()
    # APP_NAME comes from the local .env; keep the contract identical on every machine.
    schema["info"] = {"title": "SmallBiz AI Service", "version": app.version}
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    text = render()
    if "--check" in args:
        return 0 if OUTPUT.exists() and OUTPUT.read_text(encoding="utf-8") == text else 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
