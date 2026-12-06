"""Repository ingestion: path -> project manifest (framework, sources, solc, revision)."""
from .manifest import build_manifest, MANIFEST_SCHEMA_VERSION

__all__ = ["build_manifest", "MANIFEST_SCHEMA_VERSION"]
