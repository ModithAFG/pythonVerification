"""
Advanced field mapping and verification utilities for cross-referencing
aggregated data with source documents.
"""

import json
from typing import Dict, List, Any, Optional
from pathlib import Path
import re


class FieldMapper:
    """Maps fields between aggregated JSON and source documents."""
    
    # Define field mappings between aggregated and source formats
    FIELD_MAPPINGS = {
        'personal': {
            'first_name': ['firstName', 'first_name', 'given_name', 'givenName'],
            'last_name': ['lastName', 'last_name', 'surname', 'familyName'],
            'date_of_birth': ['dateOfBirth', 'date_of_birth', 'dob', 'birthDate'],
            'drivers_licence_number': ['licenseNumber', 'licence_number', 'driverLicenseNumber'],
            'medicare_number': ['medicareNumber', 'medicare_number', 'medicareCardNumber'],
            'phone_number': ['phoneNumber', 'phone', 'mobile', 'contactNumber'],
            'email': ['email', 'emailAddress', 'email_address'],
            'current_address': ['address', 'residentialAddress', 'current_address']
        },
        'employment': {
            'employer_name': ['employerName', 'employer', 'companyName', 'employer_name'],
            'employer_abn': ['abn', 'employerABN', 'employer_abn', 'abnNumber'],
            'annual_salary': ['annualSalary', 'salary', 'annual_salary', 'grossSalary'],
            'job_title': ['jobTitle', 'position', 'title', 'role']
        },
        'asset': {
            'account_number': ['accountNumber', 'account_number', 'acctNumber'],
            'bsb': ['bsb', 'bsbNumber', 'BSB'],
            'estimated_value': ['balance', 'currentBalance', 'value', 'amount'],
            'financial_institution': ['bank', 'institution', 'financialInstitution']
        },
        'liability': {
            'account_number': ['accountNumber', 'account_number', 'loanNumber'],
            'creditor_name': ['creditor', 'lender', 'bank', 'financialInstitution'],
            'current_balance': ['balance', 'currentBalance', 'outstandingBalance'],
            'payment_amount': ['payment', 'monthlyPayment', 'repayment']
        }
    }
    
    @staticmethod
    def get_possible_field_names(section: str, field: str) -> List[str]:
        """Get all possible field name variations for a given field."""
        if section in FieldMapper.FIELD_MAPPINGS:
            return FieldMapper.FIELD_MAPPINGS[section].get(field, [field])
        return [field]


class DocumentMatcher:
    """Matches aggregated data with source documents."""
    
    def __init__(self, source_data: Dict[str, Any]):
        self.source_data = source_data
        
    def find_matching_documents(self, criteria: Dict[str, Any]) -> List[str]:
        """
        Find source documents that match given criteria.
        
        Args:
            criteria: Dict of field-value pairs to match
            
        Returns:
            List of matching document names
        """
        matching_docs = []
        
        for doc_name, doc_data in self.source_data.items():
            if self._document_matches(doc_data, criteria):
                matching_docs.append(doc_name)
        
        return matching_docs
    
    def _document_matches(self, doc_data: Any, criteria: Dict[str, Any]) -> bool:
        """Check if a document matches all criteria."""
        for field, value in criteria.items():
            if not self._find_value_in_document(doc_data, value):
                return False
        return True
    
    def _find_value_in_document(self, data: Any, search_value: Any) -> bool:
        """Recursively search for a value in document data."""
        if isinstance(data, dict):
            for val in data.values():
                if self._values_equal(val, search_value):
                    return True
                if self._find_value_in_document(val, search_value):
                    return True
        elif isinstance(data, list):
            for item in data:
                if self._find_value_in_document(item, search_value):
                    return True
        elif self._values_equal(data, search_value):
            return True
        
        return False
    
    def _values_equal(self, val1: Any, val2: Any) -> bool:
        """Check if two values are equal (with normalization)."""
        if val1 is None or val2 is None:
            return False
        
        # Try numeric comparison first (handles rounding differences)
        try:
            num1 = float(val1)
            num2 = float(val2)
            # Use relative tolerance of 0.1% or absolute tolerance of 0.01
            rel_tolerance = 0.001  # 0.1%
            abs_tolerance = 0.01
            max_val = max(abs(num1), abs(num2))
            tolerance = max(abs_tolerance, max_val * rel_tolerance)
            
            if abs(num1 - num2) <= tolerance:
                return True
        except (ValueError, TypeError):
            # Not numeric values, continue with string comparison
            pass
        
        # Convert to strings and strip whitespace
        str1 = str(val1).strip()
        str2 = str(val2).strip()
        
        # Handle date timestamps - strip everything after 'T' (before lowercasing)
        if 'T' in str1:
            str1 = str1.split('T')[0]
        if 'T' in str2:
            str2 = str2.split('T')[0]
        
        # Now lowercase
        str1 = str1.lower()
        str2 = str2.lower()
        
        # Remove common separators for comparison (including '/')
        str1_clean = re.sub(r'[\s\-\.\(\)/]', '', str1)
        str2_clean = re.sub(r'[\s\-\.\(\)/]', '', str2)
        
        return str1_clean == str2_clean or str1 == str2


class CrossReferenceValidator:
    """Validates data consistency across multiple source documents."""
    
    def __init__(self, aggregated_data: Dict, source_data: Dict):
        self.aggregated_data = aggregated_data
        self.source_data = source_data
        self.matcher = DocumentMatcher(source_data)
        self.doc_name_mapping = self._build_doc_mapping()
        
    def _build_doc_mapping(self) -> Dict[str, str]:
        """Build mapping from new_file_name to original source filename."""
        mapping = {}
        
        def scan_for_docs(data):
            if isinstance(data, dict):
                if 'new_file_name' in data and 'store_path' in data:
                    new_name = data['new_file_name']
                    store_path = data['store_path']
                    # Extract original filename from store path
                    # e.g., "volt-docs/payslip_james_volt_001_20260205_131039_1619.pdf"
                    original_name = store_path.split('/')[-1].replace('.pdf', '')
                    mapping[new_name] = original_name
                
                for value in data.values():
                    scan_for_docs(value)
            elif isinstance(data, list):
                for item in data:
                    scan_for_docs(item)
        
        scan_for_docs(self.aggregated_data)
        return mapping
        
    def validate_personal_consistency(self) -> Dict[str, Any]:
        """Validate that personal info is consistent across all documents."""
        results = {
            'consistent': True,
            'inconsistencies': [],
            'verified_fields': []
        }
        
        personal = self.aggregated_data.get('personal', {}).get('structured', {}).get('result', {})
        items = personal.get('items', [])
        
        if not items:
            return results
        
        # Check all applicants, not just the first one
        for person in items:
            person_name = f"{person.get('first_name', '')} {person.get('last_name', '')}".strip()
            
            # Fields to verify
            fields_to_verify = {
                'first_name': person.get('first_name'),
                'last_name': person.get('last_name'),
                'date_of_birth': person.get('date_of_birth')
            }
            
            # Check each field appears consistently in source documents
            for field, value in fields_to_verify.items():
                if not value:
                    continue
                    
                appearances = self._count_field_appearances(value)
                
                if appearances > 1:
                    results['verified_fields'].append({
                        'applicant': person_name,
                        'field': field,
                        'value': value,
                        'occurrences': appearances,
                        'status': 'consistent'
                    })
                elif appearances == 1:
                    results['verified_fields'].append({
                        'applicant': person_name,
                        'field': field,
                        'value': value,
                        'occurrences': 1,
                        'status': 'single_source'
                    })
                else:
                    results['consistent'] = False
                    results['inconsistencies'].append({
                        'applicant': person_name,
                        'field': field,
                        'value': value,
                        'issue': 'Not found in any source document'
                    })
        
        return results
    
    def validate_employment_payslip_match(self) -> Dict[str, Any]:
        """Validate employment data matches payslip information."""
        results = {
            'matched': True,
            'mismatches': [],
            'matches': []
        }
        
        employment = self.aggregated_data.get('employment', {}).get('structured', {}).get('result', {})
        employment_items = employment.get('items', [])
        
        if not employment_items:
            return results
        
        # Find payslip documents
        payslip_docs = [name for name in self.source_data.keys() 
                       if 'payslip' in name.lower()]
        
        # Build a map of applicant_id to applicant name from personal section
        applicant_map = {}
        personal = self.aggregated_data.get('personal', {}).get('structured', {}).get('result', {})
        personal_items = personal.get('items', [])
        for person in personal_items:
            applicant_id = person.get('applicant_id')
            name = f"{person.get('first_name', '')} {person.get('last_name', '')}".strip()
            if applicant_id:
                applicant_map[applicant_id] = name
        
        # Check each employment record
        for emp in employment_items:
            employer_name = emp.get('employer_name')
            annual_salary = emp.get('annual_salary')
            
            # Try to get employee name from applicant_id
            applicant_id = emp.get('applicant_id')
            employee_name = applicant_map.get(applicant_id)
            
            # If still no name, try to infer from the employment record's first/last name fields
            if not employee_name:
                emp_first = emp.get('first_name')
                emp_last = emp.get('last_name')
                if emp_first and emp_last:
                    employee_name = f"{emp_first} {emp_last}".strip()
                elif emp.get('employee_name'):
                    employee_name = emp.get('employee_name')
                else:
                    # Try to match with any personal record by checking payslips
                    employee_name = 'Unknown'
            
            matched_for_this_employment = False
            
            for doc_name in payslip_docs:
                doc_data = self.source_data[doc_name]
                
                # Check employer name
                employer_match = self._check_field_match(
                    doc_data, 
                    employer_name,
                    ['employer', 'employerName', 'employer_name', 'company', 'companyName', 'company_name']
                )
                
                # Check salary
                salary_match = self._check_field_match(
                    doc_data,
                    annual_salary,
                    ['annualSalary', 'annual_salary', 'salary', 'grossPay', 'gross_pay']
                )
                
                if employer_match and salary_match:
                    matched_for_this_employment = True
                    
                    # If employee name is still Unknown, try to infer from payslip filename
                    if employee_name == 'Unknown':
                        # Try to extract name from filename (e.g., payslip_jim_johnson_...)
                        doc_lower = doc_name.lower()
                        for person in personal_items:
                            first = (person.get('first_name') or '').lower()
                            last = (person.get('last_name') or '').lower()
                            if first and last and f"{first}_{last}" in doc_lower:
                                employee_name = f"{person.get('first_name', '')} {person.get('last_name', '')}".strip()
                                break
                    
                    results['matches'].append({
                        'employee': employee_name,
                        'employer': employer_name,
                        'document': doc_name,
                        'employer_match': employer_match,
                        'salary_match': salary_match
                    })
                    break  # Found a match for this employment, move to next
            
            if not matched_for_this_employment:
                results['matched'] = False
                results['mismatches'].append({
                    'employee': employee_name,
                    'employer': employer_name,
                    'salary': annual_salary,
                    'issue': 'No matching payslip found'
                })
        
        return results
    
    def validate_asset_statement_match(self) -> Dict[str, Any]:
        """Validate asset data matches bank statements."""
        results = {
            'matched': True,
            'matches': [],
            'mismatches': []
        }
        
        assets = self.aggregated_data.get('asset', {}).get('structured', {}).get('result')
        asset_items = assets.get('items', []) if assets else []
        
        # Find bank statement documents
        bank_docs = [name for name in self.source_data.keys() 
                    if 'bank' in name.lower() or 'statement' in name.lower()]
        
        for asset in asset_items:
            account_num = asset.get('account_number')
            if not account_num:
                continue
            
            # Find matching document
            matched = False
            for doc_name in bank_docs:
                doc_data = self.source_data[doc_name]
                
                if self._check_field_match(doc_data, account_num, 
                                          ['accountNumber', 'account_number', 'account', 'acctNum']):
                    matched = True
                    
                    # Verify balance
                    balance = asset.get('estimated_value')
                    balance_match = self._check_field_match(
                        doc_data, balance, ['balance', 'currentBalance', 'closingBalance', 'current_balance', 'closing_balance']
                    )
                    
                    results['matches'].append({
                        'asset': asset.get('asset_name'),
                        'account': account_num,
                        'document': doc_name,
                        'balance_match': balance_match is not None
                    })
                    break
            
            if not matched:
                results['matched'] = False
                asset_name = asset.get('asset_name', 'Unknown Asset')
                account_display = f" ({account_num})" if account_num else " (no account number)"
                results['mismatches'].append({
                    'asset': asset_name + account_display,
                    'account': account_num,
                    'issue': 'No matching source document found'
                })
        
        return results
    
    def _count_field_appearances(self, value: Any) -> int:
        """Count how many source documents contain a specific value."""
        count = 0
        for doc_data in self.source_data.values():
            if self.matcher._find_value_in_document(doc_data, value):
                count += 1
        return count
    
    def _check_field_match(self, doc_data: Any, value: Any, 
                          possible_fields: List[str]) -> Optional[Any]:
        """Check if a value exists in document under any of the possible field names."""
        if not value:
            return None
        
        def search_dict(data: Any, depth: int = 0) -> Optional[Any]:
            if depth > 10:  # Prevent infinite recursion
                return None
                
            if isinstance(data, dict):
                # Check direct field matches
                for field in possible_fields:
                    if field in data:
                        if self.matcher._values_equal(data[field], value):
                            return data[field]
                
                # Recurse into nested dicts
                for v in data.values():
                    result = search_dict(v, depth + 1)
                    if result is not None:
                        return result
            
            elif isinstance(data, list):
                for item in data:
                    result = search_dict(item, depth + 1)
                    if result is not None:
                        return result
            
            return None
        
        return search_dict(doc_data)


def run_advanced_verification(aggregated_json_path: str, test_data_dir: str):
    """Run advanced cross-reference validation."""
    
    print("="*80)
    print("ADVANCED CROSS-REFERENCE VALIDATION")
    print("="*80)
    
    # Load data
    with open(aggregated_json_path, 'r', encoding='utf-8') as f:
        aggregated = json.load(f)
    
    source_data = {}
    for json_file in Path(test_data_dir).glob('**/*.json'):
        with open(json_file, 'r', encoding='utf-8') as f:
            source_data[json_file.stem] = json.load(f)
    
    # Create validator
    validator = CrossReferenceValidator(aggregated, source_data)
    
    # Run validations
    print("\n1. Personal Information Consistency Check")
    print("-" * 80)
    personal_results = validator.validate_personal_consistency()
    print(f"Consistent: {personal_results['consistent']}")
    print(f"Verified Fields: {len(personal_results['verified_fields'])}")
    
    # Group by applicant for display
    applicants = {}
    for field in personal_results['verified_fields']:
        applicant = field.get('applicant', 'Unknown')
        if applicant not in applicants:
            applicants[applicant] = []
        applicants[applicant].append(field)
    
    for applicant, fields in applicants.items():
        print(f"\n  {applicant}:")
        for field in fields:
            print(f"    ✓ {field['field']}: {field['value']} ({field['occurrences']} occurrences)")
    
    if personal_results['inconsistencies']:
        print("\nInconsistencies found:")
        for issue in personal_results['inconsistencies']:
            applicant = issue.get('applicant', 'Unknown')
            print(f"  ✗ {applicant} - {issue['field']}: {issue['issue']}")
    
    print("\n2. Employment-Payslip Match")
    print("-" * 80)
    employment_results = validator.validate_employment_payslip_match()
    print(f"Matched: {employment_results['matched']}")
    print(f"Matches: {len(employment_results['matches'])}")
    for match in employment_results['matches']:
        employee = match.get('employee', 'Unknown')
        employer = match.get('employer', 'Unknown')
        print(f"  ✓ {employee} - {employer}: {match['document']}")
    
    if employment_results['mismatches']:
        print("\nMismatches:")
        for mismatch in employment_results['mismatches']:
            employee = mismatch.get('employee', 'Unknown')
            print(f"  ✗ {employee} - {mismatch.get('employer', 'Unknown')}: {mismatch.get('issue', 'No match')}")
    
    print("\n3. Asset-Statement Match")
    print("-" * 80)
    asset_results = validator.validate_asset_statement_match()
    print(f"Matched: {asset_results['matched']}")
    print(f"Matches: {len(asset_results['matches'])}")
    for match in asset_results['matches']:
        print(f"  ✓ {match['asset']} ({match['account']}): {match['document']}")
    
    if asset_results['mismatches']:
        print("\nMismatches:")
        for mismatch in asset_results['mismatches']:
            print(f"  ✗ {mismatch['asset']}: {mismatch['issue']}")
    
    # Save detailed report
    report = {
        'personal_consistency': personal_results,
        'employment_validation': employment_results,
        'asset_validation': asset_results
    }
    
    with open('advanced_verification_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    
    print("\n" + "="*80)
    print("✓ Advanced verification report saved to: advanced_verification_report.json")
    
    return report


if __name__ == "__main__":
    run_advanced_verification(
        r'toolResults\volt3.json',
        r'testData'
    )
