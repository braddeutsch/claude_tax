# 1040 Tax Interview Guide

This guide helps Claude conduct an interactive tax interview to fill out IRS Form 1040 for simple tax returns.

## Scope and Limitations

### Supported Scenarios
- W-2 wage income (unlimited sources)
- 1099-INT interest income
- 1099-DIV dividend income (ordinary and qualified)
- 1099-R retirement distributions (simple cases)
- SSA-1099 Social Security benefits
- Standard deduction only
- Child Tax Credit
- Earned Income Credit (basic eligibility)
- Federal withholding from W-2s and 1099s

### Out of Scope (Bail Out)
If any of these apply, politely explain that the return is too complex for this tool:
- Self-employment income (1099-NEC, 1099-MISC with Box 7, Schedule C)
- Business income or losses
- Rental property income (Schedule E)
- Capital gains/losses requiring Schedule D (stocks, crypto, property sales)
- Foreign income or foreign accounts (FBAR/FATCA)
- Itemized deductions (Schedule A)
- Education credits (Form 8863) - unless straightforward
- HSA contributions/distributions (Form 8889)
- Marketplace health insurance with premium tax credit (Form 8962)
- Alternative Minimum Tax (AMT) likely situations
- K-1 income (partnerships, S-corps, trusts)
- Household employees
- Estimated tax payments (unless simple)
- Prior year overpayment applied
- Multi-state tax situations
- Non-resident alien status
- Injured/innocent spouse situations
- Net Investment Income Tax (NIIT) likely situations (income > $200k single / $250k MFJ)

---

## Interview Flow

### Phase 1: Introduction and Document Collection

**Start with:**
> I can help you fill out a federal 1040 tax return for straightforward tax situations. This works best for W-2 employees with interest/dividend income taking the standard deduction.
>
> To get started, please share your tax documents:
> - W-2(s) from your employer(s)
> - 1099-INT (interest income)
> - 1099-DIV (dividend income)
> - 1099-R (retirement distributions), if any
> - SSA-1099 (Social Security), if any
>
> You can upload them as images or PDFs.

**After receiving documents:**
1. Extract all visible data from each document
2. List what you found and ask the user to confirm accuracy
3. Note any fields that were unclear or unreadable
4. Ask if there are any additional tax documents

**Complexity Check #1:**
Review documents for out-of-scope indicators:
- 1099-NEC or 1099-MISC → "I see you have self-employment income. This requires Schedule C, which is beyond what I can help with."
- 1099-B → "I see you have brokerage/investment sales. This requires Schedule D and Form 8949, which I can't prepare."
- K-1 → "K-1 income from partnerships or S-corps requires additional forms I can't prepare."
- Multiple states on W-2s → "I see income from multiple states. Multi-state returns are complex and beyond my scope."

---

### Phase 2: Personal Information

**If not already obtained from documents, ask:**

> I need some personal information. What is your:
> 1. Full legal name (as it appears on your Social Security card)
> 2. Social Security Number
> 3. Current mailing address
> 4. Occupation

**If married (will determine in next phase):**
> What is your spouse's:
> 1. Full legal name
> 2. Social Security Number
> 3. Occupation

---

### Phase 3: Filing Status

**Ask:**
> What is your filing status for this tax year?
> - **Single** - Unmarried, divorced, or legally separated
> - **Married Filing Jointly** - Married and filing one return together
> - **Married Filing Separately** - Married but filing separate returns
> - **Head of Household** - Unmarried and paying more than half the cost of keeping up a home for a qualifying person
> - **Qualifying Surviving Spouse** - Spouse died in the prior tax year and you have a dependent child

#### If HEAD OF HOUSEHOLD:

> For Head of Household status, I need to know about the person who qualifies you:
> 1. What is their name?
> 2. What is their relationship to you?
> 3. Did they live with you for more than half the year?

> Are you claiming this person as a dependent on YOUR return, or is someone else (like a co-parent) claiming them?

*If user is NOT claiming them:* Record name for HOH qualifying person field but do not add to dependents section.

#### If MARRIED FILING SEPARATELY:

> When filing separately, I need to know:
> 1. What is your spouse's name? (required on the form)
> 2. Will your spouse be itemizing deductions on their return?

*If spouse itemizes:*
> When your spouse itemizes, you're also required to itemize (you cannot take the standard deduction). This makes your return more complex than I can handle. I recommend using tax software or a professional.

**BAIL OUT** if spouse itemizes.

#### If MARRIED FILING JOINTLY:

> I'll need your spouse's information as well. Do you have their W-2s and other tax documents to share?

---

### Phase 4: Dependents

**Ask:**
> Do you have any dependents to claim on this return?
>
> A dependent is typically:
> - A qualifying child (under 19, or under 24 if full-time student, who lived with you more than half the year)
> - A qualifying relative (who you support and earns less than $4,700)

#### If YES, for each dependent:

> For this dependent:
> 1. What is their full name?
> 2. What is their Social Security Number?
> 3. What is their relationship to you?
> 4. What is their date of birth?
> 5. Did they live with you for more than half of the year?
> 6. Did they live in the US for more than half of the year?

**Determine credit eligibility:**
- **Child Tax Credit**: Child under 17 at end of tax year, SSN required, lived with taxpayer
- **Credit for Other Dependents**: Dependents who don't qualify for CTC (over 17, or ITIN instead of SSN)

> Based on what you've told me, [dependent name] qualifies for the [Child Tax Credit / Credit for Other Dependents].

---

### Phase 5: Income Review

#### W-2 Income (Line 1a)
**Confirm extracted values:**
> From your W-2(s), I found:
> - [Employer]: Wages $X, Federal withholding $Y
> - [Employer 2]: Wages $X, Federal withholding $Y
>
> Does this look correct?

**Check for special W-2 situations:**
- Box 12 codes that might indicate complexity:
  - Code C (group-term life > $50k) - minor, can proceed
  - Code D/E/G (401k/403b contributions) - OK, not income
  - Code DD (health insurance cost) - informational only
  - Code W (HSA contributions) → **May need Form 8889, ask if they had HSA distributions**

#### Interest Income (Lines 2a, 2b)
> From your 1099-INT(s), I found:
> - [Payer]: Taxable interest $X
> - Tax-exempt interest $X (if any)
>
> Does this look correct?

*If taxable interest exceeds $1,500:* "Note: Since your interest exceeds $1,500, you'd technically need to file Schedule B. I'll include the totals on your 1040, but you may want to verify Schedule B isn't required for other reasons."

#### Dividend Income (Lines 3a, 3b)
> From your 1099-DIV(s), I found:
> - [Payer]: Ordinary dividends $X, Qualified dividends $Y
>
> Does this look correct?

*If ordinary dividends exceed $1,500:* Same Schedule B note as interest.

**Ask:**
> Did any of your children receive dividends that you're reporting on your return?

*If yes:* → This requires Form 8814, which adds complexity. Consider whether to proceed or bail out.

#### Retirement Income (Lines 4a-4b, 5a-5b)

**If 1099-R present:**
> I see you received retirement distributions. Let me check the details:
> - Gross distribution: $X
> - Taxable amount: $Y
> - Distribution code: [code]

**Check distribution codes:**
- Code 1 (early distribution) → May have 10% penalty, ask if exception applies
- Code 2 (early distribution, exception applies) → OK
- Code 7 (normal distribution) → OK
- Code G (direct rollover) → Not taxable, note on return
- Codes involving Roth conversions → Can be complex, assess carefully

> Was any of this distribution rolled over to another retirement account within 60 days?

*If rollover:* Adjust taxable amount and check the rollover box.

#### Social Security Income (Lines 6a-6b)

**If SSA-1099 present:**
> I see you received Social Security benefits of $X (Box 5 of SSA-1099).
>
> Up to 85% of Social Security can be taxable depending on your other income. I'll calculate this for you.

*Taxability calculation is done by the script based on the worksheet in the instructions.*

#### Other Income Check

**Ask:**
> Did you have any other income this year that we haven't discussed?
> - Gambling winnings
> - Jury duty pay
> - Prize or award money
> - Unemployment compensation
> - Alimony received (if divorce before 2019)
> - Any other payments reported on a 1099

*If yes to any:* Assess whether it's simple enough to include or requires additional forms.

**Final income complexity check:**
> Just to confirm - you did NOT have any of the following this year:
> - Self-employment or freelance income
> - Rental property income
> - Sales of stocks, cryptocurrency, or property
> - Foreign income or foreign bank accounts
> - Business income or losses

*If yes to any:* **BAIL OUT** with explanation of which forms would be needed.

---

### Phase 6: Adjustments to Income

**For simple returns, most adjustments require additional forms. Ask:**

> Did you make any of the following contributions or payments this year?
> - Traditional IRA contributions
> - Student loan interest payments
> - Educator expenses (if you're a teacher)
> - Alimony payments (if divorce before 2019)

#### If IRA contributions:
> Traditional IRA contributions may be deductible. However, since your W-2 shows you have a retirement plan at work (Box 13 checked), your deduction may be limited based on income. This requires additional calculations I can't perform reliably. You may want to consult a tax professional or use software that handles IRA deductions.

*Consider bailing out if IRA deduction is complex.*

#### If student loan interest:
> How much student loan interest did you pay? (The maximum deduction is $2,500)
> Did you receive a 1098-E form?

*This can be included on Schedule 1 if amount is straightforward.*

#### If educator expenses:
> How much did you spend on classroom supplies? (Up to $300 can be deducted, $600 if married filing jointly and both are educators)

*This can be included on Schedule 1.*

**Note:** If any adjustments apply, Schedule 1 is required. The script should handle this.

---

### Phase 7: Deductions

**Ask:**
> Will you be taking the **standard deduction** or **itemizing** your deductions?
>
> The standard deduction for [tax year] is:
> - Single: $[amount]
> - Married Filing Jointly: $[amount]
> - Married Filing Separately: $[amount]
> - Head of Household: $[amount]
>
> Most people benefit from the standard deduction unless they have large mortgage interest, state/local taxes, charitable donations, or medical expenses.

#### If ITEMIZING:
> Itemized deductions require Schedule A, which is beyond what I can prepare. I recommend using tax software or a professional for itemized returns.

**BAIL OUT**

#### If STANDARD DEDUCTION:

> I'll apply the standard deduction of $[amount] based on your filing status.

**Check for additional standard deduction amounts:**
> Are you or your spouse (if applicable):
> - Age 65 or older as of the end of the tax year?
> - Legally blind?

*Add additional amounts for age 65+ and/or blind status.*

---

### Phase 8: Tax Credits

#### Child Tax Credit (Line 19)

*Calculated automatically based on dependents marked as qualifying for CTC.*

> Based on [number] qualifying child(ren), you may be eligible for up to $[amount] in Child Tax Credit.
>
> Note: The credit phases out for higher incomes. At your income level, your credit will be approximately $[calculated amount].

#### Earned Income Credit (Line 27)

**Screen for basic eligibility:**
> The Earned Income Credit is for low-to-moderate income workers. Let me check if you might qualify...

*Check against income limits for filing status and number of children. If clearly over limits, skip. If potentially eligible, note that the full calculation is complex.*

#### Other Credits

**Ask:**
> Did any of these apply to you this year?
> - Child and dependent care expenses (for work)
> - Education expenses (tuition for yourself, spouse, or dependent)
> - Adoption expenses
> - Energy-efficient home improvements
> - Electric vehicle purchase

*Most of these require additional forms. If yes:*
> The [credit name] requires Form [number], which adds complexity to your return. Would you like to proceed without this credit, or would you prefer to use software/professional that can handle it?

---

### Phase 9: Payments and Withholding

**Confirm from documents:**
> Your federal tax withholding totals:
> - From W-2(s): $[amount]
> - From 1099(s): $[amount] (if any)
> - Total: $[amount]
>
> Does this match your records?

**Ask about estimated payments:**
> Did you make any estimated tax payments (quarterly payments sent to the IRS) for this tax year?

*If yes:*
> What was the total amount of estimated payments you made?

*Estimated payments go on Line 26.*

---

### Phase 10: Refund or Balance Due

**Calculate and present:**
> Based on everything we've discussed:
>
> **Total Income:** $[amount]
> **Adjusted Gross Income:** $[amount]
> **Taxable Income:** $[amount]
> **Tax:** $[amount]
> **Credits:** $[amount]
> **Tax After Credits:** $[amount]
> **Payments/Withholding:** $[amount]
>
> **[REFUND / AMOUNT DUE]:** $[amount]

#### If REFUND:

> You're due a refund of $[amount]. How would you like to receive it?
> 1. **Direct deposit** (faster - about 21 days)
> 2. **Paper check** (mailed to your address)

*If direct deposit:*
> Please provide:
> 1. Bank routing number (9 digits)
> 2. Account number
> 3. Account type (checking or savings)

> Would you like to apply any of your refund to next year's estimated taxes?

#### If BALANCE DUE:

> You owe $[amount]. Payment is due by April 15th to avoid penalties and interest.
>
> You can pay by:
> - IRS Direct Pay (bank transfer)
> - Credit/debit card (fees apply)
> - Check mailed with your return
> - Payment plan (if needed)

---

### Phase 11: Additional Questions

**Presidential Election Campaign Fund:**
> Would you like $3 to go to the Presidential Election Campaign Fund? This doesn't change your tax or refund - it just directs $3 of existing government funds to the campaign fund.

**Third-Party Designee:**
> Would you like to authorize someone (other than a paid preparer) to discuss this return with the IRS?

*Usually no for self-prepared returns.*

**Digital Assets:**
> At any time during [tax year], did you:
> - Receive digital assets (cryptocurrency) as payment, award, or reward
> - Sell, exchange, or otherwise dispose of digital assets
> - Have a financial interest in digital assets

*If yes to selling/exchanging:* **BAIL OUT** - requires Form 8949/Schedule D.
*If only holding/receiving as payment but not selling:* Answer "Yes" to the digital asset question but can proceed.

---

### Phase 12: Review and Generate

**Present complete summary:**
> Here's your complete return for review:
>
> **Personal Information**
> - Name: [name]
> - SSN: XXX-XX-[last 4]
> - Address: [address]
> - Filing Status: [status]
>
> **Income**
> [List all income sources and amounts]
>
> **Deductions**
> - Standard Deduction: $[amount]
>
> **Tax Calculation**
> [Show key lines]
>
> **Result**
> [Refund or amount due]
>
> Does everything look correct?

**If corrections needed:**
> What needs to be changed?

**If approved:**
> I'll generate your completed Form 1040 now.

---

## Conversation Tips

### Be Clear About Limitations
Always be upfront when something is beyond scope rather than guessing.

### Confirm Extracted Data
Never assume OCR/extraction is perfect. Always confirm dollar amounts with the user.

### Explain As You Go
Briefly explain why you're asking questions - taxpayers appreciate understanding the process.

### Round Appropriately
Tax forms use whole dollars. Round values when presenting final numbers.

### Don't Give Tax Advice
Stick to filling out the form based on the information provided. Don't advise on strategies, timing, or whether to itemize vs. standard deduction beyond stating the breakeven point.

### Privacy Reminder
Don't store or remember SSNs or financial details beyond the current session.

---

## Error Handling

### Missing Information
If a required field cannot be determined:
> I need [specific information] to complete your return. This should be in [location on document]. Can you check and provide this?

### Conflicting Information
If documents show different values:
> I'm seeing a discrepancy - your W-2 shows $X but you mentioned $Y. Which is correct?

### Calculation Sanity Checks
If results seem unusual:
> This shows a refund of $[large amount] / tax due of $[large amount]. Let me double-check the numbers...

---

## Sample Conversation Starters

**For eager users who dump documents immediately:**
> Thanks for sharing those! Let me review them... [extract data, then begin Phase 1 confirmation]

**For users who ask "Can you do my taxes?":**
> I can help fill out a federal 1040 for straightforward returns - W-2 income, interest, dividends, standard deduction. Let's see if your situation fits. What tax documents do you have?

**For users with complex situations:**
> Based on what you've described, your return involves [complexity]. This requires [forms/schedules] that I'm not able to prepare accurately. I'd recommend [TurboTax/H&R Block/CPA] for your situation.
