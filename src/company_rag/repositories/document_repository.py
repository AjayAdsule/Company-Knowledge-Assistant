"""Resolve existing local policy IDs without accepting arbitrary filesystem paths."""

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


class DocumentError(ValueError):
    """A local policy ID cannot be resolved to a readable document."""


def list_policy_ids() -> list[str]:
    return sorted(
        path.relative_to(DATA_DIR).as_posix()
        for path in (DATA_DIR / "policies").glob("*.pdf")
        if path.is_file()
    )


def resolve_policy(document_id: str) -> Path:
    """Use the same canonical data-relative ID for batch and individual indexing."""
    relative = Path(document_id)
    if (
        relative.parent != Path("policies")
        or relative.suffix != ".pdf"
        or relative.as_posix() != document_id
        or "\\" in document_id
    ):
        raise DocumentError("Use a policy ID such as policies/leave_policy.pdf.")
    path = DATA_DIR / relative
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise DocumentError("Policy PDF was not found or is not a regular local file.")
    if not path.stat().st_size:
        raise DocumentError("Policy PDF is empty.")
    return path
