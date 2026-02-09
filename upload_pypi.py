#!/usr/bin/env python3
"""
PyPI Upload Helper Script

This script helps upload pyreto to PyPI with proper error handling.

Usage:
    export PYPI_PYRETO_API="pypi-..."
    python upload_pypi.py [test|prod]
"""

import os
import sys
import subprocess
from pathlib import Path


def get_pypi_token():
    """Get PyPI token from environment or prompt."""
    token = os.environ.get('PYPI_PYRETO_API', '')
    
    if not token:
        print("⚠ PYPI_PYRETO_API environment variable not set")
        print("\nTo get your API token:")
        print("  1. Go to https://pypi.org/manage/account/")
        print("  2. Create an API token with 'pyreto' project scope")
        print("")
        token = input("Enter PyPI API token (or press Ctrl+C to cancel): ").strip()
    
    return token


def validate_token(token):
    """Validate the PyPI token format."""
    if not token:
        print("❌ Error: Empty token provided")
        return False
    
    if len(token) < 20:
        print(f"❌ Error: Token seems too short ({len(token)} chars)")
        print("   PyPI API tokens are typically 200+ characters")
        return False
    
    if not token.startswith('pypi-'):
        print(f"⚠ Warning: Token doesn't start with 'pypi-' prefix")
        print(f"   Token starts with: {token[:20]}...")
        response = input("Continue anyway? (yes/no): ")
        if response.lower() != 'yes':
            return False
    
    return True


def build_package():
    """Build the package."""
    print("📦 Building package...")
    
    # Clean previous builds
    for path in ['dist', 'build']:
        p = Path(path)
        if p.exists():
            import shutil
            shutil.rmtree(p)
    
    # Build
    result = subprocess.run([sys.executable, '-m', 'build'], 
                          capture_output=True, text=True)
    
    if result.returncode != 0:
        print("❌ Build failed:")
        print(result.stderr)
        return False
    
    print("✓ Build successful")
    
    # Show built files
    dist_dir = Path('dist')
    files = list(dist_dir.glob('*'))
    print(f"\nBuilt files:")
    for f in files:
        size = f.stat().st_size / 1024
        print(f"  - {f.name} ({size:.1f} KB)")
    
    return True


def check_with_twine():
    """Check the package with twine."""
    print("\n🔍 Checking package with twine...")
    result = subprocess.run([sys.executable, '-m', 'twine', 'check', 'dist/*'],
                          capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    return result.returncode == 0


def upload_to_pypi(repository='pypi', token=None):
    """Upload to PyPI."""
    if repository == 'test':
        repo_arg = '--repository'
        repo_name = 'testpypi'
        url = 'https://test.pypi.org/legacy/'
    else:
        repo_arg = '--repository'
        repo_name = 'pypi'
        url = 'https://upload.pypi.org/legacy/'
    
    print(f"\n🚀 Uploading to {repository}...")
    print(f"   URL: {url}")
    
    env = os.environ.copy()
    env['TWINE_USERNAME'] = '__token__'
    env['TWINE_PASSWORD'] = token
    
    cmd = [sys.executable, '-m', 'twine', 'upload', 
           repo_arg, repo_name, 'dist/*', '--verbose']
    
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    if result.returncode == 0:
        print(f"\n✅ Upload successful!")
        if repository == 'test':
            print(f"   Verify at: https://test.pypi.org/project/pyreto/")
        else:
            print(f"   Verify at: https://pypi.org/project/pyreto/")
        return True
    else:
        print(f"\n❌ Upload failed with code {result.returncode}")
        
        # Provide troubleshooting hints
        if "403 Forbidden" in result.stderr:
            print("\n🔧 Troubleshooting 403 Forbidden:")
            print("   1. Check that your API token is correct and not expired")
            print("   2. Ensure the token has 'pyreto' project scope")
            print("   3. Make sure you're using the right token (TestPyPI vs Production)")
            print("   4. Try regenerating the token at https://pypi.org/manage/account/")
        
        return False


def main():
    # Parse arguments
    target = sys.argv[1] if len(sys.argv) > 1 else None
    
    # Get token
    token = get_pypi_token()
    
    if not validate_token(token):
        sys.exit(1)
    
    print(f"✓ Token validated ({len(token)} characters)")
    
    # Build
    if not build_package():
        sys.exit(1)
    
    # Check
    if not check_with_twine():
        response = input("\nTwine check found issues. Continue anyway? (yes/no): ")
        if response.lower() != 'yes':
            sys.exit(1)
    
    # Determine target
    if target is None:
        print("\nSelect upload target:")
        print("  1) Test PyPI (test.pypi.org)")
        print("  2) Production PyPI (pypi.org)")
        print("  3) Cancel")
        choice = input("Enter choice [1-3]: ").strip()
        
        if choice == '1':
            target = 'test'
        elif choice == '2':
            target = 'prod'
        else:
            print("Cancelled")
            sys.exit(0)
    
    # Confirm for production
    if target == 'prod':
        print("\n⚠ WARNING: You are about to upload to PRODUCTION PyPI!")
        print("   This action cannot be undone.")
        confirm = input("Type 'upload' to confirm: ").strip()
        if confirm != 'upload':
            print("Cancelled")
            sys.exit(0)
    
    # Upload
    success = upload_to_pypi(target, token)
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
