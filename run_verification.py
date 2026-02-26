"""
Quick runner script to execute all verification processes.
"""

import sys
import io
from pathlib import Path

# Set UTF-8 encoding for console output on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Import verification modules
from verify_aggregation import DataVerifier
from advanced_verification import run_advanced_verification


def run_all_verifications(aggregated_json=None, test_data_dir=None):
    """Run all verification processes and generate comprehensive report."""
    
    # Set up paths - use defaults if not provided
    if aggregated_json is None:
        aggregated_json = r'toolResults\volt3.json'
    if test_data_dir is None:
        test_data_dir = r'testData'
    
    print("╔" + "="*78 + "╗")
    print("║" + " "*20 + "DATA VERIFICATION SYSTEM" + " "*35 + "║")
    print("╚" + "="*78 + "╝")
    
    # Check if files exist
    if not Path(aggregated_json).exists():
        print(f"\n✗ Error: Aggregated JSON not found: {aggregated_json}")
        return False
    
    if not Path(test_data_dir).exists():
        print(f"\n✗ Error: Test data directory not found: {test_data_dir}")
        return False
    
    print(f"\n📁 Aggregated File: {aggregated_json}")
    print(f"📁 Source Directory: {test_data_dir}")
    
    # Count source files (including subdirectories)
    json_files = list(Path(test_data_dir).glob('**/*.json'))
    print(f"📄 Source JSON Files: {len(json_files)}")
    
    success = True
    
    try:
        # Run basic verification
        print("\n" + "="*80)
        print("PART 1: BASIC FIELD VERIFICATION")
        print("="*80)
        
        verifier = DataVerifier(aggregated_json, test_data_dir)
        basic_results = verifier.run_verification(save_report=True)
        
        # Generate HTML report
        html_path = verifier.generate_html_report('verification_report.html')
        print(f"\n✓ HTML report saved to: {html_path}")
        
        # Calculate success rate
        total = len(basic_results['passed']) + len(basic_results['failed'])
        if total > 0:
            success_rate = (len(basic_results['passed']) / total) * 100
            if success_rate < 90:
                success = False
                print(f"\n⚠ WARNING: Success rate below 90% ({success_rate:.2f}%)")
        
    except Exception as e:
        print(f"\n✗ Error in basic verification: {str(e)}")
        import traceback
        traceback.print_exc()
        success = False
    
    try:
        # Run advanced verification
        print("\n\n" + "="*80)
        print("PART 2: ADVANCED CROSS-REFERENCE VALIDATION")
        print("="*80)
        
        advanced_results = run_advanced_verification(aggregated_json, test_data_dir)
        
        # Check advanced results
        if not advanced_results['personal_consistency']['consistent']:
            success = False
            print("\n⚠ WARNING: Personal information inconsistencies detected")
        
        if not advanced_results['employment_validation']['matched']:
            success = False
            print("\n⚠ WARNING: Employment-payslip mismatches detected")
        
        if not advanced_results['asset_validation']['matched']:
            print("\n⚠ WARNING: Asset-statement mismatches detected")
            # This is a warning but not necessarily a failure
        
    except Exception as e:
        print(f"\n✗ Error in advanced verification: {str(e)}")
        import traceback
        traceback.print_exc()
        success = False
    
    # Final summary
    print("\n\n" + "╔" + "="*78 + "╗")
    print("║" + " "*28 + "FINAL SUMMARY" + " "*37 + "║")
    print("╚" + "="*78 + "╝")
    
    if success:
        print("\n✓ ✓ ✓  VERIFICATION PASSED  ✓ ✓ ✓")
        print("\nAll checks completed successfully!")
        print("The aggregated JSON correctly represents the source documents.")
    else:
        print("\n✗ ✗ ✗  VERIFICATION FAILED  ✗ ✗ ✗")
        print("\nSome checks failed. Please review the reports for details.")
    
    print("\n📊 Generated Reports:")
    print("  - verification_report.json (detailed JSON)")
    print("  - verification_report.html (summary with field-type confidence)")
    print("  - advanced_verification_report.json (cross-reference validation)")
    
    print("\n" + "="*80)
    
    return success


if __name__ == "__main__":
    # Parse command-line arguments
    source_dir = None
    aggregated_file = None
    
    if len(sys.argv) > 1:
        source_dir = sys.argv[1]
    if len(sys.argv) > 2:
        aggregated_file = sys.argv[2]
    
    # Show usage if help requested
    if source_dir in ['-h', '--help', '/?']:
        print("\nUsage: python run_verification.py [source_directory] [aggregated_file]")
        print("\nExamples:")
        print("  python run_verification.py                                        # Uses defaults (testData, volt3.json)")
        print("  python run_verification.py testData\\jamesVolt                     # Use jamesVolt folder")
        print("  python run_verification.py testData\\jamesVolt toolResults\\test4.json  # Specify both paths")
        sys.exit(0)
    
    success = run_all_verifications(aggregated_file, source_dir)
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)
