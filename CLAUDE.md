# 1040 Form Filling Reference

This project contains structured data for programmatically filling out IRS Form 1040.

## Tax Interview Command

**Trigger:** When the user says "do my taxes", "tax interview", "fill my 1040", or uploads tax documents (W-2, 1099), start the tax interview.

**Workflow:**
1. Read and follow `claude_resources/interview_guide.md` for the conversation flow
2. Extract data from any uploaded/attached tax documents (W-2s, 1099-INT, 1099-DIV, etc.)
3. Ask clarifying questions per the guide (filing status, dependents, etc.)
4. If the return is too complex (see "bail out" triggers in the guide), explain why and stop
5. When all info is gathered, create a config file based on `config_template.json`
6. Run: `python3 fill_1040.py <config_file> -o claude_resources/<lastname>_1040_<year>.pdf`
7. Display the tax summary and confirm the output PDF location

**Question format:** Always use the `AskUserQuestion` tool for interview questions instead of plain text. Group related questions together (up to 4 per panel). This provides a cleaner UI with selectable options. Example groupings:
- Filing status + dependents + standard vs itemized deduction
- Other income questions (self-employment, stocks, rental, crypto)
- Age 65+/blind status for additional standard deduction
- Refund delivery method (direct deposit vs check)

**Key files:**
- `claude_resources/interview_guide.md` - Conversation script with 12 phases
- `config_template.json` - Empty config structure
- `claude_resources/config_schema.json` - Full field schema reference
- `fill_1040.py` - PDF generation script

**Supported scenarios:** W-2 wages, 1099-INT interest, 1099-DIV dividends, standard deduction, Child Tax Credit. See interview guide for full scope and bail-out triggers.

## Key Files

| File | Purpose |
|------|---------|
| `claude_resources/manual_field_list.csv` | Maps PDF field codes to form lines and data sources |
| `claude_resources/1040_instructions.json` | IRS instructions indexed by line number |
| `claude_resources/external_docs.json` | References to IRS publications for edge cases |
| `claude_resources/f1040.pdf` | Blank fillable 1040 form |
| `claude_resources/f1040_fields.txt` | Raw PDF field names extracted from the form |

## manual_field_list.csv

This is the primary mapping file. Each row represents one field on the 1040 PDF.

### Columns

| Column | Description |
|--------|-------------|
| `index` | Sequential row number |
| `code` | PDF field identifier (e.g., `f1_47`, `c1_8`). Use this with pypdf to fill the form |
| `type` | Field type: `text`, `checkbox`, or `button` |
| `normalized_label` | Human-readable name with box reference (e.g., `box_1a_wages`) |
| `source` | Where the data comes from (see Data Sources below) |
| `formula` | For calculated fields, how to compute the value |
| `instruction_ref` | Key into `1040_instructions.json` (e.g., `line_1a`) |
| `external_doc_ref` | Key into `external_docs.json` for edge cases |

### Data Sources

The `source` column tells you where to get the value:

**From Tax Documents:**
- `w2.box_1` - W-2 Box 1 (wages)
- `w2.box_2` - W-2 Box 2 (federal tax withheld)
- `1099int.box_1` - 1099-INT Box 1 (taxable interest)
- `1099int.box_8` - 1099-INT Box 8 (tax-exempt interest)
- `1099div.box_1a` - 1099-DIV Box 1a (ordinary dividends)
- `1099div.box_1b` - 1099-DIV Box 1b (qualified dividends)
- `1099r.box_1` - 1099-R Box 1 (distributions)
- `1099r.box_2a` - 1099-R Box 2a (taxable amount)
- `ssa1099.box_5` - SSA-1099 Box 5 (social security benefits)

**Other Sources:**
- `user_input` - Must be provided by the taxpayer
- `checkbox` - Boolean, check if condition applies
- `calculated` - Compute using the `formula` column
- `schedule_1.line_26` - Value from another form/schedule
- `form_2441`, `form_8839`, etc. - Value from another IRS form

### Normalized Label Convention

Labels follow the pattern `box_<line>_<description>`:
- `box_1a_wages` → Line 1a, W-2 wages
- `box_2b_taxable_interest` → Line 2b, taxable interest
- `box_11a_adjusted_gross_income` → Line 11, AGI

### Example: Filling Line 1a (Wages)

```csv
88,f1_47,text,box_1a_wages,w2.box_1,,line_1a,
```

This tells you:
1. Use PDF field `f1_47`
2. Get the value from W-2 Box 1
3. Look up `line_1a` in instructions JSON if you need guidance

## 1040_instructions.json

Contains IRS instructions organized by section and line, plus standard deduction amounts.

### Structure

```json
{
  "sections": {
    "filing_status": { "title": "...", "preview": "..." },
    "income": { ... }
  },
  "lines": {
    "line_1a": {
      "header": "Line 1a",
      "title": "Total Amount From Form(s) W-2, Box 1",
      "content": "Enter the total amount from Form(s) W-2, box 1..."
    },
    "standard_deduction": {
      "tax_year": 2025,
      "amounts": { "single": 15750, "married_filing_jointly": 31500, ... },
      "additional_amounts": { "age_65_or_older": {...}, "blind": {...}, "enhanced_senior_deduction": {...} },
      "dependent_rules": { "minimum_amount": 1350, "earned_income_plus": 450, ... },
      "exceptions": { "spouse_itemizes_separately": "...", "dual_status_alien": "..." }
    }
  }
}
```

### Standard Deduction Lookup

The `standard_deduction` key in `lines` contains all deduction amounts:

| Key Path | Description |
|----------|-------------|
| `amounts.<filing_status>` | Base deduction by filing status (e.g., `single`, `married_filing_jointly`) |
| `additional_amounts.age_65_or_older` | Extra deduction for taxpayers 65+ |
| `additional_amounts.blind` | Extra deduction for blind taxpayers |
| `additional_amounts.enhanced_senior_deduction` | New 2025-2028 senior deduction ($6,000) with phase-out thresholds |
| `dependent_rules` | Rules for computing dependent's standard deduction |
| `exceptions` | Situations where standard deduction is zero |

### Usage

When processing a field, use `instruction_ref` to look up guidance:

```python
field = csv_row  # e.g., box_1a_wages
ref = field['instruction_ref']  # "line_1a"
instructions = json_data['lines'].get(ref)
# Returns title and content explaining what goes in this field
```

## external_docs.json

References IRS publications for special situations (combat zones, deceased taxpayers, etc.).

### Structure

```json
{
  "documents": {
    "pub_3": {
      "title": "Publication 3 - Armed Forces' Tax Guide",
      "description": "...",
      "url_html": "https://www.irs.gov/publications/p3",
      "applies_to": ["combat_zone_name", "nontaxable_combat_pay_election"]
    }
  }
}
```

## Workflow for Filling a 1040

1. **Parse tax documents** (W-2s, 1099s) to extract values
2. **Iterate through CSV rows** in order
3. **For each field:**
   - If `source` references a tax document → use that value
   - If `source` is `calculated` → evaluate the `formula`
   - If `source` is `user_input` → prompt or use provided data
   - If `source` is `checkbox` → set based on taxpayer situation
4. **Use `code` column** to write values to the PDF
5. **Consult `instruction_ref`** when logic is unclear

## Validation

Run `scripts/validate_field_mappings.py` to check that:
- All `instruction_ref` values exist in the instructions JSON
- All `external_doc_ref` values exist in external_docs.json
- Calculated fields have formulas
- Source values are recognized
