# Data Verification System

A comprehensive validation system for verifying AI-generated document extraction outputs against source JSON files.

## 🎯 Overview

This system validates that data extracted by AI/frontend tools matches the original source documents. It performs field-by-field comparison of personal information, identification documents, employment records, assets, and liabilities.

**Key Features:**
- ✓ Personal detail verification (names, DOB, gender, phone, address)
- ✓ ID document matching (drivers license, passport, medicare with format handling)
- ✓ Employment income validation
- ✓ Asset verification (bank accounts with BSB/account numbers)
- ✓ Liability matching (loans, mortgages, credit cards)
- ✓ Source traceability (shows which file contains matching data)
- ✓ Comprehensive reporting (JSON reports with pass/fail/warning status)
- ✓ **Field-type confidence levels** (accuracy per category: Personal, IDs, Employment, Assets, Liabilities)
- ✓ **Management-friendly HTML reports** (visual summaries with verifiable accuracy metrics)

---

## 📦 Installation

**No dependencies required!** Both scripts use only Python standard library.

**Requirements:**
- Python 3.8+
- Your source JSON files (ground truth data)
- Generated JSON files (AI/tool outputs to verify)

---

## 🚀 Usage

### **Option 1: Simple Field-by-Field Verification**

**Script:** `verify_json_data.py` - Standalone verification with clear pass/fail output

```bash
python verify_json_data.py <source_folder> <generated_json> [output_report.json]
```

**Example:**
```bash
python verify_json_data.py testData\mortgage_application_Jim_Sue toolResults\jimAndSue.json report.json
```

**Output:**
```
================================================================================
📋 APPLICANT: Jim Johnson
================================================================================

📝 Personal Information:
  ✓ PASS - First Name: Jim
  ✓ PASS - Last Name: Johnson
  ✓ PASS - Date of Birth: 1980-05-20
  ✓ PASS - Gender: Female
  ✓ PASS - Phone: 0437 504 708
  ✓ PASS - Current Address: 0 Benjamin Esplanade, Stephanieton NSW 2209

🆔 Identification Documents:
  ✓ PASS - Drivers Licence: 35942428
  ✓ PASS - Passport: H8868125
  ✓ PASS - Medicare: 564 086 860 / 7

================================================================================
VERIFICATION SUMMARY
================================================================================

Total Checks: 44
✓ Passed: 39
⚠ Warnings: 5
✗ Failed: 0

📊 Pass Rate: 88.6%
📊 Verifiable Accuracy: 100.0% (39/39 verifiable fields)

================================================================================
CONFIDENCE BY FIELD TYPE
================================================================================

Personal Info:
  ✓ Verified: 12/12 (100.0%)

Identification:
  ✓ Verified: 6/6 (100.0%)

Employment:
  ✓ Verified: 2/2 (100.0%)
  ⚠ Unverifiable: 4 (missing source documents)

Assets:
  ✓ Verified: 15/15 (100.0%)

Liabilities:
  ✓ Verified: 4/4 (100.0%)
  ⚠ Unverifiable: 1 (missing source documents)
```

**Status Indicators:**
- **✓ PASS** - Value found and matches source document
- **⚠ WARNING** - Cannot verify (missing source document)
- **✗ FAIL** - Value does not match any source document
- **⚪ EMPTY** - Field not provided in generated JSON

**Reports Generated:**
- JSON report with detailed verification results
- **HTML report** for management with field-type confidence breakdown

---

### **Option 2: Comprehensive Verification with Detailed Tracing**

**Script:** `run_verification.py` - Advanced verification with source traceability

```bash
python run_verification.py <source_folder> <generated_json> [output_report.json]
```

**Example:**
```bash
python run_verification.py testData\mortgage_application_Jim_Sue toolResults\jimAndSue.json detailed_report.json
```

**Output:**
```
================================================================================
VERIFYING PERSONAL INFORMATION
================================================================================

Verifying: Jim Johnson
  ✓ First Name: Jim
    Found in 28 source document(s) (150 occurrences):
      - payslip_jim_johnson_001.json: first_name
      - drivers_licence_jim_johnson_front.json: first_name
      
  ✓ Driver License (NSW): 35942428
    Found in 2 source document(s):
      - drivers_licence_jim_johnson_front.json: license_number
      - drivers_licence_jim_johnson_back.json: license_number
      
  ✓ Medicare Number: 564 086 860 / 7
    Found in 1 source document(s):
      - medicare_jim_johnson_001.json: medicare_number
```

**Features:**
- Shows exact source file for each field
- Lists all occurrences across documents
- Verifies personal info, IDs, employment, assets, liabilities
- Generates comprehensive JSON report

---

## 📊 Understanding Verification Results

### Status Types

| Status | Meaning | Action Needed |
|--------|---------|---------------|
| **✓ PASS** | Value found in source document and matches exactly | None - verification successful |
| **⚠ WARNING** | Value exists but cannot be verified (missing source doc type) | Check if you need additional source documents (e.g., credit reports) |
| **✗ FAIL** | Value does not match any source document | Review data extraction - possible error |
| **⚪ EMPTY** | Field not provided in generated output | Check if this field should have been extracted |

### Interpreting Confidence Metrics

**Verifiable Accuracy** - The percentage of fields that could be checked against source documents that matched correctly. This excludes warnings (unverifiable fields).

**Example:** If 39 fields passed, 0 failed, and 5 are unverifiable warnings, the verifiable accuracy is **100%** (39/39), even though the overall pass rate is 88.6% (39/44).

**Field-Type Confidence** - Accuracy broken down by category:
- **Personal Info**: Names, DOB, gender, phone, address
- **Identification**: Drivers license, passport, medicare numbers  
- **Employment**: Current employer and salary (from payslips)
- **Assets**: Bank accounts, BSB, account numbers, balances
- **Liabilities**: Loans, mortgages, credit cards, balances

**Report to Management:** Focus on **Verifiable Accuracy** (100%) and per-field-type accuracy rather than overall pass rate, since warnings indicate missing source documents, not AI extraction errors.

### Common Warnings

**Historical Employment:**
- Generated JSON may include employment from tax returns (historical)
- Current payslips only show recent employment
- This is expected behavior - not an error

**Credit Cards without Credit Reports:**
- Cannot verify credit card details without credit report in source data
- Add credit report JSONs to testData folder to verify

---

## 📁 Project Structure

```
talos-python/
│
├── verify_json_data.py          # Simple field-by-field verification
├── run_verification.py          # Comprehensive verification with tracing
│
├── verify_aggregation.py        # Core verification engine (used by run_verification.py)
├── advanced_verification.py     # Advanced validation logic (used by run_verification.py)
│
├── testData/                    # Source JSON files (ground truth)
│   ├── mortgage_application_Jim_Sue/
│   │   ├── drivers_licence_*.json
│   │   ├── passport_*.json
│   │   ├── medicare_*.json
│   │   ├── payslip_*.json
│   │   ├── bank_statement_*.json
│   │   ├── home_loan_statement_*.json
│   │   └── phone_transcript_*.json
│   └── mortgage_application_John_Lender/
│       └── ...
│
├── toolResults/                 # Generated JSON files to verify
│   ├── jimAndSue.json
│   ├── johnLender.json
│   └── ...
│
└── Reports (auto-generated):
    ├── verification_report.json        # Simple verification results
    └── detailed_report.json            # Comprehensive verification with tracing
```

---

## 🔧 How It Works

### Data Verification Process

1. **Load Source Data**
   - Scans testData folder for all JSON files
   - Categorizes by type: identification, employment, assets, liabilities, phone transcripts
   - Indexes all fields for fast searching

2. **Load Generated Data**
   - Reads the generated JSON file
   - Extracts sections: personal, employment, asset, liability, identification

3. **Verify Each Field**
   - **Personal Info:** Matches names, DOB, gender, phone, address
   - **ID Documents:** Verifies drivers license, passport, medicare (with format normalization)
   - **Employment:** Validates employer names and income amounts
   - **Assets:** Matches bank accounts by BSB and account number
   - **Liabilities:** Verifies loans by account number and balance

4. **Smart Matching**
   - **Phone numbers:** Normalizes by removing spaces/dashes (0437 504 708 = 0437504708)
   - **Medicare numbers:** Converts between formats (5640868607 + IRN 7 = 564 086 860 / 7)
   - **Addresses:** Builds composite addresses (street + suburb + state + postcode)
   - **Dollar amounts:** Uses tolerance for balance matching (±$1000)

5. **Generate Report**
   - Status for each field (PASS/WARNING/FAIL)
   - Source document references
   - Summary statistics (pass rate, total checks)
   - Detailed JSON report for auditing

---

## 🎯 Use Cases

### When to Use This System

✓ **Regulatory Compliance**
- Verify mortgage application data accuracy
- Ensure loan details match source documents
- Audit trail for data accuracy

✓ **Data Quality Assurance**
- Validate AI/ML extraction accuracy
- Test frontend tool outputs
- Monitor data pipeline quality

✓ **Development & Testing**
- Verify extraction logic improvements
- Regression testing for data changes
- A/B testing different extraction methods

### Example Scenarios

**Scenario 1: New Applicant Data**
```bash
# Verify Jim & Sue's mortgage application
python verify_json_data.py testData\mortgage_application_Jim_Sue toolResults\jimAndSue.json
# Result: 88.6% pass rate (39/44 checks)
```

**Scenario 2: Detailed Investigation**
```bash
# Get detailed source tracing for John's application
python run_verification.py testData\mortgage_application_John_Lender toolResults\johnLender.json john_detailed.json
# Shows exactly which source file contains each field
```

---

## 📝 JSON Structure Requirements

### Source JSON Files (testData)

**Expected filename patterns:**
- `drivers_licence_<name>_*.json`
- `passport_<name>_*.json`
- `medicare_<name>_*.json`
- `payslip_<name>_*.json`
- `bank_statement_<name>_*.json`
- `home_loan_statement_<name>_*.json`
- `phone_transcript_<name>_*.json`
- `ato_notice_assessment_<name>_*.json`

**Expected fields (examples):**
```json
// drivers_licence
{
  "license_number": "35942428",
  "first_name": "Jim",
  "last_name": "Johnson",
  "date_of_birth": "1980-05-20",
  "address": "0 Benjamin Esplanade",
  "suburb": "Stephanieton",
  "state": "NSW",
  "postcode": "2209"
}

// medicare
{
  "medicare_number": "5640868607",
  "individual_number": "7",
  "first_name": "Jim",
  "last_name": "Johnson",
  "date_of_birth": "1980-05-20"
}

// bank_statement
{
  "bsb": "013-000",
  "account_number": "4291447919",
  "current_balance": 29708.08
}
```

### Generated JSON Structure (toolResults)

**Required sections:**
```json
{
  "personal": {
    "structured": {
      "result": {
        "items": [
          {
            "first_name": "Jim",
            "last_name": "Johnson",
            "date_of_birth": "1980-05-20",
            "gender": "Female",
            "phone_number": "0437 504 708",
            "current_address": "0 Benjamin Esplanade, Stephanieton NSW 2209",
            "drivers_licence_number": "35942428",
            "passport_number": "H8868125",
            "medicare_number": "564 086 860 / 7"
          }
        ]
      }
    }
  },
  "employment": {
    "structured": {
      "result": {
        "items": [...]
      }
    }
  },
  "asset": {
    "structured": {
      "result": {
        "items": [...]
      }
    }
  },
  "liability": {
    "structured": {
      "result": {
        "items": [...]
      }
    }
  }
}
```

---

## 🔧 Extending the System

### Adding New Field Types

Edit [verify_json_data.py](verify_json_data.py) to add new verification fields:

```python
# In verify_applicants() method
personal_checks = [
    ('First Name', applicant.get('first_name')),
    ('Last Name', applicant.get('last_name')),
    # Add your new field here
    ('Middle Name', applicant.get('middle_name')),
]
```

### Adding New Source Document Types

Update the `_load_source_data()` method:

```python
if 'tax_return' in filename:
    source_data['tax_returns'].append({'file': filename, 'data': data})
```

### Custom Matching Logic

Modify the `_find_in_source_*()` methods to add custom matching:

```python
def _find_in_source_custom(self, field_name: str, field_value: str) -> bool:
    # Your custom matching logic here
    return match_found
```

---

## 🐛 Troubleshooting

### Common Issues

**Issue: Medicare numbers not matching**
- **Cause:** Format mismatch (10-digit vs formatted)
- **Solution:** Script automatically converts formats - ensure source has both medicare_number and individual_number/irn fields

**Issue: Addresses not matching**
- **Cause:** Different address formats in source vs generated
- **Solution:** Script builds composite addresses - ensure source has address, suburb, state, postcode fields

**Issue: Historical employment showing as warnings**
- **Cause:** Tax returns show past jobs, not in current payslips
- **Solution:** This is expected - warnings for historical data are normal

**Issue: High failure rate**
- **Cause:** Source files may not contain the extracted data
- **Solution:** Check that source testData folder matches the generated JSON applicants

---

## 📄 License

MIT License - See LICENSE file for details

---

## 🤝 Contributing

To improve verification logic:
1. Test with your data: `python verify_json_data.py <your_source> <your_json>`
2. Review failures in generated report JSON
3. Update matching logic in [verify_json_data.py](verify_json_data.py)
4. Re-test and verify improved pass rate

---

## 📞 Support

For issues or questions:
- Review generated report JSON for detailed failure reasons
- Check source JSON files contain expected fields
- Verify filename patterns match expected format
- Ensure JSON structure matches requirements above
