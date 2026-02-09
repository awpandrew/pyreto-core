#!/bin/bash
# Pyreto Release Script - Fixed Version
# This script builds and publishes pyreto to PyPI

set -e

VERSION=$(grep -E '^version\s*=' pyproject.toml | head -1 | sed 's/.*=\s*"\([^"]*\)".*/\1/')
echo "=========================================="
echo "Pyreto Release Script (detected version: $VERSION)"
echo "=========================================="

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if we're in the right directory
if [ ! -f "pyproject.toml" ]; then
    echo -e "${RED}Error: pyproject.toml not found. Are you in the pyreto root directory?${NC}"
    exit 1
fi

# Detect virtual environment
VENV_PYTHON=".venv/bin/python"
VENV_PIP=".venv/bin/pip"

if [ ! -f "$VENV_PYTHON" ]; then
    echo -e "${RED}Error: Virtual environment not found at .venv/${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Virtual environment detected${NC}"

# Check for PyPI API token
# Priority: 1) Command line argument, 2) Environment variable
PYPI_TOKEN="${1:-$PYPI_PYRETO_API}"

if [ -n "$PYPI_TOKEN" ]; then
    echo -e "${GREEN}✓ PyPI API token found${NC}"
    # Validate token format (should start with 'pypi-')
    if [[ ! "$PYPI_TOKEN" =~ ^pypi- ]]; then
        echo -e "${YELLOW}⚠ Warning: Token doesn't start with 'pypi-' prefix${NC}"
        echo -e "${YELLOW}  PyPI API tokens typically start with 'pypi-'${NC}"
    fi
    export TWINE_USERNAME="__token__"
    export TWINE_PASSWORD="$PYPI_TOKEN"
else
    echo -e "${RED}⚠ No PyPI API token found!${NC}"
    echo -e "${YELLOW}Please provide the token in one of these ways:${NC}"
    echo -e "${YELLOW}  1. Export PYPI_PYRETO_API environment variable${NC}"
    echo -e "${YELLOW}  2. Pass token as argument: ./release_fixed.sh <token>${NC}"
    echo ""
    echo -e "${YELLOW}To get your token:${NC}"
    echo -e "${YELLOW}  1. Go to https://pypi.org/manage/account/${NC}"
    echo -e "${YELLOW}  2. Create an API token with 'pyreto' project scope${NC}"
    exit 1
fi

# Install build dependencies
echo -e "${YELLOW}Installing build dependencies...${NC}"
$VENV_PIP install --upgrade build twine setuptools wheel -q

# Clean previous builds
echo -e "${YELLOW}Cleaning previous builds...${NC}"
rm -rf dist/ build/ *.egg-info/

# Build the package
echo -e "${YELLOW}Building package...${NC}"
$VENV_PYTHON -m build

echo -e "${GREEN}✓ Build completed${NC}"
ls -lh dist/

# Verify the package
echo -e "${YELLOW}Verifying package...${NC}"
WHEEL_FILE=$(ls dist/pyreto-*.whl | head -1)
if [ -z "$WHEEL_FILE" ]; then
    echo -e "${RED}Error: No wheel file found in dist/${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Found wheel: $WHEEL_FILE${NC}"

# Check with twine
echo -e "${YELLOW}Checking package with twine...${NC}"
twine check dist/*

# Upload options
echo ""
echo -e "${YELLOW}Where would you like to upload?${NC}"
echo "  1) Test PyPI (test.pypi.org) - for testing"
echo "  2) Production PyPI (pypi.org) - for official release"
echo "  3) Skip upload"
read -p "Enter choice [1-3]: " choice

case $choice in
    1)
        echo -e "${YELLOW}Uploading to Test PyPI...${NC}"
        # For TestPyPI, need different token or credentials
        if [ -n "$TESTPYPI_API_TOKEN" ]; then
            export TWINE_PASSWORD="$TESTPYPI_API_TOKEN"
        fi
        twine upload --repository testpypi dist/*
        echo -e "${GREEN}✓ Uploaded to Test PyPI${NC}"
        echo -e "${YELLOW}Verify at: https://test.pypi.org/project/pyreto/${NC}"
        ;;
    2)
        echo -e "${YELLOW}Uploading to Production PyPI...${NC}"
        echo -e "${RED}WARNING: This will make version $VERSION public!${NC}"
        read -p "Are you sure? (yes/no): " confirm
        if [ "$confirm" = "yes" ]; then
            # Re-export to ensure token is set
            export TWINE_USERNAME="__token__"
            export TWINE_PASSWORD="$PYPI_TOKEN"
            twine upload dist/* --verbose
            echo -e "${GREEN}✓ Uploaded to Production PyPI${NC}"
            echo -e "${YELLOW}Verify at: https://pypi.org/project/pyreto/${NC}"
        else
            echo -e "${YELLOW}Upload cancelled${NC}"
        fi
        ;;
    3)
        echo -e "${YELLOW}Upload skipped${NC}"
        echo -e "${YELLOW}Build artifacts saved in dist/ for manual upload${NC}"
        ;;
    *)
        echo -e "${RED}Invalid choice${NC}"
        exit 1
        ;;
esac

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Release script finished${NC}"
echo -e "${GREEN}========================================${NC}"
