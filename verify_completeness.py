"""
Completeness Verification Script
Checks if all extractable fields from testData source files are present in the aggregated JSON
Direction: testData → toolResults (reverse of verify_json_data.py)
"""

from pathlib import Path
from typing import Dict, List, Any
from collections import defaultdict
from datetime import datetime
import json
import sys


class CompletenessVerifier:
    def __init__(self, testdata_folder: str, generated_json_path: str):
        self.testdata_folder = Path(testdata_folder)
        self.generated_json_path = Path(generated_json_path)
        self.source_data = self._load_source_data()
        self.generated_data = self._load_generated_data()
        self.completeness_results = {
            'expected_fields': [],
            'missing_fields': [],
            'extracted_fields': [],
            'summary': {
                'total_expected': 0,
                'extracted': 0,
                'missing': 0
            },
            'by_category': {
                'personal_info': {'expected': 0, 'extracted': 0, 'missing': 0},
                'identification': {'expected': 0, 'extracted': 0, 'missing': 0},
                'employment': {'expected': 0, 'extracted': 0, 'missing': 0},
                'assets': {'expected': 0, 'extracted': 0, 'missing': 0},
                'liabilities': {'expected': 0, 'extracted': 0, 'missing': 0}
            }
        }
    
    def _load_source_data(self) -> Dict[str, List[Dict]]:
        """Load all source JSON files from testData folder"""
        source_data = defaultdict(list)
        
        for json_file in self.testdata_folder.glob('*.json'):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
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
    
    def _get_person_from_filename(self, filename: str) -> str:
        """Extract person name from filename"""
        # Common patterns: james_volt, jim_johnson, sue_smith
        parts = filename.lower().split('_')
        # Try to find name pattern
        for i, part in enumerate(parts):
            if i + 1 < len(parts) and not any(x in part for x in ['payslip', 'bank', 'statement', 'drivers', 'licence', 'medicare', 'home', 'loan', 'ato', 'notice', 'payg', 'salary', 'credit', 'phone', 'transcript', 'passport']):
                return f"{part} {parts[i+1]}"
        return "Unknown"
    
    def check_personal_info(self):
        """Check if personal info from source docs is in generated JSON"""
        print("\n" + "="*80)
        print("CHECKING PERSONAL INFO COMPLETENESS")
        print("="*80)
        
        # Get all ID docs and phone transcripts as they contain personal info
        all_docs = []
        all_docs.extend(self.source_data.get('identification', []))
        all_docs.extend(self.source_data.get('phone_transcripts', []))
        
        # Group by person
        person_data = defaultdict(lambda: {'first_name': None, 'last_name': None, 'dob': None, 'gender': None, 'address': None, 'phone': None})
        
        for doc in all_docs:
            data = doc['data']
            person = self._get_person_from_filename(doc['file'])
            
            if data.get('first_name'):
                person_data[person]['first_name'] = data['first_name']
            if data.get('last_name'):
                person_data[person]['last_name'] = data['last_name']
            if data.get('date_of_birth') or data.get('dob'):
                person_data[person]['dob'] = data.get('date_of_birth') or data.get('dob')
            if data.get('sex') or data.get('gender'):
                person_data[person]['gender'] = data.get('sex') or data.get('gender')
            if data.get('address'):
                person_data[person]['address'] = data['address']
            if data.get('phone') or data.get('phone_number') or data.get('customer_phone'):
                person_data[person]['phone'] = data.get('phone') or data.get('phone_number') or data.get('customer_phone')
        
        # Get applicants from generated JSON
        try:
            applicants = self.generated_data.get('personal', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            applicants = []
        
        # Check completeness
        for person, expected_data in person_data.items():
            print(f"\n👤 Person: {person.title()}")
            
            for field, expected_value in expected_data.items():
                if expected_value:
                    self.completeness_results['summary']['total_expected'] += 1
                    self.completeness_results['by_category']['personal_info']['expected'] += 1
                    
                    # Search in generated data
                    found = False
                    for applicant in applicants:
                        if field == 'first_name' and applicant.get('first_name', '').lower() == expected_value.lower():
                            found = True
                        elif field == 'last_name' and applicant.get('last_name', '').lower() == expected_value.lower():
                            found = True
                        elif field == 'dob' and (applicant.get('date_of_birth', '').split('T')[0] == str(expected_value).split('T')[0]):
                            found = True
                        elif field == 'gender' and applicant.get('gender', '').upper()[0] == str(expected_value).upper()[0]:
                            found = True
                        elif field == 'address' and applicant.get('current_address') and expected_value.lower() in applicant.get('current_address', '').lower():
                            found = True
                        elif field == 'phone' and applicant.get('phone_number'):
                            clean_expected = ''.join(c for c in str(expected_value) if c.isdigit())
                            clean_found = ''.join(c for c in applicant.get('phone_number', '') if c.isdigit())
                            if clean_expected == clean_found:
                                found = True
                    
                    status = '✓ EXTRACTED' if found else '✗ MISSING'
                    field_info = {
                        'category': 'personal_info',
                        'person': person,
                        'field': field,
                        'expected_value': str(expected_value)[:50],
                        'found': found
                    }
                    
                    if found:
                        self.completeness_results['summary']['extracted'] += 1
                        self.completeness_results['by_category']['personal_info']['extracted'] += 1
                        self.completeness_results['extracted_fields'].append(field_info)
                    else:
                        self.completeness_results['summary']['missing'] += 1
                        self.completeness_results['by_category']['personal_info']['missing'] += 1
                        self.completeness_results['missing_fields'].append(field_info)
                    
                    print(f"  {status} - {field}: {str(expected_value)[:50]}")
    
    def check_identification(self):
        """Check if ID documents are in generated JSON"""
        print("\n" + "="*80)
        print("CHECKING IDENTIFICATION COMPLETENESS")
        print("="*80)
        
        id_docs = self.source_data.get('identification', [])
        
        # Get applicants from generated JSON
        try:
            applicants = self.generated_data.get('personal', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            applicants = []
        
        for doc in id_docs:
            data = doc['data']
            person = self._get_person_from_filename(doc['file'])
            print(f"\n🆔 {person.title()} - {doc['file']}")
            
            # Check driver's license
            if data.get('license_number') or data.get('licence_number'):
                license_num = data.get('license_number') or data.get('licence_number')
                self.completeness_results['summary']['total_expected'] += 1
                self.completeness_results['by_category']['identification']['expected'] += 1
                
                found = any(str(applicant.get('drivers_licence_number')) == str(license_num) for applicant in applicants)
                status = '✓ EXTRACTED' if found else '✗ MISSING'
                
                field_info = {
                    'category': 'identification',
                    'person': person,
                    'field': 'drivers_licence',
                    'expected_value': str(license_num),
                    'found': found
                }
                
                if found:
                    self.completeness_results['summary']['extracted'] += 1
                    self.completeness_results['by_category']['identification']['extracted'] += 1
                    self.completeness_results['extracted_fields'].append(field_info)
                else:
                    self.completeness_results['summary']['missing'] += 1
                    self.completeness_results['by_category']['identification']['missing'] += 1
                    self.completeness_results['missing_fields'].append(field_info)
                
                print(f"  {status} - Driver's License: {license_num}")
            
            # Check Medicare
            if data.get('medicare_number'):
                medicare_num = data.get('medicare_number')
                irn = data.get('individual_number') or data.get('irn', '')
                self.completeness_results['summary']['total_expected'] += 1
                self.completeness_results['by_category']['identification']['expected'] += 1
                
                # Search for medicare in generated data
                found = False
                for applicant in applicants:
                    gen_medicare = applicant.get('medicare_number', '')
                    if gen_medicare:
                        clean_source = ''.join(c for c in str(medicare_num) if c.isdigit())
                        clean_gen = ''.join(c for c in gen_medicare if c.isdigit())
                        if clean_source[:9] in clean_gen:
                            found = True
                            break
                
                status = '✓ EXTRACTED' if found else '✗ MISSING'
                medicare_display = f"{medicare_num} / {irn}" if irn else medicare_num
                
                field_info = {
                    'category': 'identification',
                    'person': person,
                    'field': 'medicare',
                    'expected_value': str(medicare_display),
                    'found': found
                }
                
                if found:
                    self.completeness_results['summary']['extracted'] += 1
                    self.completeness_results['by_category']['identification']['extracted'] += 1
                    self.completeness_results['extracted_fields'].append(field_info)
                else:
                    self.completeness_results['summary']['missing'] += 1
                    self.completeness_results['by_category']['identification']['missing'] += 1
                    self.completeness_results['missing_fields'].append(field_info)
                
                print(f"  {status} - Medicare: {medicare_display}")
    
    def check_employment(self):
        """Check if employment records are in generated JSON"""
        print("\n" + "="*80)
        print("CHECKING EMPLOYMENT COMPLETENESS")
        print("="*80)
        
        emp_docs = self.source_data.get('employment', [])
        
        # Get employment from generated JSON
        try:
            employment_items = self.generated_data.get('employment', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            employment_items = []
        
        for doc in emp_docs:
            data = doc['data']
            person = self._get_person_from_filename(doc['file'])
            employer = data.get('employer_name') or data.get('company_name', 'Unknown')
            income = data.get('gross_pay') or data.get('annual_salary') or data.get('ytd_gross') or data.get('gross_income')
            
            if employer and income:
                print(f"\n💼 {person.title()} - {employer}")
                
                self.completeness_results['summary']['total_expected'] += 1
                self.completeness_results['by_category']['employment']['expected'] += 1
                
                # Search in generated employment
                found = False
                for emp in employment_items:
                    gen_employer = emp.get('employer_name', '')
                    gen_income = emp.get('income', [])
                    gen_amount = gen_income[0].get('amount') if gen_income else None
                    
                    if gen_employer and employer.lower() in gen_employer.lower():
                        if gen_amount and abs(float(gen_amount) - float(income)) < 1:
                            found = True
                            break
                
                status = '✓ EXTRACTED' if found else '✗ MISSING'
                
                field_info = {
                    'category': 'employment',
                    'person': person,
                    'field': 'employment',
                    'expected_value': f"{employer}: ${float(income):,.2f}",
                    'found': found
                }
                
                if found:
                    self.completeness_results['summary']['extracted'] += 1
                    self.completeness_results['by_category']['employment']['extracted'] += 1
                    self.completeness_results['extracted_fields'].append(field_info)
                else:
                    self.completeness_results['summary']['missing'] += 1
                    self.completeness_results['by_category']['employment']['missing'] += 1
                    self.completeness_results['missing_fields'].append(field_info)
                
                print(f"  {status} - Income: ${float(income):,.2f}")
    
    def check_assets(self):
        """Check if bank accounts are in generated JSON"""
        print("\n" + "="*80)
        print("CHECKING ASSETS COMPLETENESS")
        print("="*80)
        
        asset_docs = self.source_data.get('assets', [])
        
        # Get assets from generated JSON
        try:
            assets = self.generated_data.get('asset', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            assets = []
        
        for doc in asset_docs:
            data = doc['data']
            person = self._get_person_from_filename(doc['file'])
            bsb = data.get('bsb', '')
            account = data.get('account_number', '')
            balance = data.get('balance') or data.get('current_balance') or data.get('closing_balance')
            
            if bsb and account:
                print(f"\n💰 {person.title()} - BSB: {bsb} | Account: {account}")
                
                self.completeness_results['summary']['total_expected'] += 1
                self.completeness_results['by_category']['assets']['expected'] += 1
                
                # Search in generated assets
                found = False
                for asset in assets:
                    gen_bsb = asset.get('bsb', '')
                    gen_account = asset.get('account_number', '')
                    
                    bsb_clean = bsb.replace('-', '').replace(' ', '')
                    gen_bsb_clean = gen_bsb.replace('-', '').replace(' ', '')
                    account_clean = account.replace('-', '').replace(' ', '')
                    gen_account_clean = gen_account.replace('-', '').replace(' ', '')
                    
                    if bsb_clean == gen_bsb_clean and account_clean == gen_account_clean:
                        found = True
                        break
                
                status = '✓ EXTRACTED' if found else '✗ MISSING'
                
                field_info = {
                    'category': 'assets',
                    'person': person,
                    'field': 'bank_account',
                    'expected_value': f"BSB: {bsb} | Account: {account} | Balance: ${float(balance):,.2f}" if balance else f"BSB: {bsb} | Account: {account}",
                    'found': found
                }
                
                if found:
                    self.completeness_results['summary']['extracted'] += 1
                    self.completeness_results['by_category']['assets']['extracted'] += 1
                    self.completeness_results['extracted_fields'].append(field_info)
                else:
                    self.completeness_results['summary']['missing'] += 1
                    self.completeness_results['by_category']['assets']['missing'] += 1
                    self.completeness_results['missing_fields'].append(field_info)
                
                if balance:
                    print(f"  {status} - Balance: ${float(balance):,.2f}")
                else:
                    print(f"  {status} - Account found in source")
    
    def check_liabilities(self):
        """Check if liabilities are in generated JSON"""
        print("\n" + "="*80)
        print("CHECKING LIABILITIES COMPLETENESS")
        print("="*80)
        
        liability_docs = self.source_data.get('liabilities', [])
        
        # Get liabilities from generated JSON
        try:
            liabilities = self.generated_data.get('liability', {}).get('structured', {}).get('result', {}).get('items', [])
        except:
            liabilities = []
        
        for doc in liability_docs:
            data = doc['data']
            person = self._get_person_from_filename(doc['file'])
            lender = data.get('bank_name') or data.get('lender') or data.get('financial_institution', 'Unknown')
            account = data.get('loan_account_number', '')
            balance = data.get('current_balance') or data.get('balance') or data.get('loan_amount')
            
            if lender and (account or balance):
                print(f"\n🏠 {person.title()} - {lender}")
                
                self.completeness_results['summary']['total_expected'] += 1
                self.completeness_results['by_category']['liabilities']['expected'] += 1
                
                # Search in generated liabilities
                found = False
                for liability in liabilities:
                    gen_lender = liability.get('creditor_name', '')
                    gen_account = liability.get('account_number', '')
                    gen_balance = liability.get('current_balance', 0)
                    
                    if lender.lower() in gen_lender.lower():
                        if account and str(account) == str(gen_account):
                            found = True
                            break
                        elif balance and gen_balance:
                            if abs(float(balance) - float(gen_balance)) < 1000:
                                found = True
                                break
                
                status = '✓ EXTRACTED' if found else '✗ MISSING'
                
                field_info = {
                    'category': 'liabilities',
                    'person': person,
                    'field': 'liability',
                    'expected_value': f"{lender}: Account {account} | Balance: ${float(balance):,.2f}" if balance else f"{lender}: Account {account}",
                    'found': found
                }
                
                if found:
                    self.completeness_results['summary']['extracted'] += 1
                    self.completeness_results['by_category']['liabilities']['extracted'] += 1
                    self.completeness_results['extracted_fields'].append(field_info)
                else:
                    self.completeness_results['summary']['missing'] += 1
                    self.completeness_results['by_category']['liabilities']['missing'] += 1
                    self.completeness_results['missing_fields'].append(field_info)
                
                if account:
                    print(f"  {status} - Account: {account}")
                if balance:
                    print(f"           Balance: ${float(balance):,.2f}")
    
    def generate_summary(self):
        """Generate completeness summary"""
        print("\n" + "="*80)
        print("COMPLETENESS SUMMARY")
        print("="*80)
        
        summary = self.completeness_results['summary']
        print(f"\nTotal Expected Fields: {summary['total_expected']}")
        print(f"✓ Extracted: {summary['extracted']}")
        print(f"✗ Missing: {summary['missing']}")
        
        if summary['total_expected'] > 0:
            extraction_rate = (summary['extracted'] / summary['total_expected'] * 100)
            print(f"\n📊 Extraction Rate: {extraction_rate:.1f}%")
        
        # Show by category
        print("\n" + "="*80)
        print("BY CATEGORY")
        print("="*80)
        
        by_cat = self.completeness_results['by_category']
        for category, stats in by_cat.items():
            if stats['expected'] > 0:
                rate = (stats['extracted'] / stats['expected'] * 100)
                label = category.replace('_', ' ').title()
                print(f"\n{label}:")
                print(f"  Expected: {stats['expected']}")
                print(f"  ✓ Extracted: {stats['extracted']}")
                print(f"  ✗ Missing: {stats['missing']}")
                print(f"  Rate: {rate:.1f}%")
        
        # Show missing fields
        if self.completeness_results['missing_fields']:
            print("\n" + "="*80)
            print("MISSING FIELDS DETAIL")
            print("="*80)
            
            for field in self.completeness_results['missing_fields']:
                print(f"\n✗ {field['category'].replace('_', ' ').title()}")
                print(f"  Person: {field['person'].title()}")
                print(f"  Field: {field['field']}")
                print(f"  Expected: {field['expected_value']}")
    
    def save_report(self, output_file: str):
        """Save completeness report to JSON"""
        report_path = Path(output_file)
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(self.completeness_results, f, indent=2)
        print(f"\n📄 Completeness report saved to: {report_path}")
    
    def generate_html_report(self, output_file: str = 'completeness_report.html'):
        """Generate HTML completeness report"""
        summary = self.completeness_results['summary']
        by_cat = self.completeness_results['by_category']
        
        total_expected = summary['total_expected']
        extraction_rate = (summary['extracted'] / total_expected * 100) if total_expected > 0 else 0
        
        html = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Data Completeness Report</title>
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
        .stat-expected {{ color: #17a2b8; }}
        .stat-extracted {{ color: #28a745; }}
        .stat-missing {{ color: #dc3545; }}
        .stat-rate {{ color: #667eea; }}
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
        .category-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin: 20px 0;
        }}
        .category-card {{
            background: #f8f9fa;
            border: 2px solid #e9ecef;
            border-radius: 8px;
            padding: 20px;
            transition: transform 0.2s;
        }}
        .category-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
        }}
        .category-header {{
            font-size: 1.2em;
            font-weight: 600;
            color: #2d3748;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .category-stats {{
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        .stat-row {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 8px;
            background: white;
            border-radius: 4px;
        }}
        .stat-row-label {{
            font-size: 0.9em;
            color: #6c757d;
        }}
        .stat-row-value {{
            font-weight: 600;
        }}
        .rate-badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.9em;
            font-weight: 600;
            margin-top: 10px;
        }}
        .rate-excellent {{ background: #28a745; color: white; }}
        .rate-good {{ background: #20c997; color: white; }}
        .rate-fair {{ background: #ffc107; color: #212529; }}
        .rate-poor {{ background: #dc3545; color: white; }}
        .field-list {{
            margin: 20px 0;
        }}
        .field-item {{
            background: #f8f9fa;
            border-left: 4px solid #dc3545;
            padding: 15px;
            margin: 10px 0;
            border-radius: 4px;
        }}
        .field-item.extracted {{
            border-left-color: #28a745;
            background: #f1f9f4;
        }}
        .field-category {{
            font-size: 0.85em;
            color: #6c757d;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 5px;
        }}
        .field-person {{
            font-size: 1.1em;
            font-weight: 600;
            color: #2d3748;
            margin-bottom: 5px;
        }}
        .field-detail {{
            font-size: 0.95em;
            color: #495057;
            margin: 5px 0;
        }}
        .field-value {{
            font-family: 'Courier New', monospace;
            background: white;
            padding: 8px 12px;
            border-radius: 4px;
            margin: 8px 0;
            display: inline-block;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
            margin-left: 10px;
        }}
        .badge-success {{ background: #28a745; color: white; }}
        .badge-danger {{ background: #dc3545; color: white; }}
        .footer {{
            text-align: center;
            padding: 20px;
            background: #f8f9fa;
            color: #6c757d;
            font-size: 0.9em;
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
    </style>
    <script>
        function toggleGroup(id) {{
            const content = document.getElementById('group-' + id);
            const toggle = document.getElementById('toggle-' + id);
            content.classList.toggle('open');
            toggle.classList.toggle('open');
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
            <h1>📊 Data Completeness Report</h1>
            <p>{datetime.now().strftime('%B %d, %Y at %I:%M %p')}</p>
        </div>
        
        <div class="stats">
            <div class="stat-card">
                <div class="stat-value stat-expected">📋 {summary['total_expected']}</div>
                <div class="stat-label">Expected Fields</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-extracted">✓ {summary['extracted']}</div>
                <div class="stat-label">Extracted</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-missing">✗ {summary['missing']}</div>
                <div class="stat-label">Missing</div>
            </div>
            <div class="stat-card">
                <div class="stat-value stat-rate">{extraction_rate:.1f}%</div>
                <div class="stat-label">Extraction Rate</div>
            </div>
        </div>
        
        <div class="content">
            <div class="meta-info">
                <p><strong>📁 Aggregated File:</strong> {Path(self.generated_json_path).name}</p>
                <p><strong>📂 Source Directory:</strong> {self.testdata_folder}</p>
                <p><strong>🔍 Direction:</strong> testData → toolResults (Checking Completeness)</p>
            </div>
            
            <div class="progress-bar">
                <div class="progress-fill" style="width: {extraction_rate}%">{extraction_rate:.1f}%</div>
            </div>
            
            <div class="section">
                <h2 class="section-title">📊 Completeness by Category</h2>
                <div class="category-grid">
'''
        
        # Category cards
        for category, stats in by_cat.items():
            if stats['expected'] > 0:
                rate = (stats['extracted'] / stats['expected'] * 100)
                label = category.replace('_', ' ').title()
                
                # Determine badge class
                if rate >= 95:
                    badge_class = 'rate-excellent'
                elif rate >= 80:
                    badge_class = 'rate-good'
                elif rate >= 60:
                    badge_class = 'rate-fair'
                else:
                    badge_class = 'rate-poor'
                
                # Icon based on category
                icon = '👤' if category == 'personal_info' else ('🆔' if category == 'identification' else ('💼' if category == 'employment' else ('💰' if category == 'assets' else '🏠')))
                
                html += f'''
                    <div class="category-card">
                        <div class="category-header">
                            <span>{icon} {label}</span>
                        </div>
                        <div class="category-stats">
                            <div class="stat-row">
                                <span class="stat-row-label">Expected:</span>
                                <span class="stat-row-value">{stats['expected']}</span>
                            </div>
                            <div class="stat-row">
                                <span class="stat-row-label">Extracted:</span>
                                <span class="stat-row-value" style="color: #28a745;">✓ {stats['extracted']}</span>
                            </div>
                            <div class="stat-row">
                                <span class="stat-row-label">Missing:</span>
                                <span class="stat-row-value" style="color: #dc3545;">✗ {stats['missing']}</span>
                            </div>
                        </div>
                        <div class="rate-badge {badge_class}">
                            {rate:.1f}% Complete
                        </div>
                    </div>
'''
        
        html += '''
                </div>
            </div>
'''
        
        # Missing fields section
        if self.completeness_results['missing_fields']:
            html += '''
            <div class="section">
                <h2 class="section-title">⚠️ Missing Fields</h2>
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup(1)">
                        <div class="group-title">Fields Not Extracted from Source</div>
                        <span class="group-toggle open" id="toggle-1">▼</span>
                    </div>
                    <div class="group-content open" id="group-1">
                        <div class="field-list">
'''
            
            for field in self.completeness_results['missing_fields']:
                html += f'''
                            <div class="field-item">
                                <div class="field-category">
                                    {field['category'].replace('_', ' ').upper()}
                                    <span class="badge badge-danger">MISSING</span>
                                </div>
                                <div class="field-person">👤 {field['person'].title()}</div>
                                <div class="field-detail"><strong>Field:</strong> {field['field']}</div>
                                <div class="field-value">{field['expected_value']}</div>
                            </div>
'''
            
            html += '''
                        </div>
                    </div>
                </div>
            </div>
'''
        
        # Extracted fields section
        if self.completeness_results['extracted_fields']:
            html += '''
            <div class="section">
                <h2 class="section-title">✓ Successfully Extracted Fields</h2>
                <div class="group-section">
                    <div class="group-header" onclick="toggleGroup(2)">
                        <div class="group-title">Fields Found in Aggregated JSON</div>
                        <span class="group-toggle" id="toggle-2">▼</span>
                    </div>
                    <div class="group-content" id="group-2">
                        <div class="field-list">
'''
            
            for field in self.completeness_results['extracted_fields']:
                html += f'''
                            <div class="field-item extracted">
                                <div class="field-category">
                                    {field['category'].replace('_', ' ').upper()}
                                    <span class="badge badge-success">EXTRACTED</span>
                                </div>
                                <div class="field-person">👤 {field['person'].title()}</div>
                                <div class="field-detail"><strong>Field:</strong> {field['field']}</div>
                                <div class="field-value">{field['expected_value']}</div>
                            </div>
'''
            
            html += '''
                        </div>
                    </div>
                </div>
            </div>
'''
        
        html += f'''
        </div>
        
        <div class="footer">
            Generated by Completeness Verification System | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
</body>
</html>
'''
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html)
        
        print(f"📊 HTML report saved to: {output_file}")
        
        return output_file
    
    def run_full_check(self):
        """Run all completeness checks"""
        print("Starting Completeness Verification...")
        print(f"Source Folder: {self.testdata_folder}")
        print(f"Generated JSON: {self.generated_json_path}")
        
        self.check_personal_info()
        self.check_identification()
        self.check_employment()
        self.check_assets()
        self.check_liabilities()
        self.generate_summary()
        
        return self.completeness_results


def main():
    if len(sys.argv) != 3:
        print("Usage: python verify_completeness.py <testdata_folder> <generated_json>")
        print("Example: python verify_completeness.py testData/mortgage_application_Jim_Sue toolResults/jimAndSue.json")
        sys.exit(1)
    
    testdata_folder = sys.argv[1]
    generated_json = sys.argv[2]
    
    verifier = CompletenessVerifier(testdata_folder, generated_json)
    results = verifier.run_full_check()
    
    # Save reports
    output_file = "completeness_report.json"
    verifier.save_report(output_file)
    
    html_file = "completeness_report.html"
    verifier.generate_html_report(html_file)
    
    # Exit with error code if there are missing fields
    if results['summary']['missing'] > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
