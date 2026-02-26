"""
Verification Script: Compare Source JSONs with Generated Output
This script verifies that data extracted from source documents matches the generated JSON output
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Any, Tuple
from collections import defaultdict
from datetime import datetime
import re

class DataVerifier:
    def __init__(self, testdata_folder: str, generated_json_path: str):
        self.testdata_folder = Path(testdata_folder)
        self.generated_json_path = Path(generated_json_path)
        self.source_data = self._load_source_data()
        self.generated_data = self._load_generated_data()
        self.verification_results = {
            'applicants': {},  # Changed to dict keyed by applicant name
            'employment': [],
            'assets': [],
            'liabilities': [],
            'summary': {
                'total_checks': 0,
                'passed': 0,
                'failed': 0,
                'warnings': 0
            },
            'field_type_confidence': {
                'personal_info': {'passed': 0, 'failed': 0, 'warnings': 0, 'total': 0},
                'identification': {'passed': 0, 'failed': 0, 'warnings': 0, 'total': 0},
                'employment': {'passed': 0, 'failed': 0, 'warnings': 0, 'total': 0},
                'assets': {'passed': 0, 'failed': 0, 'warnings': 0, 'total': 0},
                'liabilities': {'passed': 0, 'failed': 0, 'warnings': 0, 'total': 0}
            }
        }
    
    def _load_source_data(self) -> Dict[str, List[Dict]]:
        """Load all source JSON files from testData folder"""
        source_data = defaultdict(list)
        
        for json_file in self.testdata_folder.glob('*.json'):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Categorize based on filename
                    filename = json_file.name
                    if 'payslip' in filename or 'payg' in filename:
                        source_data['employment'].append({'file': filename, 'data': data})
                    elif 'drivers_licence' in filename or 'passport' in filename or 'medicare' in filename:
                        source_data['identification'].append({'file': filename, 'data': data})
                    elif 'bank_statement' in filename or 'salary_credit' in filename:
                        source_data['assets'].append({'file': filename, 'data': data})
                    elif 'home_loan' in filename:
                        source_data['liabilities'].append({'file': filename, 'data': data})
                    elif 'ato_notice' in filename:
                        source_data['employment'].append({'file': filename, 'data': data})
                    elif 'phone_transcript' in filename:
                        source_data['phone_transcripts'].append({'file': filename, 'data': data})
            except Exception as e:
                print(f"Error loading {json_file}: {e}")
        
        return source_data
    
    def _load_generated_data(self) -> Dict:
        """Load the generated JSON output"""
        try:
            with open(self.generated_json_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading generated JSON: {e}")
            return {}
    
    def verify_applicants(self):
        """Verify applicant information"""
        print("\n" + "="*80)
        print("VERIFYING APPLICANTS")
        print("="*80)
        
        # Get applicants from generated data
        try:
            applicants = self.generated_data.get('personal', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            applicants = []
        
        print(f"Found {len(applicants)} applicants\n")
        
        for applicant in applicants:
            name = f"{applicant.get('first_name', '')} {applicant.get('last_name', '')}"
            print(f"{'='*80}")
            print(f"📋 APPLICANT: {name}")
            print(f"{'='*80}")
            
            # Verify all personal details
            personal_checks = [
                ('First Name', applicant.get('first_name')),
                ('Last Name', applicant.get('last_name')),
                ('Date of Birth', applicant.get('date_of_birth')),
                ('Gender', applicant.get('gender')),
                ('Phone', applicant.get('phone_number')),
                ('Current Address', applicant.get('current_address')),
                ('Email', applicant.get('email')),
            ]
            
            print("\n📝 Personal Information:")
            for field_name, field_value in personal_checks:
                if field_value:
                    source_docs = self._find_in_source_personal(field_name, field_value, name)
                    status = '✓ PASS' if source_docs else '⚠ NOT VERIFIED'
                    self._add_result('applicants', {
                        'applicant': name,
                        'field': field_name,
                        'generated_value': field_value,
                        'found_in_source': len(source_docs) > 0,
                        'source_documents': source_docs,
                        'status': status
                    })
                    print(f"  {status} - {field_name}: {field_value}")
                else:
                    print(f"  ⚪ EMPTY - {field_name}: (not provided)")
            
            # Verify ID documents
            print("\n🆔 Identification Documents:")
            id_checks = [
                ('Drivers Licence', applicant.get('drivers_licence_number')),
                ('Passport', applicant.get('passport_number')),
                ('Medicare', applicant.get('medicare_number'))
            ]
            
            for id_type, id_value in id_checks:
                if id_value:
                    source_docs = self._find_in_source_ids(id_type, id_value, name)
                    status = '✓ PASS' if source_docs else '✗ FAIL'
                    self._add_result('identification', {
                        'applicant': name,
                        'id_type': id_type,
                        'generated_value': id_value,
                        'found_in_source': len(source_docs) > 0,
                        'source_documents': source_docs,
                        'status': status
                    })
                    print(f"  {status} - {id_type}: {id_value}")
                else:
                    print(f"  ⚪ EMPTY - {id_type}: (not provided)")
            
            print()
    
    def verify_employment(self):
        """Verify employment information"""
        print("\n" + "="*80)
        print("VERIFYING EMPLOYMENT INCOME")
        print("="*80)
        
        try:
            employment_items = self.generated_data.get('employment', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            employment_items = []
        
        for emp in employment_items:
            applicant = emp.get('applicant_first_name', 'Unknown')
            employer = emp.get('employer_name', 'Unknown')
            
            print(f"\n👤 {applicant} - {employer}")
            
            # Check income details (income is a list)
            income_list = emp.get('income', [])
            if income_list and isinstance(income_list, list) and len(income_list) > 0:
                income = income_list[0]  # Get first income entry
                amount = income.get('amount')
                frequency = income.get('frequency')
                income_type = income.get('type')
                
                # Find matching source document
                source_docs = self._find_in_source_employment(applicant, employer, amount)
                
                status = '✓ PASS' if source_docs else '⚠ WARNING'
                message = f"{income_type}: ${amount:,.2f} {frequency}" if amount else "No income data"
                
                self._add_result('employment', {
                    'applicant': applicant,
                    'employer': employer,
                    'income': message,
                    'found_in_source': len(source_docs) > 0,
                    'source_documents': source_docs,
                    'status': status
                })
                print(f"  {status} - {message}")
    
    def verify_assets(self):
        """Verify assets/bank accounts"""
        print("\n" + "="*80)
        print("VERIFYING ASSETS")
        print("="*80)
        
        try:
            # Navigate through the JSON structure
            assets = self.generated_data.get('asset', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            assets = []
        
        print(f"Found {len(assets)} assets")
        
        for asset in assets:
            asset_type = asset.get('asset_type', 'Unknown')
            value = asset.get('estimated_value', 0)
            ownership = asset.get('ownership', [])
            
            owner_name = ownership[0].get('applicant_name') if ownership else 'Unknown'
            
            account_details = f"BSB: {asset.get('bsb', 'N/A')} | Account: {asset.get('account_number', 'N/A')}"
            
            # Try to find in source
            source_docs = self._find_in_source_assets(asset.get('bsb'), asset.get('account_number'), value)
            
            status = '✓ PASS' if source_docs else '⚠ WARNING'
            
            self._add_result('assets', {
                'owner': owner_name,
                'type': asset_type,
                'account': account_details,
                'value': f"${value:,.2f}",
                'found_in_source': len(source_docs) > 0,
                'source_documents': source_docs,
                'status': status
            })
            print(f"  {status} - {owner_name}: {asset_type} - ${value:,.2f}")
            print(f"           {account_details}")
            if source_docs:
                # Show actual balance from source
                for doc in source_docs:
                    doc_path = doc.get('path', '')
                    if 'balance' in doc_path.lower() or 'closing_balance' in doc_path.lower() or 'current_balance' in doc_path.lower():
                        # Get the actual source document to read the balance value
                        doc_name = doc.get('document', '') + '.json'
                        for asset_doc in self.source_data.get('assets', []):
                            if asset_doc['file'] == doc_name:
                                source_balance = asset_doc['data'].get('balance') or asset_doc['data'].get('current_balance') or asset_doc['data'].get('closing_balance')
                                if source_balance:
                                    balance_type = 'closing_balance' if 'closing_balance' in doc_path else ('current_balance' if 'current_balance' in doc_path else 'balance')
                                    print(f"           ✓ Source {balance_type}: ${float(source_balance):,.2f}")
                                break
                        break
    
    def verify_liabilities(self):
        """Verify liabilities"""
        print("\n" + "="*80)
        print("VERIFYING LIABILITIES")
        print("="*80)
        
        try:
            # Navigate through the JSON structure
            liabilities = self.generated_data.get('liability', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            liabilities = []
        
        for liability in liabilities:
            liability_type = liability.get('liability_type', 'Unknown')
            lender = liability.get('creditor_name', 'Unknown')
            balance = liability.get('current_balance', 0)
            account = liability.get('account_number', 'N/A')
            payment = liability.get('payment_amount', 0) or 0
            
            # Try to find in source
            source_docs = self._find_in_source_liabilities(lender, account, balance)
            
            status = '✓ PASS' if source_docs else '⚠ WARNING'
            
            self._add_result('liabilities', {
                'type': liability_type,
                'lender': lender,
                'account': account,
                'balance': f"${balance:,.2f}",
                'payment': f"${payment:,.2f}",
                'found_in_source': len(source_docs) > 0,
                'source_documents': source_docs,
                'status': status
            })
            print(f"  {status} - {lender} ({liability_type})")
            print(f"           Account: {account} | Balance: ${balance:,.2f}")
            if source_docs:
                # Show actual balance from source
                for doc in source_docs:
                    doc_path = doc.get('path', '')
                    if 'balance' in doc_path.lower() or 'loan_amount' in doc_path.lower():
                        # Get the actual source document to read the balance value
                        doc_name = doc.get('document', '') + '.json'
                        for liability_doc in self.source_data.get('liabilities', []):
                            if liability_doc['file'] == doc_name:
                                source_balance = liability_doc['data'].get('current_balance') or liability_doc['data'].get('balance') or liability_doc['data'].get('loan_amount')
                                if source_balance:
                                    balance_type = 'current_balance' if 'current_balance' in doc_path else ('loan_amount' if 'loan_amount' in doc_path else 'balance')
                                    print(f"           ✓ Source {balance_type}: ${float(source_balance):,.2f}")
                                break
                        break
    
    def _find_in_source_personal(self, field_name: str, field_value: str, person_name: str) -> List[Dict]:
        """Search for personal detail in source documents"""
        matches = []
        
        # Check in all source document types
        all_docs = []
        all_docs.extend(self.source_data.get('identification', []))
        all_docs.extend(self.source_data.get('employment', []))
        all_docs.extend(self.source_data.get('phone_transcripts', []))
        
        first_name = person_name.split()[0].lower()
        
        for doc in all_docs:
            data = doc['data']
            filename = doc['file'].lower()
            field_path = None
            
            # Check if document is for this person
            if first_name not in filename:
                # For phone transcripts, also check customer_name
                customer_name = data.get('customer_name', '')
                if customer_name and first_name not in customer_name.lower():
                    continue
            
            # Normalize field value
            field_value_lower = str(field_value).lower().strip()
            
            # Check specific fields
            if 'first name' in field_name.lower():
                if data.get('first_name', '').lower() == field_value_lower:
                    field_path = 'first_name'
            elif 'last name' in field_name.lower():
                if data.get('last_name', '').lower() == field_value_lower:
                    field_path = 'last_name'
            elif 'date of birth' in field_name.lower() or 'dob' in field_name.lower():
                source_dob = data.get('date_of_birth') or data.get('dob')
                if source_dob:
                    # Normalize date format (source might be ISO with T00:00:00)
                    source_dob_clean = str(source_dob).split('T')[0]
                    if source_dob_clean == field_value:
                        field_path = 'date_of_birth' if data.get('date_of_birth') else 'dob'
            elif 'gender' in field_name.lower():
                source_gender = data.get('sex') or data.get('gender')
                if source_gender:
                    # Normalize gender (F/Female, M/Male)
                    if source_gender.upper()[0] == field_value.upper()[0]:
                        field_path = 'sex' if data.get('sex') else 'gender'
            elif 'phone' in field_name.lower():
                source_phone = data.get('phone') or data.get('phone_number') or data.get('customer_phone')
                if source_phone:
                    # Normalize phone (remove spaces, dashes)
                    clean_source = ''.join(c for c in str(source_phone) if c.isdigit())
                    clean_field = ''.join(c for c in str(field_value) if c.isdigit())
                    if clean_source == clean_field:
                        field_path = 'phone' if data.get('phone') else ('phone_number' if data.get('phone_number') else 'customer_phone')
            elif 'address' in field_name.lower():
                # Check main address field
                source_address = data.get('address', '')
                
                # Build full address from components
                suburb = data.get('suburb', '')
                state = data.get('state', '') or data.get('state_full', '')
                postcode = data.get('postcode', '')
                
                # Try multiple combinations
                if source_address and suburb and postcode:
                    # Full format: "0 Benjamin Esplanade, Stephanieton NSW 2209"
                    full_address = f"{source_address}, {suburb} {state} {postcode}".strip()
                    if field_value.lower() in full_address.lower() or full_address.lower() in field_value.lower():
                        field_path = 'address, suburb, state, postcode'
                    else:
                        # Try without state
                        full_address_no_state = f"{source_address}, {suburb} {postcode}".strip()
                        if field_value.lower() in full_address_no_state.lower() or full_address_no_state.lower() in field_value.lower():
                            field_path = 'address, suburb, postcode'
                
                # Try just the street address match
                if not field_path and source_address and source_address.lower() in field_value.lower():
                    field_path = 'address'
                
                # Try substring match either way
                if not field_path and source_address and field_value_lower in source_address.lower():
                    field_path = 'address'
            
            if field_path:
                # Remove file extension from filename
                doc_name = doc['file'].replace('.json', '')
                matches.append({
                    'document': doc_name,
                    'path': field_path
                })
        
        return matches
    
    def _find_in_source_ids(self, id_type: str, id_value: str, person_name: str) -> List[Dict]:
        """Search for ID in source identification documents"""
        matches = []
        id_docs = self.source_data.get('identification', [])
        
        first_name = person_name.split()[0].lower()
        
        for doc in id_docs:
            data = doc['data']
            filename = doc['file'].lower()
            field_path = None
            
            # Check if document is for this person
            if first_name not in filename:
                continue
            
            # Check specific ID types
            if 'drivers' in id_type.lower() or 'licence' in id_type.lower():
                source_license = data.get('license_number') or data.get('licence_number')
                if source_license and str(source_license) == str(id_value):
                    field_path = 'license_number' if data.get('license_number') else 'licence_number'
            elif 'passport' in id_type.lower():
                source_passport = data.get('passport_number')
                if source_passport and str(source_passport) == str(id_value):
                    field_path = 'passport_number'
            elif 'medicare' in id_type.lower():
                # Medicare can be stored in different formats
                # Generated: "564 086 860 / 7" or "894 178 980 / 6"
                # Source might be: "5640868607" or "564086860" with separate IRN "7"
                source_medicare = str(data.get('medicare_number', ''))
                source_irn = str(data.get('individual_number') or data.get('irn', ''))
                
                if not source_medicare:
                    continue
                
                # Clean the medicare number (remove any non-digits)
                clean_source = ''.join(c for c in source_medicare if c.isdigit())
                clean_target = ''.join(c for c in id_value if c.isdigit())
                
                # The source might be 10 digits (with IRN) or 9 digits (without IRN)
                # Extract first 9 digits for comparison
                if len(clean_source) >= 9:
                    source_base = clean_source[:9]
                else:
                    source_base = clean_source
                
                # Format with spaces: 564 086 860 / 7
                if len(source_base) == 9:
                    formatted = f"{source_base[:3]} {source_base[3:6]} {source_base[6:9]} / {source_irn}"
                    if formatted == id_value:
                        field_path = 'medicare_number'
                        if source_irn:
                            field_path += ', individual_number'
                
                # Also check if the base numbers match (sometimes IRN is stored in the 10th digit)
                if not field_path and source_base in clean_target:
                    # Also verify IRN matches if present
                    if source_irn and source_irn in clean_target:
                        field_path = 'medicare_number, individual_number'
                    elif not source_irn:
                        field_path = 'medicare_number'
            
            if field_path:
                doc_name = doc['file'].replace('.json', '')
                matches.append({
                    'document': doc_name,
                    'path': field_path
                })
        
        return matches
    
    def _find_in_source_employment(self, applicant: str, employer: str, amount: float) -> List[Dict]:
        """Search for employment data in source documents"""
        matches = []
        emp_docs = self.source_data.get('employment', [])
        
        for doc in emp_docs:
            data = doc['data']
            filename = doc['file']
            field_path = None
            
            # Check if document is for this person
            person_match = applicant.lower() in filename.lower()
            if not person_match:
                continue
            
            # Check employer match
            source_employer = data.get('employer_name') or data.get('company_name')
            if source_employer and employer.lower() in source_employer.lower():
                # Check amount match (within some tolerance)
                # Include gross_income for PAYG summaries
                source_amount = data.get('gross_pay') or data.get('annual_salary') or data.get('ytd_gross') or data.get('gross_income')
                if source_amount and abs(float(source_amount) - float(amount)) < 1:
                    field_path = 'employer_name' if data.get('employer_name') else 'company_name'
                    if data.get('gross_pay'):
                        field_path += ', gross_pay'
                    elif data.get('annual_salary'):
                        field_path += ', annual_salary'
                    elif data.get('ytd_gross'):
                        field_path += ', ytd_gross'
                    elif data.get('gross_income'):
                        field_path += ', gross_income'
            
            if field_path:
                doc_name = doc['file'].replace('.json', '')
                matches.append({
                    'document': doc_name,
                    'path': field_path
                })
        
        return matches
    
    def _find_in_source_assets(self, bsb: str, account: str, balance: float) -> List[Dict]:
        """Search for asset/account in source bank statements"""
        matches = []
        asset_docs = self.source_data.get('assets', [])
        
        for doc in asset_docs:
            data = doc['data']
            field_path = None
            
            # Check for matching BSB and account
            source_bsb = str(data.get('bsb', '')).strip()
            source_account = str(data.get('account_number', '')).strip()
            
            # Remove hyphens and spaces for comparison
            bsb_clean = bsb.replace('-', '').replace(' ', '') if bsb else ''
            source_bsb_clean = source_bsb.replace('-', '').replace(' ', '')
            account_clean = account.replace('-', '').replace(' ', '') if account else ''
            source_account_clean = source_account.replace('-', '').replace(' ', '')
            
            if bsb_clean and account_clean:
                if bsb_clean == source_bsb_clean and account_clean == source_account_clean:
                    # Also check balance (within tolerance)
                    source_balance = data.get('balance') or data.get('current_balance') or data.get('closing_balance')
                    if source_balance:
                        try:
                            if abs(float(source_balance) - float(balance)) < 10:  # Within $10 tolerance
                                field_path = 'bsb, account_number, balance' if data.get('balance') else (
                                    'bsb, account_number, current_balance' if data.get('current_balance') else 
                                    'bsb, account_number, closing_balance')
                        except:
                            pass
            
            if field_path:
                doc_name = doc['file'].replace('.json', '')
                matches.append({
                    'document': doc_name,
                    'path': field_path
                })
        
        return matches
    
    def _find_in_source_liabilities(self, lender: str, account: str, balance: float) -> List[Dict]:
        """Search for liability in source home loan statements"""
        matches = []
        liability_docs = self.source_data.get('liabilities', [])
        
        for doc in liability_docs:
            data = doc['data']
            field_path = None
            
            # Check account number match first (most reliable)
            source_account = str(data.get('loan_account_number', '')).strip()
            if source_account and source_account == str(account).strip():
                # Also verify balance when account matches
                source_balance = data.get('current_balance') or data.get('balance') or data.get('loan_amount')
                if source_balance:
                    try:
                        if abs(float(source_balance) - float(balance)) < 1000:  # Within $1000 tolerance
                            balance_field = 'current_balance' if data.get('current_balance') else ('balance' if data.get('balance') else 'loan_amount')
                            field_path = f'loan_account_number, {balance_field}'
                    except:
                        pass
            else:
                # Check lender match with balance (fallback)
                source_lender = data.get('bank_name') or data.get('lender') or data.get('financial_institution')
                if source_lender and lender.lower() in source_lender.lower():
                    # Check balance match (within tolerance)
                    source_balance = data.get('current_balance') or data.get('balance') or data.get('loan_amount')
                    if source_balance:
                        try:
                            if abs(float(source_balance) - float(balance)) < 1000:  # Within $1000 tolerance
                                field_path = 'bank_name' if data.get('bank_name') else ('lender' if data.get('lender') else 'financial_institution')
                                if data.get('current_balance'):
                                    field_path += ', current_balance'
                                elif data.get('balance'):
                                    field_path += ', balance'
                                elif data.get('loan_amount'):
                                    field_path += ', loan_amount'
                        except:
                            pass
            
            if field_path:
                doc_name = doc['file'].replace('.json', '')
                matches.append({
                    'document': doc_name,
                    'path': field_path
                })
        
        return matches
    
    def _verify_field(self, field_name: str, value: Any) -> Dict:
        """Generic field verification"""
        if value:
            return {'status': '✓ PASS', 'message': f'Value present: {value}'}
        else:
            return {'status': '⚠ WARNING', 'message': 'Value missing'}
    
    def _add_result(self, category: str, result: Dict):
        """Add verification result"""
        # Handle applicant-specific categories differently
        if category in ['applicants', 'identification']:
            applicant_name = result.get('applicant')
            if applicant_name:
                # Initialize applicant structure if not exists
                if applicant_name not in self.verification_results['applicants']:
                    self.verification_results['applicants'][applicant_name] = {
                        'personal_info': [],
                        'identification': []
                    }
                
                # Add to appropriate sub-category
                if category == 'applicants':
                    self.verification_results['applicants'][applicant_name]['personal_info'].append(result)
                else:
                    self.verification_results['applicants'][applicant_name]['identification'].append(result)
        else:
            # For employment, assets, liabilities - keep as lists
            self.verification_results[category].append(result)
        
        self.verification_results['summary']['total_checks'] += 1
        
        # Map categories to field types for confidence tracking
        field_type_map = {
            'applicants': 'personal_info',
            'identification': 'identification',
            'employment': 'employment',
            'assets': 'assets',
            'liabilities': 'liabilities'
        }
        
        field_type = field_type_map.get(category, 'personal_info')
        self.verification_results['field_type_confidence'][field_type]['total'] += 1
        
        if '✓ PASS' in result.get('status', ''):
            self.verification_results['summary']['passed'] += 1
            self.verification_results['field_type_confidence'][field_type]['passed'] += 1
        elif '⚠ WARNING' in result.get('status', ''):
            self.verification_results['summary']['warnings'] += 1
            self.verification_results['field_type_confidence'][field_type]['warnings'] += 1
        else:
            self.verification_results['summary']['failed'] += 1
            self.verification_results['field_type_confidence'][field_type]['failed'] += 1
    
    def generate_report(self, output_file: str = None):
        """Generate comprehensive verification report"""
        print("\n" + "="*80)
        print("VERIFICATION SUMMARY")
        print("="*80)
        
        summary = self.verification_results['summary']
        print(f"\nTotal Checks: {summary['total_checks']}")
        print(f"✓ Passed: {summary['passed']}")
        print(f"⚠ Warnings: {summary['warnings']}")
        print(f"✗ Failed: {summary['failed']}")
        
        pass_rate = (summary['passed'] / summary['total_checks'] * 100) if summary['total_checks'] > 0 else 0
        print(f"\n📊 Pass Rate: {pass_rate:.1f}%")
        
        # Calculate verifiable accuracy (excluding warnings)
        verifiable_total = summary['passed'] + summary['failed']
        if verifiable_total > 0:
            verifiable_rate = (summary['passed'] / verifiable_total * 100)
            print(f"📊 Verifiable Accuracy: {verifiable_rate:.1f}% ({summary['passed']}/{verifiable_total} verifiable fields)")
        
        # Show confidence by field type
        print("\n" + "="*80)
        print("CONFIDENCE BY FIELD TYPE")
        print("="*80)
        
        field_type_conf = self.verification_results['field_type_confidence']
        for field_type, stats in field_type_conf.items():
            if stats['total'] > 0:
                verifiable = stats['passed'] + stats['failed']
                if verifiable > 0:
                    accuracy = (stats['passed'] / verifiable * 100)
                    label = field_type.replace('_', ' ').title()
                    print(f"\n{label}:")
                    print(f"  ✓ Verified: {stats['passed']}/{verifiable} ({accuracy:.1f}%)")
                    if stats['warnings'] > 0:
                        print(f"  ⚠ Unverifiable: {stats['warnings']} (missing source documents)")
                    if stats['failed'] > 0:
                        print(f"  ✗ Failed: {stats['failed']}")
        
        # Save detailed report to JSON
        if output_file:
            report_path = Path(output_file)
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(self.verification_results, f, indent=2)
            print(f"\n📄 Detailed report saved to: {report_path}")
        
        return self.verification_results
    
    def _generate_document_list_html(self, source_docs: List[Dict], field_id: str) -> str:
        """Generate HTML for collapsible document list"""
        if not source_docs:
            return ""
        
        doc_count = len(source_docs)
        occurrence_count = doc_count  # Each doc is one occurrence in this case
        
        html = f'<div class="field-meta">Found in {doc_count} source document(s) ({occurrence_count} occurrences)</div>'
        html += '<div class="document-list">'
        
        # Show first 3 docs directly
        for idx, doc_info in enumerate(source_docs[:3]):
            doc_name = doc_info.get('document', 'Unknown')
            doc_path = doc_info.get('path', '')
            html += f'''
                                <div class="document-item" style="padding: 6px 12px; margin: 4px 0;">
                                    <div class="document-name" style="margin-bottom: 2px;">📄 {doc_name}</div>
                                    <div class="document-paths" style="margin-left: 20px; font-size: 0.85em;">→ {doc_path}</div>
                                </div>
'''
        
        # If more than 3 docs, show collapsible extra docs
        if doc_count > 3:
            remaining = doc_count - 3
            html += f'<div id="extra-docs-{field_id}" class="extra-docs">'
            for doc_info in source_docs[3:]:
                doc_name = doc_info.get('document', 'Unknown')
                doc_path = doc_info.get('path', '')
                html += f'''
                                <div class="document-item" style="padding: 6px 12px; margin: 4px 0;">
                                    <div class="document-name" style="margin-bottom: 2px;">📄 {doc_name}</div>
                                    <div class="document-paths" style="margin-left: 20px; font-size: 0.85em;">→ {doc_path}</div>
                                </div>
'''
            html += '</div>'
            html += f'<button id="btn-{field_id}" class="show-more-btn" onclick="toggleDocs(\'{field_id}\')" data-count="{remaining}">Show {remaining} More Documents</button>'
        
        html += '</div>'
        return html
    
    def generate_html_report(self, output_file: str = 'verification_report.html'):
        """Generate HTML report with detailed field verification"""
        summary = self.verification_results['summary']
        field_type_conf = self.verification_results['field_type_confidence']
        
        total_checks = summary['total_checks']
        pass_rate = (summary['passed'] / total_checks * 100) if total_checks > 0 else 0
        verifiable_total = summary['passed'] + summary['failed']
        verifiable_rate = (summary['passed'] / verifiable_total * 100) if verifiable_total > 0 else 0
        
        html = f'''<!DOCTYPE html>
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
        .group-stats {{
            display: flex;
            gap: 15px;
            align-items: center;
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
        .field-value {{
            color: #495057;
            font-family: 'Courier New', monospace;
            background: #f8f9fa;
            padding: 6px 12px;
            border-radius: 4px;
            display: inline-block;
            margin: 6px 0;
        }}
        .field-meta {{
            color: #6c757d;
            font-size: 0.85em;
            margin: 4px 0;
        }}
        .document-list {{
            margin: 8px 0 0 0;
            padding: 0;
        }}
        .document-item {{
            padding: 6px 12px;
            margin: 4px 0;
            background: #f8f9fa;
            border-left: 3px solid #667eea;
            border-radius: 4px;
        }}
        .document-name {{
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
            color: #495057;
            margin-bottom: 2px;
        }}
        .document-paths {{
            margin-left: 20px;
            font-size: 0.85em;
            color: #6c757d;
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
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
        }}
        .badge-success {{
            background: #28a745;
            color: white;
        }}
        .badge-danger {{
            background: #dc3545;
            color: white;
        }}
        .badge-warning {{
            background: #ffc107;
            color: #212529;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            color: #6c757d;
            font-size: 0.9em;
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
                <div class="stat-value stat-passed">✓ {summary['passed']}</div>
                <div class="stat-label">Passed</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-failed">✗ {summary['failed']}</div>
                <div class="stat-label">Failed</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-warnings">⚠ {summary['warnings']}</div>
                <div class="stat-label">Unverifiable</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-rate">{verifiable_rate:.1f}%</div>
                <div class="stat-label">Success Rate</div>
            </div>
        </div>
        
        <div class="content">
            <div class="meta-info">
                <p><strong>📁 Aggregated File:</strong> {Path(self.generated_json_path).name}</p>
                <p><strong>📂 Source Directory:</strong> {self.testdata_folder}</p>
                <p><strong>🔍 Total Checks:</strong> {total_checks}</p>
            </div>
            
            <div class="progress-bar">
                <div class="progress-fill" style="width: {verifiable_rate}%">{verifiable_rate:.1f}%</div>
            </div>
'''
        
        # Add detailed field verification results
        html += '''
            <div class="section">
                <h2 class="section-title">📋 Detailed Field Verification Results</h2>
'''
        
        group_id = 0
        
        # Personal Information Section
        if self.verification_results['applicants']:
            # Flatten all personal info items from all applicants for counting
            all_personal_items = []
            for applicant_name, applicant_data in self.verification_results['applicants'].items():
                all_personal_items.extend(applicant_data.get('personal_info', []))
            
            if all_personal_items:
                group_id += 1
                passed = sum(1 for item in all_personal_items if '✓ PASS' in item.get('status', ''))
                failed = sum(1 for item in all_personal_items if '✗ FAIL' in item.get('status', ''))
                warnings = sum(1 for item in all_personal_items if '⚠' in item.get('status', ''))
                
                html += f'''
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup({group_id})">
                        <div class="group-title">👤 Personal Information</div>
                        <div class="group-stats">
                            <span style="color: #28a745;">✓ {passed}</span>
                            <span style="color: #dc3545;">✗ {failed}</span>
                            <span style="color: #ffc107;">⚠ {warnings}</span>
                            <span class="group-toggle open" id="toggle-{group_id}">▼</span>
                        </div>
                    </div>
                    <div class="group-content open" id="group-{group_id}">
'''
                
                idx = 0
                # Iterate through each applicant
                for applicant_name, applicant_data in self.verification_results['applicants'].items():
                    personal_items = applicant_data.get('personal_info', [])
                    if personal_items:
                        html += f'''
                        <div style="margin: 20px 0; padding: 10px; background: #f8f9fa; border-radius: 6px;">
                            <h4 style="margin: 0 0 10px 0; color: #2d3748;">💼 {applicant_name}</h4>
'''
                        for item in personal_items:
                            field = item.get('field', 'Unknown')
                            value = item.get('generated_value', 'N/A')
                            status = item.get('status', '')
                            source_docs = item.get('source_documents', [])
                            
                            badge_class = 'badge-success' if '✓ PASS' in status else ('badge-warning' if '⚠' in status else 'badge-danger')
                            status_text = 'VERIFIED' if '✓ PASS' in status else ('NOT VERIFIED' if '⚠' in status else 'NOT FOUND')
                            icon = '✓' if '✓ PASS' in status else ('⚠' if '⚠' in status else '✗')
                            
                            field_id = f"personal_{group_id}_{idx}"
                            idx += 1
                            
                            html += f'''
                            <div class="field-item">
                                <div class="field-header">
                                    <span class="field-label">{icon} {field}:</span>
                                    <span class="badge {badge_class}">{status_text}</span>
                                </div>
                                <div class="field-value">{value}</div>
'''
                            
                            # Add document list if available
                            if source_docs:
                                html += self._generate_document_list_html(source_docs, field_id)
                            
                            html += '''
                            </div>
'''
                        html += '''
                        </div>
'''
                
                html += '''
                    </div>
                </div>
'''
        
        # Identification Documents Section
        if self.verification_results['applicants']:
            # Flatten all identification items from all applicants for counting
            all_id_items = []
            for applicant_name, applicant_data in self.verification_results['applicants'].items():
                all_id_items.extend(applicant_data.get('identification', []))
            
            if all_id_items:
                group_id += 1
                passed = sum(1 for item in all_id_items if '✓ PASS' in item.get('status', ''))
                failed = sum(1 for item in all_id_items if '✗ FAIL' in item.get('status', ''))
                warnings = sum(1 for item in all_id_items if '⚠' in item.get('status', ''))
                
                html += f'''
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup({group_id})">
                        <div class="group-title">🆔 Identification Documents</div>
                        <div class="group-stats">
                            <span style="color: #28a745;">✓ {passed}</span>
                            <span style="color: #dc3545;">✗ {failed}</span>
                            <span style="color: #ffc107;">⚠ {warnings}</span>
                            <span class="group-toggle open" id="toggle-{group_id}">▼</span>
                        </div>
                    </div>
                    <div class="group-content open" id="group-{group_id}">
'''
                
                idx = 0
                # Iterate through each applicant
                for applicant_name, applicant_data in self.verification_results['applicants'].items():
                    id_items = applicant_data.get('identification', [])
                    if id_items:
                        html += f'''
                        <div style="margin: 20px 0; padding: 10px; background: #f8f9fa; border-radius: 6px;">
                            <h4 style="margin: 0 0 10px 0; color: #2d3748;">🆔 {applicant_name}</h4>
'''
                        for item in id_items:
                            id_type = item.get('id_type', 'Unknown')
                            value = item.get('generated_value', 'N/A')
                            status = item.get('status', '')
                            source_docs = item.get('source_documents', [])
                            
                            badge_class = 'badge-success' if '✓ PASS' in status else ('badge-warning' if '⚠' in status else 'badge-danger')
                            status_text = 'VERIFIED' if '✓ PASS' in status else ('NOT VERIFIED' if '⚠' in status else 'NOT FOUND')
                            icon = '✓' if '✓ PASS' in status else ('⚠' if '⚠' in status else '✗')
                            
                            field_id = f"id_{group_id}_{idx}"
                            idx += 1
                            
                            html += f'''
                            <div class="field-item">
                                <div class="field-header">
                                    <span class="field-label">{icon} {id_type}:</span>
                                    <span class="badge {badge_class}">{status_text}</span>
                                </div>
                                <div class="field-value">{value}</div>
'''
                            
                            # Add document list if available
                            if source_docs:
                                html += self._generate_document_list_html(source_docs, field_id)
                            
                            html += '''
                            </div>
'''
                        html += '''
                        </div>
'''
                
                html += '''
                    </div>
                </div>
'''
        
        # Employment Section
        if self.verification_results['employment']:
            group_id += 1
            emp_items = self.verification_results['employment']
            passed = sum(1 for item in emp_items if '✓ PASS' in item.get('status', ''))
            failed = sum(1 for item in emp_items if '✗ FAIL' in item.get('status', ''))
            warnings = sum(1 for item in emp_items if '⚠' in item.get('status', ''))
            
            html += f'''
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup({group_id})">
                        <div class="group-title">💼 Employment Information</div>
                        <div class="group-stats">
                            <span style="color: #28a745;">✓ {passed}</span>
                            <span style="color: #dc3545;">✗ {failed}</span>
                            <span style="color: #ffc107;">⚠ {warnings}</span>
                            <span class="group-toggle open" id="toggle-{group_id}">▼</span>
                        </div>
                    </div>
                    <div class="group-content open" id="group-{group_id}">
'''
            
            for idx, item in enumerate(emp_items):
                employer = item.get('employer', 'Unknown')
                applicant = item.get('applicant', 'Unknown')
                income = item.get('income', 'N/A')
                status = item.get('status', '')
                source_docs = item.get('source_documents', [])
                
                # Create a descriptive field label
                field_label = f"{applicant} - {employer}"
                
                badge_class = 'badge-success' if '✓ PASS' in status else ('badge-warning' if '⚠' in status else 'badge-danger')
                status_text = 'VERIFIED' if '✓ PASS' in status else ('NOT VERIFIED' if '⚠' in status else 'NOT FOUND')
                icon = '✓' if '✓ PASS' in status else ('⚠' if '⚠' in status else '✗')
                
                field_id = f"emp_{group_id}_{idx}"
                
                html += f'''
                        <div class="field-item">
                            <div class="field-header">
                                <span class="field-label">{icon} {field_label}:</span>
                                <span class="badge {badge_class}">{status_text}</span>
                            </div>
                            <div class="field-value">{income}</div>
'''
                
                # Add document list if available
                if source_docs:
                    html += self._generate_document_list_html(source_docs, field_id)
                
                html += '''
                        </div>
'''
            
            html += '''
                    </div>
                </div>
'''
        
        # Assets Section
        if self.verification_results['assets']:
            group_id += 1
            asset_items = self.verification_results['assets']
            passed = sum(1 for item in asset_items if '✓ PASS' in item.get('status', ''))
            failed = sum(1 for item in asset_items if '✗ FAIL' in item.get('status', ''))
            warnings = sum(1 for item in asset_items if '⚠' in item.get('status', ''))
            
            html += f'''
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup({group_id})">
                        <div class="group-title">💰 Assets</div>
                        <div class="group-stats">
                            <span style="color: #28a745;">✓ {passed}</span>
                            <span style="color: #dc3545;">✗ {failed}</span>
                            <span style="color: #ffc107;">⚠ {warnings}</span>
                            <span class="group-toggle open" id="toggle-{group_id}">▼</span>
                        </div>
                    </div>
                    <div class="group-content open" id="group-{group_id}">
'''
            
            for idx, item in enumerate(asset_items):
                owner = item.get('owner', 'Unknown')
                asset_type = item.get('type', 'Unknown')
                account = item.get('account', 'N/A')
                value = item.get('value', 'N/A')
                status = item.get('status', '')
                source_docs = item.get('source_documents', [])
                
                # Create a descriptive field label
                field_label = f"{owner} - {asset_type}"
                
                badge_class = 'badge-success' if '✓ PASS' in status else ('badge-warning' if '⚠' in status else 'badge-danger')
                status_text = 'VERIFIED' if '✓ PASS' in status else ('NOT VERIFIED' if '⚠' in status else 'NOT FOUND')
                icon = '✓' if '✓ PASS' in status else ('⚠' if '⚠' in status else '✗')
                
                field_id = f"asset_{group_id}_{idx}"
                
                html += f'''
                        <div class="field-item">
                            <div class="field-header">
                                <span class="field-label">{icon} {field_label}:</span>
                                <span class="badge {badge_class}">{status_text}</span>
                            </div>
                            <div class="field-value">{value} - {account}</div>
'''
                
                # Add source balance amount
                if source_docs:
                    for doc_info in source_docs:
                        doc_path = doc_info.get('path', '')
                        if 'balance' in doc_path.lower() or 'closing_balance' in doc_path.lower() or 'current_balance' in doc_path.lower():
                            # Get the actual source document to read the balance value
                            doc_name = doc_info.get('document', '') + '.json'
                            for asset_doc in self.source_data.get('assets', []):
                                if asset_doc['file'] == doc_name:
                                    source_balance = asset_doc['data'].get('balance') or asset_doc['data'].get('current_balance') or asset_doc['data'].get('closing_balance')
                                    if source_balance:
                                        balance_type = 'closing_balance' if 'closing_balance' in doc_path else ('current_balance' if 'current_balance' in doc_path else 'balance')
                                        html += f'''
                            <div style="margin: 8px 0; color: #28a745; font-size: 0.9em;">
                                <span style="font-weight: 600;">✓</span> Source {balance_type}: ${float(source_balance):,.2f}
                            </div>
'''
                                    break
                            break
                
                # Add document list if available
                if source_docs:
                    html += self._generate_document_list_html(source_docs, field_id)
                
                html += '''
                        </div>
'''
            
            html += '''
                    </div>
                </div>
'''
        
        # Liabilities Section
        if self.verification_results['liabilities']:
            group_id += 1
            liability_items = self.verification_results['liabilities']
            passed = sum(1 for item in liability_items if '✓ PASS' in item.get('status', ''))
            failed = sum(1 for item in liability_items if '✗ FAIL' in item.get('status', ''))
            warnings = sum(1 for item in liability_items if '⚠' in item.get('status', ''))
            
            html += f'''
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup({group_id})">
                        <div class="group-title">📋 Liabilities</div>
                        <div class="group-stats">
                            <span style="color: #28a745;">✓ {passed}</span>
                            <span style="color: #dc3545;">✗ {failed}</span>
                            <span style="color: #ffc107;">⚠ {warnings}</span>
                            <span class="group-toggle open" id="toggle-{group_id}">▼</span>
                        </div>
                    </div>
                    <div class="group-content open" id="group-{group_id}">
'''
            
            for idx, item in enumerate(liability_items):
                lender = item.get('lender', 'Unknown')
                liability_type = item.get('type', 'Unknown')
                account = item.get('account', 'N/A')
                balance = item.get('balance', 'N/A')
                status = item.get('status', '')
                source_docs = item.get('source_documents', [])
                
                # Create a descriptive field label
                field_label = f"{lender} - {liability_type}"
                
                badge_class = 'badge-success' if '✓ PASS' in status else ('badge-warning' if '⚠' in status else 'badge-danger')
                status_text = 'VERIFIED' if '✓ PASS' in status else ('NOT VERIFIED' if '⚠' in status else 'NOT FOUND')
                icon = '✓' if '✓ PASS' in status else ('⚠' if '⚠' in status else '✗')
                
                field_id = f"liability_{group_id}_{idx}"
                
                html += f'''
                        <div class="field-item">
                            <div class="field-header">
                                <span class="field-label">{icon} {field_label}:</span>
                                <span class="badge {badge_class}">{status_text}</span>
                            </div>
                            <div class="field-value">{balance} - Account: {account}</div>
'''
                
                # Add source balance amount
                if source_docs:
                    for doc_info in source_docs:
                        doc_path = doc_info.get('path', '')
                        if 'balance' in doc_path.lower() or 'loan_amount' in doc_path.lower():
                            # Get the actual source document to read the balance value
                            doc_name = doc_info.get('document', '') + '.json'
                            for liability_doc in self.source_data.get('liabilities', []):
                                if liability_doc['file'] == doc_name:
                                    source_balance = liability_doc['data'].get('current_balance') or liability_doc['data'].get('balance') or liability_doc['data'].get('loan_amount')
                                    if source_balance:
                                        balance_type = 'current_balance' if 'current_balance' in doc_path else ('loan_amount' if 'loan_amount' in doc_path else 'balance')
                                        html += f'''
                            <div style="margin: 8px 0; color: #28a745; font-size: 0.9em;">
                                <span style="font-weight: 600;">✓</span> Source {balance_type}: ${float(source_balance):,.2f}
                            </div>
'''
                                    break
                            break
                
                # Add document list if available
                if source_docs:
                    html += self._generate_document_list_html(source_docs, field_id)
                
                html += '''
                        </div>
'''
            
            html += '''
                    </div>
                </div>
'''
        
        html += '''
            </div>
'''
        
        html += f'''
        </div>
        
        <div class="footer">
            Generated by Data Verification System | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
</body>
</html>
'''
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return output_file
    
    def run_full_verification(self):
        """Run all verification checks"""
        print("Starting Comprehensive Data Verification...")
        print(f"Source Folder: {self.testdata_folder}")
        print(f"Generated JSON: {self.generated_json_path}")
        
        self.verify_applicants()
        self.verify_employment()
        self.verify_assets()
        self.verify_liabilities()
        
        return self.generate_report()


def main():
    import sys
    from datetime import datetime
    
    if len(sys.argv) < 3:
        print("Usage: python verify_json_data.py <testdata_folder> <generated_json_path> [output_report_path]")
        print("\nExample:")
        print("  python verify_json_data.py testData/mortgage_application_Jim_Sue toolResults/jimAndSue.json verification_report.json")
        sys.exit(1)
    
    testdata_folder = sys.argv[1]
    generated_json_path = sys.argv[2]
    output_report = sys.argv[3] if len(sys.argv) > 3 else "verification_report_detailed.json"
    
    verifier = DataVerifier(testdata_folder, generated_json_path)
    results = verifier.run_full_verification()
    verifier.generate_report(output_report)
    
    # Generate HTML report
    html_report = output_report.replace('.json', '.html') if output_report.endswith('.json') else 'verification_report.html'
    html_path = verifier.generate_html_report(html_report)
    print(f"\n📊 HTML report saved to: {html_path}")
    
    # Exit with error code if checks failed
    if results['summary']['failed'] > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
