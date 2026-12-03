#!/usr/bin/env python3
"""Zero-dependency validator for kairyu-registry project and patch JSON records."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REGISTRY_ROOT = Path(__file__).resolve().parent.parent

PROJECT_STATUS_ENUM = {
    "researching",
    "experimental",
    "release-candidate",
    "validated-release",
    "upstream-review",
    "integrated-upstream",
    "maintenance-limited",
    "archived",
}

PLATFORM_STATE_ENUM = {
    "verified",
    "local-rc-verified",
    "pending-independent-verification",
    "reported",
    "not-tested",
    "unsupported",
}

MAINTENANCE_STATUS_ENUM = {
    "active-development",
    "maintenance-limited",
    "upstream-integrated",
    "archived",
}

PATCH_UPSTREAM_ENUM = {
    "not-submitted",
    "proposed",
    "submitted",
    "under-review",
    "accepted",
    "rejected",
    "superseded",
    "retired",
}

PATCH_MAINTENANCE_ENUM = {
    "experimental",
    "release-candidate",
    "upstream-review",
    "integrated",
    "retired",
}

ANIMAL_GROUP_TO_DOMAIN = {
    "Canidae": "dna",
    "Felidae": "rna",
    "Aves": "protein",
}

SUITE_TO_DOMAIN_AND_PREFIX = {
    "Kairyu-DNA": ("dna", "kd-"),
    "Kairyu-RNA": ("rna", "kr-"),
    "Kairyu-Prot": ("protein", "kp-"),
}

DEV_CATEGORY_ENUM = {
    "native-build",
    "compatibility-flavor",
    "optimized-flavor",
    "upstream-integration",
}

MEMORY_BUDGET_MODE_ENUM = {
    "none",
    "advisory",
    "accounted",
    "enforced",
}

EVIDENCE_STATE_ENUM = {
    "verified",
    "local-rc-verified",
    "synthetic-only",
    "partial",
    "planned",
    "not-tested",
}

TIER_STATE_ENUM = {
    "verified",
    "local-rc-verified",
    "planned",
    "not-tested",
    "exceeds-tier",
}


def validate_project(path: Path, patch_ids_by_project: dict[str, set[str]]) -> list[str]:
    errors: list[str] = []
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "schema_version",
        "project",
        "display_name",
        "cli_name",
        "codename",
        "suite",
        "family",
        "animal_group",
        "molecular_domain",
        "development_category",
        "summary",
        "license",
        "upstream",
        "version",
        "status",
        "platforms",
        "memory_budget",
        "evidence_classes",
        "qualification_tiers",
        "release",
        "maintenance",
        "upstream_contributions",
        "limitations",
    }
    missing = required - set(data.keys())
    if missing:
        errors.append(f"{path.name}: missing keys {sorted(missing)}")
        return errors

    if data["schema_version"] != 1:
        errors.append(f"{path.name}: schema_version must be 1")
    if not re.match(r"^[a-z0-9][a-z0-9_-]{1,31}$", data["project"]):
        errors.append(f"{path.name}: invalid project slug {data['project']!r}")
    if path.stem != data["project"]:
        errors.append(f"{path.name}: filename stem {path.stem!r} != project {data['project']!r}")
    if not isinstance(data["codename"], str) or not data["codename"].strip():
        errors.append(f"{path.name}: codename must be a non-empty string")
    if data["suite"] not in SUITE_TO_DOMAIN_AND_PREFIX:
        errors.append(f"{path.name}: invalid suite {data['suite']!r}")
    else:
        expected_domain, expected_prefix = SUITE_TO_DOMAIN_AND_PREFIX[data["suite"]]
        if data["molecular_domain"] != expected_domain:
            errors.append(
                f"{path.name}: suite {data['suite']!r} requires molecular_domain "
                f"{expected_domain!r}, got {data['molecular_domain']!r}"
            )
        if not isinstance(data["cli_name"], str) or not re.match(r"^(kd|kr|kp)-[a-z0-9][a-z0-9_-]{0,28}$", data["cli_name"]):
            errors.append(f"{path.name}: invalid cli_name {data['cli_name']!r}")
        elif not data["cli_name"].startswith(expected_prefix):
            errors.append(
                f"{path.name}: suite {data['suite']!r} requires cli_name starting with "
                f"{expected_prefix!r}, got {data['cli_name']!r}"
            )
    if data["status"] not in PROJECT_STATUS_ENUM:
        errors.append(f"{path.name}: invalid status {data['status']!r}")
    if data["animal_group"] not in ANIMAL_GROUP_TO_DOMAIN:
        errors.append(f"{path.name}: invalid animal_group {data['animal_group']!r}")
    elif ANIMAL_GROUP_TO_DOMAIN[data["animal_group"]] != data["molecular_domain"]:
        errors.append(
            f"{path.name}: animal_group {data['animal_group']!r} requires molecular_domain "
            f"{ANIMAL_GROUP_TO_DOMAIN[data['animal_group']]!r}, got {data['molecular_domain']!r}"
        )
    if data["development_category"] not in DEV_CATEGORY_ENUM:
        errors.append(f"{path.name}: invalid development_category {data['development_category']!r}")
    if not re.match(r"^[0-9a-f]{40}$", data["upstream"]["commit"]):
        errors.append(f"{path.name}: upstream.commit must be 40-char hex SHA")

    mb = data["memory_budget"]
    if not isinstance(mb, dict) or mb.get("mode") not in MEMORY_BUDGET_MODE_ENUM or not mb.get("notes"):
        errors.append(f"{path.name}: invalid memory_budget {mb!r}")

    ev = data["evidence_classes"]
    for ek in ("correctness", "time", "memory", "io", "portability"):
        if not isinstance(ev, dict) or ev.get(ek) not in EVIDENCE_STATE_ENUM:
            errors.append(f"{path.name}: evidence_classes.{ek} invalid: {ev.get(ek) if isinstance(ev, dict) else ev!r}")

    qt = data["qualification_tiers"]
    for tk in ("8GiB", "16GiB", "32GiB", "64GiB"):
        if not isinstance(qt, dict) or qt.get(tk) not in TIER_STATE_ENUM:
            errors.append(f"{path.name}: qualification_tiers.{tk} invalid: {qt.get(tk) if isinstance(qt, dict) else qt!r}")

    for plat in ("macos-arm64", "linux-arm64", "linux-x86_64"):
        if plat not in data["platforms"]:
            errors.append(f"{path.name}: missing required platform {plat}")
        else:
            pobj = data["platforms"][plat]
            for field in ("build", "scientific_validation", "performance_validation"):
                if pobj.get(field) not in PLATFORM_STATE_ENUM:
                    errors.append(f"{path.name}: {plat}.{field} invalid: {pobj.get(field)!r}")

    rel = data["release"]
    if rel["public"] and rel["institutional_approval"] not in ("approved", "not-applicable"):
        errors.append(f"{path.name}: publication gate violation (public=true while institutional_approval={rel['institutional_approval']!r})")
    if rel["public"] and rel["public_benchmark_release"] != "approved":
        errors.append(f"{path.name}: benchmark gate violation (public=true while public_benchmark_release={rel['public_benchmark_release']!r})")

    if data["maintenance"]["status"] not in MAINTENANCE_STATUS_ENUM:
        errors.append(f"{path.name}: invalid maintenance.status")

    known_patches = patch_ids_by_project.get(data["project"], set())
    listed_patches = set(data["upstream_contributions"])
    if known_patches != listed_patches:
        errors.append(
            f"{path.name}: upstream_contributions {sorted(listed_patches)} != patch files {sorted(known_patches)}"
        )
    return errors


def validate_patch(path: Path) -> tuple[str | None, str | None, list[str]]:
    errors: list[str] = []
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "schema_version",
        "patch_id",
        "project",
        "title",
        "upstream_version",
        "upstream_commit",
        "description",
        "problem_evidence",
        "implementation",
        "scientific_tests",
        "performance_tests",
        "supported_platforms",
        "license_review",
        "institutional_approval",
        "upstream_status",
        "upstream_issue",
        "upstream_pull_request",
        "maintenance_status",
    }
    missing = required - set(data.keys())
    if missing:
        return None, None, [f"{path.name}: missing keys {sorted(missing)}"]

    if data["schema_version"] != 1:
        errors.append(f"{path.name}: schema_version must be 1")
    if not re.match(r"^[a-z0-9-]+-[0-9]{3}$", data["patch_id"]):
        errors.append(f"{path.name}: invalid patch_id {data['patch_id']!r}")
    if not re.match(r"^[0-9a-f]{40}$", data["upstream_commit"]):
        errors.append(f"{path.name}: invalid upstream_commit")
    if data["upstream_status"] not in PATCH_UPSTREAM_ENUM:
        errors.append(f"{path.name}: invalid upstream_status {data['upstream_status']!r}")
    if data["maintenance_status"] not in PATCH_MAINTENANCE_ENUM:
        errors.append(f"{path.name}: invalid maintenance_status {data['maintenance_status']!r}")
    if data["upstream_status"] != "not-submitted" and data["institutional_approval"] not in ("approved", "not-applicable"):
        errors.append(f"{path.name}: upstream submission gate violation (upstream_status={data['upstream_status']!r} while institutional_approval={data['institutional_approval']!r})")
    return data["project"], data["patch_id"], errors


def main() -> int:
    projects_dir = REGISTRY_ROOT / "projects"
    patches_dir = REGISTRY_ROOT / "patches"
    errors: list[str] = []

    patch_ids_by_project: dict[str, set[str]] = {}
    for p in sorted(patches_dir.glob("*.json")):
        proj, pid, errs = validate_patch(p)
        errors.extend(errs)
        if proj and pid:
            patch_ids_by_project.setdefault(proj, set()).add(pid)

    project_files = sorted(projects_dir.glob("*.json"))
    if not project_files:
        errors.append("No project JSON files found in registry/projects/")

    seen_slugs: dict[str, str] = {}
    seen_cli: dict[str, str] = {}
    seen_codenames: dict[str, str] = {}
    seen_breed_roots: dict[str, str] = {"Samoyed": "kd-red (held SamoyedMask)"}

    for p in project_files:
        errors.extend(validate_project(p, patch_ids_by_project))
        pdata = json.loads(p.read_text(encoding="utf-8"))
        slug = pdata.get("project", "")
        cli = pdata.get("cli_name", "")
        codename = pdata.get("codename", "")
        if slug in seen_slugs:
            errors.append(f"{p.name}: duplicate project slug {slug!r} (already in {seen_slugs[slug]})")
        else:
            seen_slugs[slug] = p.name
        if cli in seen_cli:
            errors.append(f"{p.name}: duplicate cli_name {cli!r} (already in {seen_cli[cli]})")
        else:
            seen_cli[cli] = p.name
        if codename in seen_codenames:
            errors.append(f"{p.name}: duplicate codename {codename!r} (already in {seen_codenames[codename]})")
        else:
            seen_codenames[codename] = p.name
        bm = re.match(r"^(KleeKai|[A-Z][a-z]+)", codename)
        breed_root = bm.group(1) if bm else codename
        if breed_root in seen_breed_roots:
            errors.append(
                f"{p.name}: duplicate breed root {breed_root!r} in codename {codename!r} "
                f"(already used by {seen_breed_roots[breed_root]})"
            )
        else:
            seen_breed_roots[breed_root] = f"{slug} ({codename})"

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        f"Registry validation passed: {len(project_files)} project(s), "
        f"{sum(len(v) for v in patch_ids_by_project.values())} patch record(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
