# Kairyu Registry (`kairyu-registry`)

Machine-readable catalog of Kairyu Compute projects, platform compatibility matrices, release gates, and upstream patch tracking.

- `schemas/`: JSON Schemas for project and upstream patch records.
- `projects/`: One JSON record per project (`kd-sniffles2.json`, etc.).
- `patches/`: One JSON record per upstream-targeted patch series.
- `scripts/validate_registry.py`: Zero-dependency validator verifying schema compliance, controlled vocabularies, cross-references, and publication-gate safety.
