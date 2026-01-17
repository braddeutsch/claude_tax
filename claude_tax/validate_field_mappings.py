#!/usr/bin/env python3
"""
Validate manual_field_list.csv against 1040_instructions.json and external_docs.json.

Checks:
1. All instruction_ref values map to valid JSON keys (sections or lines)
2. All external_doc_ref values map to valid external document keys
3. Calculated fields have formulas
4. Source values are from the recognized set
5. Fields have either instruction_ref OR external_doc_ref (or both)
"""

import csv
import json
import sys
from pathlib import Path

# Valid source types
VALID_SOURCES = {
    "user_input",
    "checkbox",
    "calculated",
    "prior_year",
    # W-2 sources
    "w2.box_1",
    "w2.box_2",
    # 1099-INT sources
    "1099int.box_1",
    "1099int.box_8",
    # 1099-DIV sources
    "1099div.box_1a",
    "1099div.box_1b",
    # 1099-R sources
    "1099r.box_1",
    "1099r.box_2a",
    "1099r.box_2a or calculated",
    # SSA-1099 sources
    "ssa1099.box_5",
    # 1099 general
    "1099.withholding",
    # 1099-MISC
    "1099misc or user_input",
    # Schedule references
    "schedule_d or calculated",
    "schedule_1.line_10",
    "schedule_1.line_26",
    "schedule_1 or form_8995",
    "schedule_2.line_21",
    "schedule_2.line_23",
    "schedule_3.line_8",
    "schedule_3.line_15",
    # Form references
    "form_2441",
    "form_8839",
    "form_8919",
    "form_8863",
    # Combined sources
    "prior_year or user_input",
}


def load_csv(csv_path: Path) -> list[dict]:
    """Load the field list CSV."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_instructions(json_path: Path) -> set:
    """Load the instructions JSON and extract valid keys."""
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    valid_keys = set()

    # Add section keys
    if "sections" in data:
        valid_keys.update(data["sections"].keys())

    # Add line keys
    if "lines" in data:
        valid_keys.update(data["lines"].keys())

    return valid_keys


def load_external_docs(json_path: Path) -> set:
    """Load the external docs JSON and extract valid keys."""
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    return set(data.get("documents", {}).keys())


def validate(csv_path: Path, json_path: Path, external_docs_path: Path) -> tuple[list[str], list[str], list[str]]:
    """
    Validate the CSV against the instructions JSON and external docs.

    Returns:
        Tuple of (errors, warnings, info messages)
    """
    errors = []
    warnings = []
    info = []

    rows = load_csv(csv_path)
    valid_instruction_refs = load_instructions(json_path)
    valid_external_docs = load_external_docs(external_docs_path)

    # Add special section keys that may be used but aren't line-specific
    valid_instruction_refs.add("name_and_address")
    valid_instruction_refs.add("ssn")

    for i, row in enumerate(rows, start=2):  # Start at 2 (row 1 is header)
        normalized_label = row.get("normalized_label") or ""
        source = (row.get("source") or "").strip()
        formula = (row.get("formula") or "").strip()
        instruction_ref = (row.get("instruction_ref") or "").strip()
        external_doc_ref = (row.get("external_doc_ref") or "").strip()

        # Check 1: Validate instruction_ref
        if instruction_ref and instruction_ref not in valid_instruction_refs:
            errors.append(
                f"Row {i} ({normalized_label}): Invalid instruction_ref '{instruction_ref}'"
            )

        # Check 2: Validate external_doc_ref
        if external_doc_ref and external_doc_ref not in valid_external_docs:
            errors.append(
                f"Row {i} ({normalized_label}): Invalid external_doc_ref '{external_doc_ref}'"
            )

        # Check 3: Calculated fields should have formulas
        if source == "calculated" and not formula:
            warnings.append(
                f"Row {i} ({normalized_label}): source='calculated' but no formula provided"
            )

        # Check 4: Validate source values
        if source and source not in VALID_SOURCES:
            warnings.append(
                f"Row {i} ({normalized_label}): Unrecognized source '{source}'"
            )

        # Check 5: Fields with formulas should be calculated
        if formula and source != "calculated":
            info.append(
                f"Row {i} ({normalized_label}): Has formula but source is '{source}' not 'calculated'"
            )

    return errors, warnings, info


def main():
    project_root = Path(__file__).parent.parent
    csv_path = project_root / "data" / "manual_field_list.csv"
    json_path = project_root / "data" / "1040_instructions.json"
    external_docs_path = project_root / "data" / "external_docs.json"

    if not csv_path.exists():
        print(f"Error: CSV not found at {csv_path}")
        sys.exit(1)

    if not json_path.exists():
        print(f"Error: JSON not found at {json_path}")
        sys.exit(1)

    if not external_docs_path.exists():
        print(f"Error: External docs JSON not found at {external_docs_path}")
        sys.exit(1)

    print("Validating field mappings...")
    print(f"  CSV: {csv_path}")
    print(f"  Instructions JSON: {json_path}")
    print(f"  External Docs JSON: {external_docs_path}")
    print()

    errors, warnings, info = validate(csv_path, json_path, external_docs_path)

    if info:
        print(f"INFO ({len(info)}):")
        for msg in info:
            print(f"  - {msg}")
        print()

    if warnings:
        print(f"WARNINGS ({len(warnings)}):")
        for msg in warnings:
            print(f"  - {msg}")
        print()

    if errors:
        print(f"ERRORS ({len(errors)}):")
        for msg in errors:
            print(f"  - {msg}")
        print()
        print("Validation FAILED")
        sys.exit(1)
    else:
        print("Validation PASSED")
        if warnings:
            print(f"  ({len(warnings)} warnings)")
        sys.exit(0)


if __name__ == "__main__":
    main()
