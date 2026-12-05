"""Browser origins allowed to call the API from a separate site."""
import os


# Read FRONTEND_ORIGINS and return the list of frontend URLs allowed to call this API.
def frontend_origins() -> list[str]:
    return [
        value.strip().rstrip("/")
        for value in os.environ.get("FRONTEND_ORIGINS", "").split(",")
        if value.strip()
    ]
