"""
Verification script to validate aggregated JSON data against source documents.
This script cross-references the volt3.json output with individual document JSONs
to ensure data accuracy and proper synthesis from multiple sources.
"""

import json
import os
from typing import Dict, List, Any, Tuple
from pathlib import Path
from datetime import datetime
import re


class DataVerifier:
    def __init__(self, aggregated_json_path: str, test_data_dir: str):
        """
        Initialize the verifier with paths to aggregated JSON and test data directory.
        
        Args:
            aggregated_json_path: Path to the aggregated JSON file (e.g., volt3.json)
            test_data_dir: Path to directory containing source JSON files
        """
        self.aggregated_json_path = aggregated_json_path
        self.test_data_dir = test_data_dir
        self.aggregated_data = None
        self.source_data = {}
        self.doc_name_mapping = {}
        self.verification_results = {
            'passed': [],
            'failed': [],
            'warnings': [],
            'grouped': {}  # Store results grouped by entity
        }
        self.current_group = None  # Track current verification group
        
    def load_data(self):
        """Load aggregated JSON and all source JSON files."""
        # Load aggregated JSON
        with open(self.aggregated_json_path, 'r', encoding='utf-8') as f:
            self.aggregated_data = json.load(f)
        
        # Load all source JSONs from testData directory (including subdirectories)
        json_files = Path(self.test_data_dir).glob('**/*.json')
        for json_file in json_files:
            with open(json_file, 'r', encoding='utf-8') as f:
                file_key = json_file.stem
                self.source_data[file_key] = json.load(f)
        
        # Create a mapping from new_file_name to original filename
        # Scan the entire aggregated JSON for document references
        self.doc_name_mapping = {}
        self._build_doc_mapping(self.aggregated_data)
        
        print(f"✓ Loaded aggregated JSON: {self.aggregated_json_path}")
        print(f"✓ Loaded {len(self.source_data)} source JSON files")
        print(f"✓ Mapped {len(self.doc_name_mapping)} document names")
    
    def _build_doc_mapping(self, data: Any):
        """Recursively scan for document references and build mapping."""
        if isinstance(data, dict):
            # Check if this is a document reference
            if 'store_path' in data and 'new_file_name' in data:
                new_name = data['new_file_name']
                store_path = data['store_path']
                if store_path and new_name:
                    # Extract original filename from store_path
                    original_name = store_path.split('/')[-1].replace('.pdf', '')
                    self.doc_name_mapping[new_name] = original_name
            
            # Recurse into nested dicts
            for value in data.values():
                self._build_doc_mapping(value)
        
        elif isinstance(data, list):
            # Recurse into lists
            for item in data:
                self._build_doc_mapping(item)
        
    def normalize_string(self, value: Any) -> str:
        """Normalize string for comparison (lowercase, strip whitespace)."""
        if value is None:
            return ""
        return str(value).lower().strip()
    
    def normalize_date(self, date_str: str) -> str:
        """Normalize date to ISO format for comparison."""
        if not date_str:
            return ""
        
        # Handle datetime strings with timestamp (like "1978-11-22T00:00:00")
        if 'T' in str(date_str):
            date_str = str(date_str).split('T')[0]
        
        # Try common date formats
        formats = [
            '%Y-%m-%d',
            '%d/%m/%Y',
            '%d-%m-%Y',
            '%Y/%m/%d',
            '%d.%m.%Y',
            '%d/%m/%y',
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(str(date_str).strip(), fmt)
                return dt.strftime('%Y-%m-%d')
            except ValueError:
                continue
        
        return str(date_str).strip()
    
    def find_value_in_source(self, key_path: str, value: Any, fuzzy: bool = False) -> List[Dict]:
        """
        Search for a value across all source documents.
        
        Args:
            key_path: Dot-notation path of the key (e.g., "personal.first_name")
            value: Value to search for
            fuzzy: Whether to use fuzzy matching
            
        Returns:
            List of matches with document name and location
        """
        matches = []
        normalized_value = self.normalize_string(value)
        
        for doc_name, doc_data in self.source_data.items():
            found = self._search_nested(doc_data, normalized_value, [], doc_name, fuzzy)
            matches.extend(found)
        
        return matches
    
    def _search_nested(self, data: Any, search_value: str, path: List[str], 
                       doc_name: str, fuzzy: bool) -> List[Dict]:
        """Recursively search nested data structures."""
        results = []
        
        if isinstance(data, dict):
            for key, val in data.items():
                current_path = path + [key]
                
                # Check current value with field context
                if self._values_match(val, search_value, fuzzy, field_name=key):
                    results.append({
                        'document': doc_name,
                        'path': '.'.join(current_path),
                        'value': val
                    })
                
                # Recurse into nested structures
                results.extend(self._search_nested(val, search_value, current_path, doc_name, fuzzy))
        
        elif isinstance(data, list):
            for idx, item in enumerate(data):
                current_path = path + [f"[{idx}]"]
                results.extend(self._search_nested(item, search_value, current_path, doc_name, fuzzy))
        
        return results
    
    def _values_match(self, val: Any, search_value: str, fuzzy: bool, field_name: str = None) -> bool:
        """Check if two values match, considering field context."""
        if val is None or search_value is None:
            return False
        
        # Prevent false positives: Don't match BSB/account numbers with transaction amounts
        if field_name:
            field_lower = field_name.lower()
            search_lower = str(search_value).lower()
            
            # Skip transaction fields when searching for BSB, account numbers, IDs
            transaction_fields = ['debit', 'credit', 'balance', 'amount', 'fee', 'charge']
            identifier_patterns = ['bsb', 'account', 'license', 'licence', 'medicare', 'passport', 'abn', 'acn']
            
            # If searching for an identifier-like value (has separators or specific pattern)
            has_separators = any(sep in str(search_value) for sep in ['-', '/', ' '])
            looks_like_id = has_separators or len(str(search_value).replace('-', '').replace(' ', '')) > 6
            
            # Don't match identifiers with transaction amount fields
            if looks_like_id and field_lower in transaction_fields:
                return False
        
        # Try numeric comparison first (handles rounding differences)
        try:
            num_val = float(val)
            num_search = float(search_value)
            # Use relative tolerance of 0.1% or absolute tolerance of 0.01
            # This handles cases like 36405.8 vs 36405.79981786869
            rel_tolerance = 0.001  # 0.1%
            abs_tolerance = 0.01
            max_val = max(abs(num_val), abs(num_search))
            tolerance = max(abs_tolerance, max_val * rel_tolerance)
            
            if abs(num_val - num_search) <= tolerance:
                return True
        except (ValueError, TypeError):
            # Not numeric values, continue with string comparison
            pass
        
        normalized_val = self.normalize_string(val)
        normalized_search = self.normalize_string(search_value)
        
        if not normalized_val or not normalized_search:
            return False
        
        # Try exact match first (with and without separators)
        if normalized_val == normalized_search:
            return True
        
        # Try removing common separators for things like Medicare numbers, phone numbers, ABN, BSB
        val_clean = re.sub(r'[\s\-\.\(\)/]', '', normalized_val)
        search_clean = re.sub(r'[\s\-\.\(\)/]', '', normalized_search)
        
        if val_clean == search_clean:
            return True
        
        if fuzzy:
            # Fuzzy matching - substring matching with minimum length requirements to prevent false positives
            # First try with cleaned values (separators removed)
            min_len_clean = min(len(val_clean), len(search_clean))
            max_len_clean = max(len(val_clean), len(search_clean))
            
            # For cleaned values, use substring matching if lengths are reasonable
            if min_len_clean >= 3 and max_len_clean / min_len_clean <= 3:
                if search_clean in val_clean or val_clean in search_clean:
                    return True
            
            # Also try with original normalized values (for text matching)
            min_len = min(len(normalized_val), len(normalized_search))
            max_len = max(len(normalized_val), len(normalized_search))
            
            if min_len >= 3 and max_len / min_len <= 3:
                return normalized_search in normalized_val or normalized_val in normalized_search
            else:
                # For very different lengths or short strings, require exact match
                return normalized_val == normalized_search
        else:
            # Non-fuzzy: substring matching with length constraints
            min_len = min(len(val_clean), len(search_clean))
            max_len = max(len(val_clean), len(search_clean))
            
            # Require minimum length of 3 for substring matching to prevent false positives like "M" matching "Jim"
            if min_len >= 3:
                return val_clean in search_clean or search_clean in val_clean
            else:
                # For short strings (like "M", "F"), require exact match
                return val_clean == search_clean
    
    def _get_all_identification_docs(self) -> List[Dict]:
        """Extract all identification documents from the identification section."""
        id_docs = []
        
        if 'identification' not in self.aggregated_data:
            return id_docs
        
        id_section = self.aggregated_data['identification']
        
        # Check structured section
        if isinstance(id_section, dict) and 'structured' in id_section:
            structured = id_section['structured']
            if isinstance(structured, dict) and 'result' in structured:
                result = structured['result']
                if isinstance(result, dict) and 'items' in result:
                    items = result['items']
                    if isinstance(items, list):
                        id_docs.extend(items)
        
        return id_docs
    
    def verify_personal_info(self):
        """Verify personal information section."""
        print("\n" + "="*80)
        print("VERIFYING PERSONAL INFORMATION")
        print("="*80)
        
        if 'personal' not in self.aggregated_data or 'structured' not in self.aggregated_data['personal']:
            self.verification_results['warnings'].append("Personal section not found in aggregated data")
            return
        
        personal_items = self.aggregated_data['personal']['structured'].get('result', {}).get('items', [])
        
        if not personal_items:
            self.verification_results['warnings'].append("No personal items found")
            return
        
        # Get all identification documents for cross-reference
        all_id_docs = self._get_all_identification_docs()
        
        for person in personal_items:
            print(f"\nVerifying: {person.get('first_name')} {person.get('last_name')}")
            
            # Set current group for this person
            self.current_group = f"Personal: {person.get('first_name', '')} {person.get('last_name', '')}".strip()
            
            # Build person name variations for matching
            first_name = person.get('first_name', '') or ''
            last_name = person.get('last_name', '') or ''
            person_name = f"{first_name} {last_name}".strip().upper()
            person_name_rev = f"{last_name} {first_name}".strip().upper()
            
            # Get all ID documents for this person
            person_ids = []
            for doc in all_id_docs:
                doc_name = (doc.get('name_on_document') or '').upper()
                if person_name and (person_name in doc_name or doc_name in person_name):
                    person_ids.append(doc)
                elif person_name_rev and (person_name_rev in doc_name or doc_name in person_name_rev):
                    person_ids.append(doc)
            
            # Verify first name
            if person.get('first_name'):
                matches = self.find_value_in_source('first_name', person['first_name'])
                self._report_verification('First Name', person['first_name'], matches)
            
            # Verify last name
            if person.get('last_name'):
                matches = self.find_value_in_source('last_name', person['last_name'])
                self._report_verification('Last Name', person['last_name'], matches)
            
            # Verify date of birth
            if person.get('date_of_birth'):
                dob_normalized = self.normalize_date(person['date_of_birth'])
                matches = self.find_value_in_source('date_of_birth', dob_normalized, fuzzy=True)
                # Also try searching for the original format
                if not matches:
                    matches = self.find_value_in_source('dob', person['date_of_birth'], fuzzy=True)
                # Try common date formats
                if not matches and dob_normalized:
                    # Try DD/MM/YYYY format
                    try:
                        from datetime import datetime
                        dt = datetime.strptime(dob_normalized, '%Y-%m-%d')
                        alt_format = dt.strftime('%d/%m/%Y')
                        matches = self.find_value_in_source('dob', alt_format, fuzzy=True)
                    except:
                        pass
                self._report_verification('Date of Birth', person['date_of_birth'], matches)
            
            # Verify ALL driver's licenses from identification section
            person_licenses = [doc for doc in person_ids if doc.get('id_type') == 'Driver License' and doc.get('id_number')]
            if person_licenses:
                print(f"  Found {len(person_licenses)} Driver License(s) in identification section:")
                for license in person_licenses:
                    license_num = license.get('id_number')
                    state = license.get('issuing_state', 'Unknown')
                    matches = self.find_value_in_source('drivers_licence_number', license_num)
                    if not matches:
                        matches = self.find_value_in_source('license', license_num, fuzzy=True)
                    self._report_verification(f'Driver License ({state})', license_num, matches)
            elif person.get('drivers_licence_number'):
                # Fallback to personal section if no ID docs found
                matches = self.find_value_in_source('drivers_licence_number', 
                                                    person['drivers_licence_number'])
                self._report_verification('Driver License', person['drivers_licence_number'], matches)
            
            # Verify ALL Medicare cards from identification section
            person_medicare = [doc for doc in person_ids if doc.get('id_type') == 'Medicare Card' and doc.get('id_number')]
            if person_medicare:
                print(f"  Found {len(person_medicare)} Medicare Card(s) in identification section:")
                for medicare in person_medicare:
                    medicare_num = medicare.get('id_number')
                    matches = self.find_value_in_source('medicare_number', medicare_num, fuzzy=True)
                    if not matches:
                        medicare_clean = re.sub(r'[^\d]', '', medicare_num)
                        matches = self.find_value_in_source('medicare', medicare_clean, fuzzy=True)
                    self._report_verification('Medicare Number', medicare_num, matches)
            elif person.get('medicare_number'):
                # Fallback to personal section if no ID docs found
                medicare_clean = re.sub(r'[^\d]', '', person['medicare_number'])
                matches = self.find_value_in_source('medicare_number', person['medicare_number'], fuzzy=True)
                if not matches:
                    matches = self.find_value_in_source('medicare', medicare_clean, fuzzy=True)
                self._report_verification('Medicare Number', person['medicare_number'], matches)
            
            # Verify ALL Passports from identification section
            person_passports = [doc for doc in person_ids if doc.get('id_type') == 'Passport' and doc.get('id_number')]
            if person_passports:
                print(f"  Found {len(person_passports)} Passport(s) in identification section:")
                for passport in person_passports:
                    passport_num = passport.get('id_number')
                    matches = self.find_value_in_source('passport', passport_num, fuzzy=True)
                    if not matches:
                        matches = self.find_value_in_source('passport_number', passport_num)
                    self._report_verification('Passport', passport_num, matches)
            
            # Verify phone number
            if person.get('phone_number'):
                phone_clean = re.sub(r'[^\d]', '', person['phone_number'])
                matches = self.find_value_in_source('phone', phone_clean, fuzzy=True)
                self._report_verification('Phone Number', person['phone_number'], matches)
            
            # Verify email
            if person.get('email'):
                matches = self.find_value_in_source('email', person['email'], fuzzy=True)
                self._report_verification('Email', person['email'], matches)
            
            # Verify address
            if person.get('address'):
                matches = self.find_value_in_source('address', person['address'], fuzzy=True)
                self._report_verification('Address', person['address'], matches)
            
            # Verify suburb/city
            if person.get('suburb'):
                matches = self.find_value_in_source('suburb', person['suburb'], fuzzy=True)
                self._report_verification('Suburb', person['suburb'], matches)
            
            # Verify postcode
            if person.get('postcode'):
                matches = self.find_value_in_source('postcode', person['postcode'], fuzzy=True)
                self._report_verification('Postcode', person['postcode'], matches)
    
    def verify_employment_info(self):
        """Verify employment information section."""
        print("\n" + "="*80)
        print("VERIFYING EMPLOYMENT INFORMATION")
        print("="*80)
        
        if 'employment' not in self.aggregated_data or 'structured' not in self.aggregated_data['employment']:
            self.verification_results['warnings'].append("Employment section not found")
            return
        
        employment_items = self.aggregated_data['employment']['structured'].get('result', {}).get('items', [])
        
        for employment in employment_items:
            print(f"\nVerifying employment: {employment.get('employer_name')}")
            
            # Set current group for this employment
            self.current_group = f"Employment: {employment.get('employer_name', 'Unknown')}"
            
            # Verify employer name
            if employment.get('employer_name'):
                matches = self.find_value_in_source('employer', employment['employer_name'], fuzzy=True)
                self._report_verification('Employer Name', employment['employer_name'], matches)
            
            # Verify ABN
            if employment.get('employer_abn'):
                abn_clean = re.sub(r'[^\d]', '', employment['employer_abn'])
                matches = self.find_value_in_source('abn', abn_clean, fuzzy=True)
                self._report_verification('Employer ABN', employment['employer_abn'], matches)
            
            # Verify annual salary
            if employment.get('annual_salary'):
                matches = self.find_value_in_source('salary', str(employment['annual_salary']), fuzzy=True)
                self._report_verification('Annual Salary', employment['annual_salary'], matches)
    
    def verify_assets(self):
        """Verify asset information."""
        print("\n" + "="*80)
        print("VERIFYING ASSETS")
        print("="*80)
        
        if 'asset' not in self.aggregated_data or 'structured' not in self.aggregated_data['asset']:
            self.verification_results['warnings'].append("Asset section not found")
            return
        
        result = self.aggregated_data['asset']['structured'].get('result')
        asset_items = result.get('items', []) if result else []
        
        for asset in asset_items:
            print(f"\nVerifying asset: {asset.get('asset_name')}")
            
            # Set current group for this asset
            self.current_group = f"Asset: {asset.get('asset_name', 'Unknown')}"
            
            # Verify account number
            if asset.get('account_number'):
                matches = self.find_value_in_source('account', asset['account_number'], fuzzy=True)
                self._report_verification('Account Number', asset['account_number'], matches)
            
            # Verify BSB
            if asset.get('bsb'):
                bsb_clean = re.sub(r'[^\d]', '', asset['bsb'])
                matches = self.find_value_in_source('bsb', bsb_clean, fuzzy=True)
                self._report_verification('BSB', asset['bsb'], matches)
            
            # Verify balance
            if asset.get('estimated_value'):
                matches = self.find_value_in_source('balance', str(asset['estimated_value']), fuzzy=True)
                self._report_verification('Balance', asset['estimated_value'], matches)
            
            # Verify financial institution
            if asset.get('financial_institution'):
                matches = self.find_value_in_source('bank', asset['financial_institution'], fuzzy=True)
                self._report_verification('Financial Institution', asset['financial_institution'], matches)
    
    def verify_liabilities(self):
        """Verify liability information."""
        print("\n" + "="*80)
        print("VERIFYING LIABILITIES")
        print("="*80)
        
        if 'liability' not in self.aggregated_data or 'structured' not in self.aggregated_data['liability']:
            self.verification_results['warnings'].append("Liability section not found")
            return
        
        liability_items = self.aggregated_data['liability']['structured'].get('result', {}).get('items', [])
        
        for liability in liability_items:
            print(f"\nVerifying liability: {liability.get('liability_type')} - {liability.get('creditor_name')}")
            
            # Verify creditor
            if liability.get('creditor_name'):
                matches = self.find_value_in_source('creditor', liability['creditor_name'], fuzzy=True)
                self._report_verification('Creditor', liability['creditor_name'], matches)
            
            # Verify account number
            if liability.get('account_number'):
                matches = self.find_value_in_source('account', liability['account_number'], fuzzy=True)
                self._report_verification('Account Number', liability['account_number'], matches)
            
            # Verify current balance
            if liability.get('current_balance'):
                matches = self.find_value_in_source('balance', str(liability['current_balance']), fuzzy=True)
                self._report_verification('Current Balance', liability['current_balance'], matches)
            
            # Verify payment amount
            if liability.get('payment_amount'):
                matches = self.find_value_in_source('payment', str(liability['payment_amount']), fuzzy=True)
                self._report_verification('Payment Amount', liability['payment_amount'], matches)
            
            # Verify interest rate
            if liability.get('interest_rate'):
                matches = self.find_value_in_source('rate', str(liability['interest_rate']), fuzzy=True)
                self._report_verification('Interest Rate', liability['interest_rate'], matches)
    
    def verify_income_compliance(self):
        """Verify income compliance checks."""
        print("\n" + "="*80)
        print("VERIFYING INCOME COMPLIANCE")
        print("="*80)
        
        if 'income' not in self.aggregated_data or 'compliance' not in self.aggregated_data['income']:
            self.verification_results['warnings'].append("Income compliance section not found")
            return
        
        compliance_items = self.aggregated_data['income']['compliance']
        
        for compliance in compliance_items:
            analysis = compliance.get('analysis', '')
            result = compliance.get('result', {})
            passed = result.get('passed', False)
            
            print(f"\nCompliance Check: {analysis}")
            print(f"Result: {'✓ PASSED' if passed else '✗ FAILED'}")
            print(f"Confidence: {result.get('confidence', 'N/A')}")
            
            # Verify documents referenced
            documents = compliance.get('documents', [])
            print(f"Documents referenced: {len(documents)}")
            
            for doc in documents:
                doc_name = doc.get('new_file_name', 'Unknown')
                
                # Map new_file_name to original filename
                original_name = self.doc_name_mapping.get(doc_name, doc_name)
                
                # Check if this document exists in source data
                found = original_name in self.source_data or any(original_name.lower() in key.lower() for key in self.source_data.keys())
                
                if found:
                    print(f"  ✓ {doc_name}")
                else:
                    # Try partial match on the original name
                    partial_match = None
                    for key in self.source_data.keys():
                        if any(part in key.lower() for part in original_name.lower().split('_')[:3]):
                            partial_match = key
                            break
                    
                    if partial_match:
                        print(f"  ✓ {doc_name} (matched to: {partial_match})")
                    else:
                        print(f"  ⚠ {doc_name} (mapped to: {original_name}, not found in source data)")
    
    def _report_verification(self, field_name: str, value: Any, matches: List[Dict]):
        """Report verification result for a field."""
        if matches:
            # Get unique documents (deduplicate by document name)
            unique_docs = {}
            for match in matches:
                doc_name = match['document']
                if doc_name not in unique_docs:
                    unique_docs[doc_name] = []
                unique_docs[doc_name].append(match['path'])
            
            print(f"  ✓ {field_name}: {value}")
            print(f"    Found in {len(unique_docs)} source document(s) ({len(matches)} occurrences):")
            for doc_name, paths in list(unique_docs.items())[:3]:  # Show first 3 documents
                # Show first 2 paths per document
                path_display = ', '.join(paths[:2])
                if len(paths) > 2:
                    path_display += f" (+{len(paths)-2} more)"
                print(f"      - {doc_name}: {path_display}")
            
            # Store detailed document matches for HTML report
            document_matches = [
                {
                    'document': doc_name,
                    'paths': paths,
                    'path_count': len(paths)
                }
                for doc_name, paths in unique_docs.items()
            ]
            
            result = {
                'field': field_name,
                'value': value,
                'unique_documents': len(unique_docs),
                'total_occurrences': len(matches),
                'documents': document_matches,
                'status': 'passed'
            }
            
            self.verification_results['passed'].append(result)
            
            # Also store in grouped results
            if self.current_group:
                if self.current_group not in self.verification_results['grouped']:
                    self.verification_results['grouped'][self.current_group] = []
                self.verification_results['grouped'][self.current_group].append(result)
        else:
            print(f"  ✗ {field_name}: {value} - NOT FOUND in source documents")
            result = {
                'field': field_name,
                'value': value,
                'status': 'failed'
            }
            
            self.verification_results['failed'].append(result)
            
            # Also store in grouped results
            if self.current_group:
                if self.current_group not in self.verification_results['grouped']:
                    self.verification_results['grouped'][self.current_group] = []
                self.verification_results['grouped'][self.current_group].append(result)
    
    def generate_report(self) -> Dict:
        """Generate comprehensive verification report."""
        report = {
            'timestamp': datetime.now().isoformat(),
            'aggregated_file': self.aggregated_json_path,
            'source_files': len(self.source_data),
            'summary': {
                'passed': len(self.verification_results['passed']),
                'failed': len(self.verification_results['failed']),
                'warnings': len(self.verification_results['warnings'])
            },
            'details': self.verification_results
        }
        
        return report
    
    def generate_html_report(self, output_path: str = 'verification_report.html'):
        """Generate an HTML verification report with styling."""
        total_checks = (len(self.verification_results['passed']) + 
                       len(self.verification_results['failed']))
        success_rate = (len(self.verification_results['passed']) / total_checks * 100) if total_checks > 0 else 0
        
        # Group passed results by unique documents
        passed_grouped = {}
        for item in self.verification_results['passed']:
            field = item['field']
            value = item['value']
            docs = item.get('unique_documents', 0)
            occurrences = item.get('total_occurrences', 0)
            passed_grouped[field] = {'value': value, 'docs': docs, 'occurrences': occurrences}
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Data Verification Report</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            color: #333;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 12px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
            font-weight: 700;
        }}
        .header p {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            padding: 30px 40px;
            background: #f8f9fa;
            border-bottom: 2px solid #e9ecef;
        }}
        .stat-card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            text-align: center;
        }}
        .stat-value {{
            font-size: 2.5em;
            font-weight: bold;
            margin-bottom: 5px;
        }}
        .stat-label {{
            color: #6c757d;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .stat-passed {{ color: #28a745; }}
        .stat-failed {{ color: #dc3545; }}
        .stat-warnings {{ color: #ffc107; }}
        .stat-rate {{ color: #17a2b8; }}
        .content {{
            padding: 40px;
        }}
        .section {{
            margin-bottom: 40px;
        }}
        .section-title {{
            font-size: 1.8em;
            font-weight: 600;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #667eea;
            color: #2d3748;
        }}
        .verification-item {{
            background: #f8f9fa;
            padding: 15px 20px;
            margin-bottom: 10px;
            border-radius: 6px;
            border-left: 4px solid #ccc;
            transition: all 0.3s ease;
        }}
        .verification-item:hover {{
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            transform: translateX(5px);
        }}
        .verification-item.passed {{
            border-left-color: #28a745;
            background: #d4edda;
        }}
        .verification-item.failed {{
            border-left-color: #dc3545;
            background: #f8d7da;
        }}
        .field-name {{
            font-weight: 600;
            font-size: 1.1em;
            margin-bottom: 5px;
        }}
        .field-value {{
            color: #495057;
            font-family: 'Courier New', monospace;
            background: white;
            padding: 8px 12px;
            border-radius: 4px;
            display: inline-block;
            margin: 8px 0;
        }}
        .field-meta {{
            color: #6c757d;
            font-size: 0.9em;
            margin-top: 8px;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
            margin-left: 10px;
        }}
        .badge-success {{
            background: #28a745;
            color: white;
        }}
        .badge-danger {{
            background: #dc3545;
            color: white;
        }}
        .meta-info {{
            background: #e9ecef;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 30px;
        }}
        .meta-info p {{
            margin: 8px 0;
            color: #495057;
        }}
        .meta-info strong {{
            color: #2d3748;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            color: #6c757d;
            font-size: 0.9em;
        }}
        .progress-bar {{
            height: 30px;
            background: #e9ecef;
            border-radius: 15px;
            overflow: hidden;
            margin: 20px 0;
        }}
        .progress-fill {{
            height: 100%;
            background: linear-gradient(90deg, #28a745 0%, #20c997 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 600;
            transition: width 1s ease;
        }}
        .empty-state {{
            text-align: center;
            padding: 40px;
            color: #6c757d;
            font-style: italic;
        }}
        .document-list {{
            margin-top: 12px;
            padding-left: 0;
        }}
        .document-item {{
            background: white;
            padding: 10px 15px;
            margin: 6px 0;
            border-radius: 4px;
            border-left: 3px solid #667eea;
            font-size: 0.9em;
        }}
        .document-name {{
            font-weight: 600;
            color: #2d3748;
            margin-bottom: 4px;
        }}
        .document-paths {{
            color: #6c757d;
            font-family: 'Courier New', monospace;
            font-size: 0.85em;
            margin-left: 15px;
        }}
        .path-item {{
            padding: 2px 0;
        }}
        .path-badge {{
            background: #e9ecef;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.8em;
            color: #495057;
            margin-left: 8px;
        }}
        .group-section {{
            margin-bottom: 20px;
            border: 1px solid #e9ecef;
            border-radius: 8px;
            overflow: hidden;
        }}
        .group-header {{
            background: #f8f9fa;
            padding: 15px 20px;
            cursor: pointer;
            user-select: none;
            display: flex;
            justify-content: space-between;
            align-items: center;
            transition: background 0.2s;
        }}
        .group-header:hover {{
            background: #e9ecef;
        }}
        .group-title {{
            font-size: 1.2em;
            font-weight: 600;
            color: #2d3748;
        }}
        .group-toggle {{
            font-size: 1.5em;
            color: #6c757d;
            transition: transform 0.3s;
        }}
        .group-toggle.open {{
            transform: rotate(180deg);
        }}
        .group-content {{
            padding: 20px;
            display: none;
        }}
        .group-content.open {{
            display: block;
        }}
        .field-item {{
            padding: 12px 0;
            border-bottom: 1px solid #f1f3f5;
        }}
        .field-item:last-child {{
            border-bottom: none;
        }}
        .field-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }}
        .field-label {{
            font-weight: 600;
            color: #2d3748;
        }}
        .show-more-btn {{
            background: #667eea;
            color: white;
            border: none;
            padding: 6px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 0.85em;
            margin: 8px 0;
            transition: background 0.2s;
        }}
        .show-more-btn:hover {{
            background: #5568d3;
        }}
        .extra-docs {{
            display: none;
        }}
        .extra-docs.show {{
            display: block;
        }}
    </style>
    <script>
        function toggleGroup(id) {{
            const content = document.getElementById('group-' + id);
            const toggle = document.getElementById('toggle-' + id);
            content.classList.toggle('open');
            toggle.classList.toggle('open');
        }}
        
        function toggleDocs(id) {{
            const extraDocs = document.getElementById('extra-docs-' + id);
            const btn = document.getElementById('btn-' + id);
            extraDocs.classList.toggle('show');
            if (extraDocs.classList.contains('show')) {{
                btn.textContent = 'Show Less';
            }} else {{
                btn.textContent = 'Show ' + btn.getAttribute('data-count') + ' More Documents';
            }}
        }}
        
        // Expand all groups on load
        window.addEventListener('DOMContentLoaded', function() {{
            document.querySelectorAll('.group-content').forEach(function(el) {{
                el.classList.add('open');
            }});
            document.querySelectorAll('.group-toggle').forEach(function(el) {{
                el.classList.add('open');
            }});
        }});
    </script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 Data Verification Report</h1>
            <p>{datetime.now().strftime('%B %d, %Y at %I:%M %p')}</p>
        </div>
        
        <div class="stats">
            <div class="stat-card">
                <div class="stat-value stat-passed">✓ {len(self.verification_results['passed'])}</div>
                <div class="stat-label">Passed</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-failed">✗ {len(self.verification_results['failed'])}</div>
                <div class="stat-label">Failed</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-warnings">⚠ {len(self.verification_results['warnings'])}</div>
                <div class="stat-label">Warnings</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-rate">{success_rate:.1f}%</div>
                <div class="stat-label">Success Rate</div>
            </div>
        </div>
        
        <div class="content">
            <div class="meta-info">
                <p><strong>📁 Aggregated File:</strong> {self.aggregated_json_path}</p>
                <p><strong>📂 Source Directory:</strong> {self.test_data_dir}</p>
                <p><strong>📄 Source Files Loaded:</strong> {len(self.source_data)}</p>
                <p><strong>🔍 Total Checks:</strong> {total_checks}</p>
            </div>
            
            <div class="progress-bar">
                <div class="progress-fill" style="width: {success_rate}%">{success_rate:.1f}%</div>
            </div>
"""
        
        # Grouped Verifications Section
        if self.verification_results['grouped']:
            html += """
            <div class="section">
                <h2 class="section-title">📋 Verification Results by Entity</h2>
"""
            group_id = 0
            for group_name, items in self.verification_results['grouped'].items():
                group_id += 1
                
                # Count passed/failed in this group
                passed_count = sum(1 for item in items if item['status'] == 'passed')
                failed_count = sum(1 for item in items if item['status'] == 'failed')
                
                html += f"""
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup({group_id})">
                        <div class="group-title">{group_name}</div>
                        <div>
                            <span style="color: #28a745; margin-right: 15px;">✓ {passed_count}</span>
                            <span style="color: #dc3545; margin-right: 15px;">✗ {failed_count}</span>
                            <span class="group-toggle open" id="toggle-{group_id}">▼</span>
                        </div>
                    </div>
                    <div class="group-content open" id="group-{group_id}">
"""
                
                for item in items:
                    field = item['field']
                    value = item['value']
                    status = item['status']
                    
                    if status == 'passed':
                        docs = item.get('unique_documents', 0)
                        occurrences = item.get('total_occurrences', 0)
                        document_matches = item.get('documents', [])
                        
                        html += f"""
                        <div class="field-item">
                            <div class="field-header">
                                <span class="field-label">✓ {field}:</span>
                                <span class="badge badge-success">VERIFIED</span>
                            </div>
                            <div class="field-value">{value}</div>
                            <div class="field-meta">Found in {docs} source document(s) ({occurrences} occurrences)</div>
"""
                        
                        # Add document details (all documents with collapsible view)
                        if document_matches:
                            # Generate a unique ID for this field's document list
                            field_id = f"{group_id}_{field.replace(' ', '_')}"
                            
                            html += """
                            <div class="document-list">
"""
                            # Show first 3 documents
                            for idx, doc_match in enumerate(document_matches[:3]):
                                doc_name = doc_match['document']
                                paths = doc_match['paths']
                                path_count = doc_match['path_count']
                                
                                # Show first 2 paths, comma-separated
                                path_display = ', '.join(paths[:2])
                                if path_count > 2:
                                    path_display += f" (+{path_count - 2} more)"
                                
                                html += f"""
                                <div class="document-item" style="padding: 6px 12px; margin: 4px 0;">
                                    <div class="document-name" style="margin-bottom: 2px;">📄 {doc_name}</div>
                                    <div class="document-paths" style="margin-left: 20px; font-size: 0.85em;">→ {path_display}</div>
                                </div>
"""
                            
                            # Show remaining documents in collapsible section
                            if len(document_matches) > 3:
                                remaining_count = len(document_matches) - 3
                                html += f"""
                                <div id="extra-docs-{field_id}" class="extra-docs">
"""
                                for idx, doc_match in enumerate(document_matches[3:]):
                                    doc_name = doc_match['document']
                                    paths = doc_match['paths']
                                    path_count = doc_match['path_count']
                                    
                                    path_display = ', '.join(paths[:2])
                                    if path_count > 2:
                                        path_display += f" (+{path_count - 2} more)"
                                    
                                    html += f"""
                                    <div class="document-item" style="padding: 6px 12px; margin: 4px 0;">
                                        <div class="document-name" style="margin-bottom: 2px;">📄 {doc_name}</div>
                                        <div class="document-paths" style="margin-left: 20px; font-size: 0.85em;">→ {path_display}</div>
                                    </div>
"""
                                html += """
                                </div>
"""
                                html += f"""
                                <button class="show-more-btn" id="btn-{field_id}" data-count="{remaining_count}" onclick="toggleDocs('{field_id}')">
                                    Show {remaining_count} More Document{'s' if remaining_count > 1 else ''}
                                </button>
"""
                            
                            html += """
                            </div>
"""
                        
                        html += """
                        </div>
"""
                    else:  # failed
                        html += f"""
                        <div class="field-item">
                            <div class="field-header">
                                <span class="field-label" style="color: #dc3545;">✗ {field}:</span>
                                <span class="badge badge-danger">NOT FOUND</span>
                            </div>
                            <div class="field-value">{value}</div>
                            <div class="field-meta">This value was not found in any source documents</div>
                        </div>
"""
                
                html += """
                    </div>
                </div>
"""
            
            html += """
            </div>
"""
        
        # Warnings Section
        if self.verification_results['warnings']:
            html += """
            <div class="section">
                <h2 class="section-title">⚠️ Warnings</h2>
"""
            for warning in self.verification_results['warnings']:
                html += f"""
                <div class="verification-item" style="border-left-color: #ffc107; background: #fff3cd;">
                    <div class="field-meta">{warning}</div>
                </div>
"""
            html += """
            </div>
"""
        
        html += f"""
        </div>
        
        <div class="footer">
            Generated by Data Verification System | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
</body>
</html>
"""
        
        # Write HTML file
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return output_path
    
    def print_summary(self):
        """Print verification summary."""
        print("\n" + "="*80)
        print("VERIFICATION SUMMARY")
        print("="*80)
        
        total_checks = (len(self.verification_results['passed']) + 
                       len(self.verification_results['failed']))
        
        print(f"\nTotal Fields Verified: {total_checks}")
        print(f"✓ Passed: {len(self.verification_results['passed'])}")
        print(f"✗ Failed: {len(self.verification_results['failed'])}")
        print(f"⚠ Warnings: {len(self.verification_results['warnings'])}")
        
        if self.verification_results['failed']:
            print("\nFailed Verifications:")
            for failed in self.verification_results['failed']:
                print(f"  - {failed['field']}: {failed['value']}")
        
        if self.verification_results['warnings']:
            print("\nWarnings:")
            for warning in self.verification_results['warnings']:
                print(f"  - {warning}")
        
        # Calculate success rate
        if total_checks > 0:
            success_rate = (len(self.verification_results['passed']) / total_checks) * 100
            print(f"\nSuccess Rate: {success_rate:.2f}%")
    
    def run_verification(self, save_report: bool = True):
        """Run complete verification process."""
        print("Starting Data Verification Process...")
        print("="*80)
        
        # Load data
        self.load_data()
        
        # Run verifications
        self.verify_personal_info()
        self.verify_employment_info()
        self.verify_assets()
        self.verify_liabilities()
        self.verify_income_compliance()
        
        # Generate summary
        self.print_summary()
        
        # Save report
        if save_report:
            report = self.generate_report()
            report_path = 'verification_report.json'
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2)
            print(f"\n✓ Verification report saved to: {report_path}")
            
            # Generate HTML report
            html_path = self.generate_html_report('verification_report.html')
            print(f"✓ HTML report saved to: {html_path}")
        
        return self.verification_results


def main():
    """Main execution function."""
    # Set up paths
    aggregated_json = r'toolResults\volt3.json'
    test_data_dir = r'testData'
    
    # Create verifier instance
    verifier = DataVerifier(aggregated_json, test_data_dir)
    
    # Run verification
    results = verifier.run_verification(save_report=True)
    
    return results


if __name__ == "__main__":
    main()
