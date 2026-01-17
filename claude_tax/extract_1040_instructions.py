#!/usr/bin/env python3
"""
Extract and structure IRS 1040 instructions into a parseable JSON format.
"""

import json
import re
from pathlib import Path
from pypdf import PdfReader


def extract_all_text(pdf_path: str) -> str:
    """Extract all text from PDF."""
    reader = PdfReader(pdf_path)
    all_text = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            # Remove the header/footer boilerplate
            lines = text.split('\n')
            cleaned_lines = []
            for line in lines:
                # Skip page headers/footers
                if 'Fileid:' in line or 'MUST be removed before printing' in line:
                    continue
                if re.match(r'^Page \d+ of \d+', line):
                    continue
                cleaned_lines.append(line)
            all_text.append('\n'.join(cleaned_lines))
    return '\n'.join(all_text)


def parse_line_instructions(text: str) -> dict:
    """Parse the text to extract line-by-line instructions."""
    instructions = {}

    # Pattern to match line headers like "Line 1a", "Line 2b", "Lines 5a and 5b"
    # The header is on its own line, followed by the title on subsequent lines
    line_pattern = re.compile(
        r'^(Lines?\s+(\d+[a-z]?)(?:\s*(?:and|through|,)\s*(\d+[a-z]?))?)\s*$',
        re.MULTILINE
    )

    # Find all line sections
    matches = list(line_pattern.finditer(text))

    for i, match in enumerate(matches):
        full_header = match.group(1).strip()
        line_num = match.group(2)
        line_num_end = match.group(3)  # For ranges like "Lines 5a and 5b"

        # Get content until the next line header
        start_pos = match.end()
        if i + 1 < len(matches):
            end_pos = matches[i + 1].start()
        else:
            end_pos = min(start_pos + 5000, len(text))

        raw_content = text[start_pos:end_pos].strip()

        # Split into title and content
        # Title is usually the first 1-3 lines (until we hit a sentence or paragraph)
        lines = raw_content.split('\n')
        title_lines = []
        content_start = 0

        for j, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            # Title lines are typically short headers, content starts with longer explanatory text
            # or lines that start with "Enter", "If you", "You", etc.
            if (len(line) > 60 and not line.isupper()) or \
               line.startswith(('Enter ', 'If you', 'You ', 'Include ', 'Report ', 'Check ', 'See ', 'Use ', 'The ', 'This ')):
                content_start = j
                break
            title_lines.append(line)
            if len(title_lines) >= 4:  # Max title lines
                content_start = j + 1
                break

        title = ' '.join(title_lines).strip()
        content = '\n'.join(lines[content_start:]).strip()

        # Clean up content - remove excessive whitespace
        content = re.sub(r'\n{3,}', '\n\n', content)
        content = content[:3000]  # Limit length

        # Create key
        key = f"line_{line_num}"
        if line_num_end:
            key = f"line_{line_num}_{line_num_end}"

        # Only keep if we have meaningful content
        # Keep only the FIRST occurrence of each line (Form 1040 main instructions)
        if (title or content) and key not in instructions:
            instructions[key] = {
                "header": full_header,
                "title": title,
                "content": content,
            }

    return instructions


def extract_section_headers(text: str) -> dict:
    """Extract major section headers."""
    sections = {}

    # Common section patterns
    section_patterns = [
        (r'Filing Status\s*\n', 'filing_status'),
        (r'Dependents.*?\n', 'dependents'),
        (r'Income\s*\n', 'income'),
        (r'Tax and Credits\s*\n', 'tax_and_credits'),
        (r'Payments\s*\n', 'payments'),
        (r'Refund\s*\n', 'refund'),
        (r'Amount You Owe\s*\n', 'amount_you_owe'),
        (r'Sign Your Return\s*\n', 'sign_your_return'),
    ]

    for pattern, key in section_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            # Get some context after the header
            start = match.end()
            end = min(start + 1000, len(text))
            sections[key] = {
                "title": match.group(0).strip(),
                "start_position": start,
                "preview": text[start:end].strip()[:500]
            }

    return sections


def main():
    pdf_path = Path("/Users/braddeutsch/Projects/claude_test/data/i1040_instructions.pdf")
    output_path = Path("/Users/braddeutsch/Projects/claude_test/data/1040_instructions.json")

    print(f"Reading PDF: {pdf_path}")
    text = extract_all_text(pdf_path)

    print(f"Extracted {len(text)} characters")

    # Save raw text for debugging
    raw_text_path = Path("/Users/braddeutsch/Projects/claude_test/data/1040_instructions_raw.txt")
    with open(raw_text_path, 'w') as f:
        f.write(text)
    print(f"Saved raw text to: {raw_text_path}")

    print("Parsing line instructions...")
    line_instructions = parse_line_instructions(text)
    print(f"Found {len(line_instructions)} line sections")

    print("Extracting section headers...")
    sections = extract_section_headers(text)
    print(f"Found {len(sections)} major sections")

    # Combine into final structure
    result = {
        "source": "IRS Form 1040 Instructions (2025)",
        "sections": sections,
        "lines": line_instructions,
    }

    # Save JSON
    with open(output_path, 'w') as f:
        json.dump(result, f, indent=2)

    print(f"\nSaved structured instructions to: {output_path}")

    # Print summary
    print("\n" + "="*60)
    print("EXTRACTED LINE INSTRUCTIONS:")
    print("="*60)
    for key, info in sorted(line_instructions.items()):
        print(f"  {key}: {info['title'][:50]}...")


if __name__ == "__main__":
    main()
