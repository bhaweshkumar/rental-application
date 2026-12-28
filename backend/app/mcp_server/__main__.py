import sys

from app.config import get_settings
from app.mcp_server.db import StartupError, check_startup


def main() -> None:
    settings = get_settings()
    try:
        path = check_startup(settings)
    except StartupError as exc:
        print(f"rental-application MCP server: {exc}", file=sys.stderr)
        raise SystemExit(2)
    from app.mcp_server.server import build_server  # imports the routers only after the checks pass

    build_server(settings, path).run(transport="stdio")


if __name__ == "__main__":
    main()
