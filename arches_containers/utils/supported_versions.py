"""Actively supported Arches versions for Arches Containers (ACT)."""

SUPPORTED_ARCHES_VERSIONS: tuple[str, ...] = (
    "7.6",
    "8.1",
)


def is_version_supported(arches_version: str) -> bool:
    """Return True if the Arches major.minor version is actively supported by ACT."""
    if not isinstance(arches_version, str):
        return False
    parts = arches_version.strip().split(".")
    if len(parts) < 2:
        return False
    series = f"{parts[0]}.{parts[1]}"
    return series in SUPPORTED_ARCHES_VERSIONS
