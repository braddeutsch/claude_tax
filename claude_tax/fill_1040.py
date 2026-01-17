#!/usr/bin/env python3
"""
Schema-Driven 1040 Form Filler (v2)

Fills IRS Form 1040 using a JSON schema that defines field mappings.
The schema maps config fields directly to PDF form fields.

Usage:
    python fill_1040_v2.py config.json [--output filled_1040.pdf]
"""

import argparse
import json
import math
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass, field
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.generic import BooleanObject, NameObject


SCRIPT_DIR = Path(__file__).parent
FORM_PATH = SCRIPT_DIR / "claude_resources" / "f1040.pdf"
SCHEMA_PATH = SCRIPT_DIR / "claude_resources" / "config_schema.json"
TAX_TABLES_PATH = SCRIPT_DIR / "claude_resources" / "tax_tables.json"


# =============================================================================
# Utility Functions
# =============================================================================

def money(value) -> Decimal:
    """Convert to Decimal for precise money calculations."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def round_to_whole(value: Decimal) -> int:
    """Round to nearest whole dollar for tax form."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def get_nested(obj: dict, path: str, default=None):
    """Get nested value from dict using dot notation."""
    keys = path.split(".")
    for key in keys:
        if isinstance(obj, dict) and key in obj:
            obj = obj[key]
        else:
            return default
    return obj


# =============================================================================
# Schema Parser
# =============================================================================

@dataclass
class FieldMapping:
    """Represents a mapping from config path to PDF field."""
    config_path: str
    pdf_field: str
    field_type: str = "text"  # text, checkbox, radio
    pdf_state: str = None  # For checkboxes/radios
    aggregation: str = None  # sum, etc.
    transform: str = None  # remove_dashes, etc.


class SchemaParser:
    """Parses the config schema to extract field mappings."""

    def __init__(self, schema: dict):
        self.schema = schema
        self.mappings: list[FieldMapping] = []
        self._parse_schema(schema.get("properties", {}), "")

    def _parse_schema(self, properties: dict, prefix: str):
        """Recursively parse schema properties to build field mappings."""
        for prop_name, prop_def in properties.items():
            path = f"{prefix}.{prop_name}" if prefix else prop_name
            prop_type = prop_def.get("type")

            # Handle arrays (like dependents, w2, 1099s)
            if prop_type == "array":
                items = prop_def.get("items", {})
                if "properties" in items:
                    # Array of objects - mark with [*] for array handling
                    self._parse_schema(items["properties"], f"{path}[*]")
                continue

            # Handle nested objects
            if prop_type == "object" and "properties" in prop_def:
                self._parse_schema(prop_def["properties"], path)
                continue

            # Handle fields with pdf_field mapping
            if "pdf_field" in prop_def:
                mapping = FieldMapping(
                    config_path=path,
                    pdf_field=prop_def["pdf_field"],
                    field_type="checkbox" if prop_type == "boolean" else "text",
                    pdf_state=prop_def.get("pdf_state"),
                    aggregation=prop_def.get("aggregation"),
                )
                self.mappings.append(mapping)

            # Handle pdf_fields (array of field codes for indexed items like dependents)
            if "pdf_fields" in prop_def:
                for i, pdf_field in enumerate(prop_def["pdf_fields"]):
                    indexed_path = path.replace("[*]", f"[{i}]")
                    mapping = FieldMapping(
                        config_path=indexed_path,
                        pdf_field=pdf_field,
                        field_type="checkbox" if prop_type == "boolean" else "text",
                    )
                    self.mappings.append(mapping)


# =============================================================================
# Tax Calculator
# =============================================================================

class TaxCalculator:
    """Calculates federal income tax."""

    # Qualified dividends / capital gains tax brackets (2025)
    QUALIFIED_DIV_BRACKETS = {
        "single": [(0, 48350, 0.00), (48350, 533400, 0.15), (533400, float("inf"), 0.20)],
        "married_filing_jointly": [(0, 96700, 0.00), (96700, 600050, 0.15), (600050, float("inf"), 0.20)],
        "married_filing_separately": [(0, 48350, 0.00), (48350, 300025, 0.15), (300025, float("inf"), 0.20)],
        "head_of_household": [(0, 64750, 0.00), (64750, 566700, 0.15), (566700, float("inf"), 0.20)],
        "qualifying_surviving_spouse": [(0, 96700, 0.00), (96700, 600050, 0.15), (600050, float("inf"), 0.20)],
    }

    def __init__(self, tax_tables: dict):
        self.tax_tables = tax_tables
        self.schedules = tax_tables["schedules"]
        self.standard_deductions = tax_tables["standard_deductions"]

    def get_standard_deduction(self, filing_status: str, age_65_plus: int = 0, blind: int = 0) -> Decimal:
        """Get standard deduction for filing status with additional amounts."""
        base = self.standard_deductions[filing_status]

        # Additional amounts for age 65+ or blind
        if filing_status in ["married_filing_jointly", "married_filing_separately", "qualifying_surviving_spouse"]:
            additional = self.standard_deductions.get("additional_65_or_blind_married", 1600)
        else:
            additional = self.standard_deductions.get("additional_65_or_blind_unmarried", 2000)

        total = base + (additional * (age_65_plus + blind))
        return money(total)

    def calculate_ordinary_tax(self, taxable_income: Decimal, filing_status: str) -> Decimal:
        """Calculate tax using ordinary income tax brackets."""
        income = float(taxable_income)
        brackets = self.schedules[filing_status]

        for bracket in brackets:
            bracket_min = bracket["min"]
            bracket_max = bracket["max"] if bracket["max"] else float("inf")
            rate = bracket["rate"]
            base_tax = bracket["base_tax"]

            if income <= bracket_max:
                tax = base_tax + (income - bracket_min) * rate
                return money(tax)

        last_bracket = brackets[-1]
        return money(last_bracket["base_tax"] + (income - last_bracket["min"]) * last_bracket["rate"])

    def calculate_tax_with_qualified_dividends(
        self, taxable_income: Decimal, qualified_dividends: Decimal, filing_status: str
    ) -> Decimal:
        """Calculate tax with preferential rates for qualified dividends."""
        if qualified_dividends <= 0:
            return self.calculate_ordinary_tax(taxable_income, filing_status)

        taxable = float(taxable_income)
        qual_div = min(float(qualified_dividends), taxable)

        if qual_div <= 0:
            return self.calculate_ordinary_tax(taxable_income, filing_status)

        # Ordinary income portion
        ordinary_income = max(0, taxable - qual_div)
        ordinary_tax = float(self.calculate_ordinary_tax(money(ordinary_income), filing_status))

        # Qualified dividends at preferential rates
        brackets = self.QUALIFIED_DIV_BRACKETS[filing_status]
        qual_div_tax = 0.0
        remaining = qual_div
        current_income = ordinary_income

        for bracket_min, bracket_max, rate in brackets:
            if remaining <= 0:
                break
            bracket_start = max(bracket_min, current_income)
            if bracket_start >= bracket_max:
                continue
            room = bracket_max - bracket_start
            amount = min(remaining, room)
            qual_div_tax += amount * rate
            remaining -= amount
            current_income += amount

        return money(ordinary_tax + qual_div_tax)

    def calculate_child_tax_credit(
        self, agi: Decimal, num_children: int, filing_status: str
    ) -> Decimal:
        """Calculate Child Tax Credit with phase-out."""
        if num_children <= 0:
            return money(0)

        threshold = 400000 if filing_status == "married_filing_jointly" else 200000
        max_credit = 2000 * num_children

        agi_float = float(agi)
        if agi_float <= threshold:
            return money(max_credit)

        excess = agi_float - threshold
        phase_out = math.ceil(excess / 1000) * 50
        return money(max(0, max_credit - phase_out))


# =============================================================================
# Config Processor
# =============================================================================

@dataclass
class TaxData:
    """Holds all extracted and calculated tax data."""
    # Personal
    filing_status: str = "single"

    # Income
    wages: Decimal = field(default_factory=lambda: Decimal("0"))
    taxable_interest: Decimal = field(default_factory=lambda: Decimal("0"))
    tax_exempt_interest: Decimal = field(default_factory=lambda: Decimal("0"))
    ordinary_dividends: Decimal = field(default_factory=lambda: Decimal("0"))
    qualified_dividends: Decimal = field(default_factory=lambda: Decimal("0"))
    ira_distributions: Decimal = field(default_factory=lambda: Decimal("0"))
    ira_taxable: Decimal = field(default_factory=lambda: Decimal("0"))
    pensions: Decimal = field(default_factory=lambda: Decimal("0"))
    pensions_taxable: Decimal = field(default_factory=lambda: Decimal("0"))
    social_security: Decimal = field(default_factory=lambda: Decimal("0"))
    social_security_taxable: Decimal = field(default_factory=lambda: Decimal("0"))
    other_income: Decimal = field(default_factory=lambda: Decimal("0"))

    # Withholding
    federal_withheld_w2: Decimal = field(default_factory=lambda: Decimal("0"))
    federal_withheld_1099: Decimal = field(default_factory=lambda: Decimal("0"))
    other_withholding: Decimal = field(default_factory=lambda: Decimal("0"))
    estimated_payments: Decimal = field(default_factory=lambda: Decimal("0"))

    # Adjustments
    adjustments: Decimal = field(default_factory=lambda: Decimal("0"))

    # Deductions
    standard_deduction: Decimal = field(default_factory=lambda: Decimal("0"))

    # Credits
    num_ctc_children: int = 0
    child_tax_credit: Decimal = field(default_factory=lambda: Decimal("0"))
    other_credits: Decimal = field(default_factory=lambda: Decimal("0"))

    # Calculated
    total_income: Decimal = field(default_factory=lambda: Decimal("0"))
    agi: Decimal = field(default_factory=lambda: Decimal("0"))
    taxable_income: Decimal = field(default_factory=lambda: Decimal("0"))
    tax: Decimal = field(default_factory=lambda: Decimal("0"))
    total_tax: Decimal = field(default_factory=lambda: Decimal("0"))
    total_payments: Decimal = field(default_factory=lambda: Decimal("0"))
    refund: Decimal = field(default_factory=lambda: Decimal("0"))
    amount_owed: Decimal = field(default_factory=lambda: Decimal("0"))


class ConfigProcessor:
    """Processes config and extracts tax data."""

    def __init__(self, config: dict, tax_calc: TaxCalculator):
        self.config = config
        self.tax_calc = tax_calc
        self.data = TaxData()

    def process(self) -> TaxData:
        """Process config and calculate all values."""
        self._extract_filing_status()
        self._extract_income()
        self._extract_withholding()
        self._extract_adjustments()
        self._calculate_deduction()
        self._extract_credits()
        self._calculate_tax()
        self._calculate_result()
        return self.data

    def _extract_filing_status(self):
        """Determine filing status from config."""
        fs = self.config.get("filing_status", {})
        if isinstance(fs, str):
            # Simple format: filing_status: "single"
            self.data.filing_status = fs
        else:
            # Object format with booleans
            for status in ["single", "married_filing_jointly", "married_filing_separately",
                          "head_of_household", "qualifying_surviving_spouse"]:
                if fs.get(status):
                    self.data.filing_status = status
                    break

    def _extract_income(self):
        """Extract all income values."""
        income = self.config.get("income", {})

        # W-2 wages
        for w2 in income.get("w2", []):
            self.data.wages += money(w2.get("box_1_wages", 0))

        # Interest
        for int_1099 in income.get("interest_1099_int", income.get("1099_int", [])):
            self.data.taxable_interest += money(int_1099.get("box_1_taxable_interest", int_1099.get("box_1_interest", 0)))
            self.data.tax_exempt_interest += money(int_1099.get("box_8_tax_exempt_interest", 0))

        # Dividends
        for div in income.get("dividends_1099_div", income.get("1099_div", [])):
            self.data.ordinary_dividends += money(div.get("box_1a_ordinary_dividends", 0))
            self.data.qualified_dividends += money(div.get("box_1b_qualified_dividends", 0))

        # IRA distributions
        ira = income.get("ira_distributions_1099_r", {})
        self.data.ira_distributions = money(ira.get("gross_distribution", 0))
        self.data.ira_taxable = money(ira.get("taxable_amount", 0))

        # Pensions
        pensions = income.get("pensions_annuities_1099_r", {})
        self.data.pensions = money(pensions.get("gross_distribution", 0))
        self.data.pensions_taxable = money(pensions.get("taxable_amount", 0))

        # Social Security
        ss = income.get("social_security_ssa_1099", {})
        self.data.social_security = money(ss.get("gross_benefits", 0))
        # TODO: Calculate taxable SS based on worksheet

        # Other income
        self.data.other_income = money(income.get("household_employee_wages", 0))
        self.data.other_income += money(income.get("tip_income", 0))
        other = income.get("other_earned_income", {})
        self.data.other_income += money(other.get("amount", 0))

    def _extract_withholding(self):
        """Extract withholding and payments."""
        income = self.config.get("income", {})

        # W-2 withholding
        for w2 in income.get("w2", []):
            self.data.federal_withheld_w2 += money(w2.get("box_2_federal_withheld", 0))

        # 1099 withholding
        self.data.federal_withheld_1099 = money(income.get("withholding_1099", 0))
        self.data.other_withholding = money(income.get("other_withholding", 0))

        # Estimated payments
        payments = self.config.get("payments", {})
        self.data.estimated_payments = money(payments.get("estimated_tax_payments", 0))

    def _extract_adjustments(self):
        """Extract adjustments to income."""
        self.data.adjustments = money(self.config.get("schedule_1_adjustments", 0))

    def _calculate_deduction(self):
        """Calculate standard deduction."""
        taxpayer = self.config.get("taxpayer", {})
        spouse = self.config.get("spouse", {})

        age_65_plus = 0
        blind = 0

        if taxpayer.get("born_before_jan_2_1961"):
            age_65_plus += 1
        if taxpayer.get("is_blind"):
            blind += 1
        if spouse and spouse.get("born_before_jan_2_1961"):
            age_65_plus += 1
        if spouse and spouse.get("is_blind"):
            blind += 1

        self.data.standard_deduction = self.tax_calc.get_standard_deduction(
            self.data.filing_status, age_65_plus, blind
        )

    def _extract_credits(self):
        """Extract credit information."""
        dependents = self.config.get("dependents", [])
        self.data.num_ctc_children = sum(
            1 for d in dependents if d.get("qualifies_for_child_tax_credit")
        )

        credits = self.config.get("credits", {})
        self.data.other_credits = money(credits.get("schedule_3_line_8", 0))
        self.data.other_credits += money(credits.get("american_opportunity_credit", 0))

    def _calculate_tax(self):
        """Calculate tax liability."""
        # Total income (Line 9)
        self.data.total_income = (
            self.data.wages +
            self.data.taxable_interest +
            self.data.ordinary_dividends +
            self.data.ira_taxable +
            self.data.pensions_taxable +
            self.data.social_security_taxable +
            self.data.other_income +
            money(self.config.get("schedule_1_income", 0))
        )

        # AGI (Line 11)
        self.data.agi = self.data.total_income - self.data.adjustments

        # Taxable income (Line 15)
        self.data.taxable_income = max(
            money(0),
            self.data.agi - self.data.standard_deduction
        )

        # Tax (Line 16)
        self.data.tax = self.tax_calc.calculate_tax_with_qualified_dividends(
            self.data.taxable_income,
            self.data.qualified_dividends,
            self.data.filing_status
        )

        # Child Tax Credit (Line 19)
        ctc = self.tax_calc.calculate_child_tax_credit(
            self.data.agi,
            self.data.num_ctc_children,
            self.data.filing_status
        )
        # CTC is nonrefundable - limited to tax
        self.data.child_tax_credit = min(ctc, self.data.tax)

        # Total tax after credits (Line 24)
        total_credits = self.data.child_tax_credit + self.data.other_credits
        self.data.total_tax = max(money(0), self.data.tax - total_credits)

    def _calculate_result(self):
        """Calculate refund or amount owed."""
        self.data.total_payments = (
            self.data.federal_withheld_w2 +
            self.data.federal_withheld_1099 +
            self.data.other_withholding +
            self.data.estimated_payments
        )

        if self.data.total_payments > self.data.total_tax:
            self.data.refund = self.data.total_payments - self.data.total_tax
            self.data.amount_owed = money(0)
        else:
            self.data.refund = money(0)
            self.data.amount_owed = self.data.total_tax - self.data.total_payments


# =============================================================================
# PDF Filler
# =============================================================================

class PDFFiller:
    """Fills PDF form using config and calculated data."""

    # Filing status checkbox mappings (field suffix -> state value)
    FILING_STATUS_MAP = {
        "single": ("Checkbox_ReadOrder[0].c1_8[0]", "/1"),
        "married_filing_jointly": ("Checkbox_ReadOrder[0].c1_8[1]", "/2"),
        "married_filing_separately": ("Checkbox_ReadOrder[0].c1_8[2]", "/3"),
        "head_of_household": ("c1_8[0]", "/4"),
        "qualifying_surviving_spouse": ("c1_8[1]", "/5"),
    }

    def __init__(self, config: dict, data: TaxData, schema: dict):
        self.config = config
        self.data = data
        self.schema = schema
        self.field_values = {}
        self.checkbox_values = {}

    def build_field_values(self):
        """Build all PDF field values from config and calculated data."""
        self._add_personal_info()
        self._add_filing_status()
        self._add_dependents()
        self._add_income_fields()
        self._add_calculated_fields()
        self._add_payment_fields()
        self._add_refund_fields()
        self._add_checkboxes()

    def _add_personal_info(self):
        """Add taxpayer personal information."""
        tp = self.config.get("taxpayer", {})
        self.field_values["f1_14"] = tp.get("first_name", "")
        self.field_values["f1_15"] = tp.get("last_name", "")
        self.field_values["f1_16"] = tp.get("ssn", "").replace("-", "")
        self.field_values["f2_40"] = tp.get("occupation", "")

        # Address
        addr = self.config.get("address", {})
        self.field_values["f1_20"] = addr.get("street", "")
        self.field_values["f1_21"] = addr.get("apartment", "")
        self.field_values["f1_22"] = addr.get("city", "")
        self.field_values["f1_23"] = addr.get("state", "")
        self.field_values["f1_24"] = addr.get("zip", "")

        # Spouse (if applicable)
        spouse = self.config.get("spouse")
        if spouse:
            self.field_values["f1_17"] = spouse.get("first_name", "")
            self.field_values["f1_18"] = spouse.get("last_name", "")
            self.field_values["f1_19"] = spouse.get("ssn", "").replace("-", "")
            self.field_values["f2_42"] = spouse.get("occupation", "")

    def _add_filing_status(self):
        """Add filing status checkbox and related fields."""
        fs = self.data.filing_status
        if fs in self.FILING_STATUS_MAP:
            suffix, state = self.FILING_STATUS_MAP[fs]
            self.checkbox_values[suffix] = state

        # HOH qualifying person name
        fs_config = self.config.get("filing_status", {})
        if isinstance(fs_config, dict):
            hoh_name = fs_config.get("hoh_qss_qualifying_person_name", "")
            if hoh_name:
                self.field_values["f1_29"] = hoh_name

        # Also check top-level for backwards compatibility
        hoh_name = self.config.get("hoh_qualifying_person", "")
        if hoh_name:
            self.field_values["f1_29"] = hoh_name

        # MFS spouse name
        if isinstance(fs_config, dict):
            mfs_name = fs_config.get("mfs_spouse_name", "")
            if mfs_name:
                self.field_values["f1_28"] = mfs_name

    def _add_dependents(self):
        """Add dependent information."""
        dependents = self.config.get("dependents", [])
        dep_fields = [
            ("f1_31", "f1_35", "f1_39", "f1_43"),  # Dep 1: first, last, ssn, relationship
            ("f1_32", "f1_36", "f1_40", "f1_44"),  # Dep 2
            ("f1_33", "f1_37", "f1_41", "f1_45"),  # Dep 3
            ("f1_34", "f1_38", "f1_42", "f1_46"),  # Dep 4
        ]

        for i, dep in enumerate(dependents[:4]):
            if i < len(dep_fields):
                fn, ln, ssn, rel = dep_fields[i]
                self.field_values[fn] = dep.get("first_name", "")
                self.field_values[ln] = dep.get("last_name", "")
                self.field_values[ssn] = dep.get("ssn", "").replace("-", "")
                self.field_values[rel] = dep.get("relationship", "")

    def _add_income_fields(self):
        """Add income line values."""
        d = self.data

        # Line 1a: Wages
        self.field_values["f1_47"] = str(round_to_whole(d.wages))

        # Line 1z: Total wages (sum of 1a-1h)
        total_wages = d.wages + d.other_income
        self.field_values["f1_57"] = str(round_to_whole(total_wages))

        # Line 2a: Tax-exempt interest
        if d.tax_exempt_interest > 0:
            self.field_values["f1_58"] = str(round_to_whole(d.tax_exempt_interest))

        # Line 2b: Taxable interest
        if d.taxable_interest > 0:
            self.field_values["f1_59"] = str(round_to_whole(d.taxable_interest))

        # Line 3a: Qualified dividends
        if d.qualified_dividends > 0:
            self.field_values["f1_60"] = str(round_to_whole(d.qualified_dividends))

        # Line 3b: Ordinary dividends
        if d.ordinary_dividends > 0:
            self.field_values["f1_61"] = str(round_to_whole(d.ordinary_dividends))

        # Line 4a/4b: IRA distributions
        if d.ira_distributions > 0:
            self.field_values["f1_62"] = str(round_to_whole(d.ira_distributions))
            self.field_values["f1_63"] = str(round_to_whole(d.ira_taxable))

        # Line 5a/5b: Pensions
        if d.pensions > 0:
            self.field_values["f1_65"] = str(round_to_whole(d.pensions))
            self.field_values["f1_66"] = str(round_to_whole(d.pensions_taxable))

        # Line 6a/6b: Social Security
        if d.social_security > 0:
            self.field_values["f1_68"] = str(round_to_whole(d.social_security))
            self.field_values["f1_69"] = str(round_to_whole(d.social_security_taxable))

    def _add_calculated_fields(self):
        """Add calculated line values."""
        d = self.data

        # Line 9: Total income
        self.field_values["f1_73"] = str(round_to_whole(d.total_income))

        # Line 11: AGI
        self.field_values["f1_75"] = str(round_to_whole(d.agi))

        # Line 12: Standard deduction
        self.field_values["f2_02"] = str(round_to_whole(d.standard_deduction))

        # Line 14: Taxable income (Note: This might be Line 15 on some form versions)
        self.field_values["f2_05"] = str(round_to_whole(d.taxable_income))

        # Line 16: Tax
        self.field_values["f2_06"] = str(round_to_whole(d.tax))

        # Line 18: Total tax (same as 16 for simple returns)
        self.field_values["f2_10"] = str(round_to_whole(d.tax))

        # Line 19: Child Tax Credit
        if d.child_tax_credit > 0:
            self.field_values["f2_11"] = str(round_to_whole(d.child_tax_credit))

        # Line 21: Total credits
        total_credits = d.child_tax_credit + d.other_credits
        if total_credits > 0:
            self.field_values["f2_13"] = str(round_to_whole(total_credits))

        # Line 22: Tax after credits
        self.field_values["f2_14"] = str(round_to_whole(d.total_tax))

        # Line 24: Total tax due
        self.field_values["f2_16"] = str(round_to_whole(d.total_tax))

    def _add_payment_fields(self):
        """Add payment and withholding fields."""
        d = self.data

        # Line 25a: W-2 withholding
        self.field_values["f2_17"] = str(round_to_whole(d.federal_withheld_w2))

        # Line 25b: 1099 withholding
        if d.federal_withheld_1099 > 0:
            self.field_values["f2_18"] = str(round_to_whole(d.federal_withheld_1099))

        # Line 25c: Other withholding
        if d.other_withholding > 0:
            self.field_values["f2_19"] = str(round_to_whole(d.other_withholding))

        # Line 25d: Total withholding
        total_withholding = d.federal_withheld_w2 + d.federal_withheld_1099 + d.other_withholding
        self.field_values["f2_20"] = str(round_to_whole(total_withholding))

        # Line 26: Estimated payments
        if d.estimated_payments > 0:
            self.field_values["f2_21"] = str(round_to_whole(d.estimated_payments))

        # Line 33: Total payments
        self.field_values["f2_29"] = str(round_to_whole(d.total_payments))

    def _add_refund_fields(self):
        """Add refund or amount owed fields."""
        d = self.data
        refund_config = self.config.get("refund", {})

        if d.refund > 0:
            # Line 34: Overpayment
            self.field_values["f2_30"] = str(round_to_whole(d.refund))
            # Line 35a: Refund amount
            self.field_values["f2_31"] = str(round_to_whole(d.refund))

            # Direct deposit info
            dd = refund_config.get("direct_deposit", False)
            # Handle both formats: direct_deposit as bool with routing at refund level,
            # or direct_deposit as dict containing routing info
            if isinstance(dd, dict):
                routing = dd.get("routing_number", "")
                account = dd.get("account_number", "")
                acct_type = dd.get("account_type", "checking")
            elif dd or refund_config.get("routing_number"):
                routing = refund_config.get("routing_number", "")
                account = refund_config.get("account_number", "")
                acct_type = refund_config.get("account_type", "checking")
            else:
                routing = ""

            if routing:

                self.field_values["f2_32"] = routing
                self.field_values["f2_33"] = account

                if acct_type == "checking":
                    self.checkbox_values["c2_16[0]"] = "/1"
                else:
                    self.checkbox_values["c2_16[1]"] = "/2"
        else:
            # Line 37: Amount owed
            self.field_values["f2_35"] = str(round_to_whole(d.amount_owed))

    def _add_checkboxes(self):
        """Add various checkbox values."""
        # Presidential campaign fund
        pcf = self.config.get("presidential_campaign_fund", {})
        if isinstance(pcf, bool) and pcf:
            self.checkbox_values["c1_6[0]"] = "/1"
        elif isinstance(pcf, dict):
            if pcf.get("taxpayer"):
                self.checkbox_values["c1_6[0]"] = "/1"
            if pcf.get("spouse"):
                self.checkbox_values["c1_7[0]"] = "/1"

        # Digital assets - default to No
        da = self.config.get("digital_assets", {})
        if da.get("received_sold_exchanged_or_disposed") or da.get("yes"):
            self.checkbox_values["c1_10[0]"] = "/1"
        else:
            self.checkbox_values["c1_10[1]"] = "/2"

        # Third party designee - default to No
        tpd = self.config.get("third_party_designee", {})
        if tpd.get("authorize") or tpd.get("yes"):
            self.checkbox_values["c2_17[0]"] = "/1"
            if tpd.get("name"):
                self.field_values["f2_37"] = tpd["name"]
            if tpd.get("phone"):
                self.field_values["f2_38"] = tpd["phone"]
            if tpd.get("pin"):
                self.field_values["f2_39"] = tpd["pin"]
        else:
            self.checkbox_values["c2_17[1]"] = "/2"

    def fill_pdf(self, output_path: str):
        """Fill PDF and save to output path."""
        reader = PdfReader(FORM_PATH)
        writer = PdfWriter()
        writer.clone_document_from_reader(reader)

        # Get all PDF field paths
        pdf_fields = reader.get_fields()

        # Build mapping from short codes to full paths
        field_path_map = {}
        for full_path in pdf_fields.keys():
            parts = full_path.split(".")
            if len(parts) >= 3:
                short_name = parts[-1].replace("[0]", "")
                field_path_map[short_name] = full_path

        # Convert field values to full paths
        full_path_values = {}
        for short_code, value in self.field_values.items():
            if short_code in field_path_map:
                full_path_values[field_path_map[short_code]] = value

        # Handle checkboxes
        for field_suffix, state_value in self.checkbox_values.items():
            for full_path in pdf_fields.keys():
                if field_suffix in full_path:
                    if "Checkbox_ReadOrder" in field_suffix:
                        if "Checkbox_ReadOrder" in full_path and full_path.endswith(field_suffix.split(".")[-1]):
                            full_path_values[full_path] = state_value
                            break
                    else:
                        if "Checkbox_ReadOrder" not in full_path and full_path.endswith(field_suffix):
                            full_path_values[full_path] = state_value
                            break

        # Update form fields
        for page in writer.pages:
            writer.update_page_form_field_values(page, full_path_values)

        # Set NeedAppearances flag
        if "/AcroForm" in writer._root_object:
            writer._root_object["/AcroForm"][NameObject("/NeedAppearances")] = BooleanObject(True)

        # Save
        with open(output_path, "wb") as f:
            writer.write(f)


# =============================================================================
# Output
# =============================================================================

def print_summary(config: dict, data: TaxData):
    """Print tax return summary."""
    tp = config.get("taxpayer", {})

    print("\n" + "=" * 55)
    print("1040 TAX RETURN SUMMARY")
    print("=" * 55)
    print(f"Taxpayer: {tp.get('first_name', '')} {tp.get('last_name', '')}")
    print(f"Filing Status: {data.filing_status.replace('_', ' ').title()}")

    dependents = config.get("dependents", [])
    if dependents:
        names = ", ".join(f"{d.get('first_name', '')} {d.get('last_name', '')}" for d in dependents)
        print(f"Dependents: {names}")

    print()
    print("INCOME")
    print(f"  {'Wages (Line 1a):':<32} ${data.wages:>12,.2f}")

    if data.taxable_interest > 0:
        print(f"  {'Taxable Interest (Line 2b):':<32} ${data.taxable_interest:>12,.2f}")
    if data.ordinary_dividends > 0:
        print(f"  {'Ordinary Dividends (Line 3b):':<32} ${data.ordinary_dividends:>12,.2f}")
    if data.ira_taxable > 0:
        print(f"  {'IRA Distributions (Line 4b):':<32} ${data.ira_taxable:>12,.2f}")
    if data.pensions_taxable > 0:
        print(f"  {'Pensions (Line 5b):':<32} ${data.pensions_taxable:>12,.2f}")
    if data.social_security_taxable > 0:
        print(f"  {'Social Security (Line 6b):':<32} ${data.social_security_taxable:>12,.2f}")

    print(f"  {'-' * 46}")
    print(f"  {'Total Income (Line 9):':<32} ${data.total_income:>12,.2f}")

    print()
    print("DEDUCTIONS & TAXABLE INCOME")
    print(f"  {'AGI (Line 11):':<32} ${data.agi:>12,.2f}")
    print(f"  {'Standard Deduction (Line 12):':<32} ${data.standard_deduction:>12,.2f}")
    print(f"  {'Taxable Income (Line 15):':<32} ${data.taxable_income:>12,.2f}")

    print()
    print("TAX & CREDITS")
    print(f"  {'Tax (Line 16):':<32} ${data.tax:>12,.2f}")
    if data.child_tax_credit > 0:
        print(f"  {'Child Tax Credit (Line 19):':<32} -${data.child_tax_credit:>11,.2f}")
    print(f"  {'Tax After Credits (Line 24):':<32} ${data.total_tax:>12,.2f}")

    print()
    print("PAYMENTS")
    print(f"  {'Federal Withholding (Line 25):':<32} ${data.federal_withheld_w2 + data.federal_withheld_1099:>12,.2f}")
    if data.estimated_payments > 0:
        print(f"  {'Estimated Payments (Line 26):':<32} ${data.estimated_payments:>12,.2f}")
    print(f"  {'Total Payments (Line 33):':<32} ${data.total_payments:>12,.2f}")

    print()
    print("=" * 55)
    if data.refund > 0:
        print(f"  {'REFUND (Line 34):':<32} ${data.refund:>12,.2f}")
    else:
        print(f"  {'AMOUNT OWED (Line 37):':<32} ${data.amount_owed:>12,.2f}")
    print("=" * 55)


# =============================================================================
# Main
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Schema-driven 1040 form filler")
    parser.add_argument("config", help="Path to JSON config file")
    parser.add_argument("--output", "-o", default="filled_1040.pdf", help="Output PDF path")
    parser.add_argument("--summary-only", "-s", action="store_true", help="Print summary only")
    args = parser.parse_args()

    # Load files
    with open(args.config) as f:
        config = json.load(f)
    with open(SCHEMA_PATH) as f:
        schema = json.load(f)
    with open(TAX_TABLES_PATH) as f:
        tax_tables = json.load(f)

    # Process config and calculate
    tax_calc = TaxCalculator(tax_tables)
    processor = ConfigProcessor(config, tax_calc)
    data = processor.process()

    # Print summary
    print_summary(config, data)

    # Generate PDF
    if not args.summary_only:
        filler = PDFFiller(config, data, schema)
        filler.build_field_values()
        filler.fill_pdf(args.output)
        print(f"\nFilled form saved to: {args.output}")


if __name__ == "__main__":
    main()
