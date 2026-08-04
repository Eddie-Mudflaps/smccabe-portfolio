#!/bin/bash
# ============================================================
# Install media processing pipeline dependencies
# Run once on your local machine (not the VPS)
# ============================================================

echo "Installing media pipeline dependencies..."

# Python packages
pip install Pillow piexif rich click --break-system-packages 2>/dev/null \
    || pip install Pillow piexif rich click

# ExifTool — handles metadata for ALL file formats including WebP, RAW, video
if [[ "$OSTYPE" == "darwin"* ]]; then
    # macOS
    if command -v brew &>/dev/null; then
        brew install exiftool
    else
        echo "Install Homebrew first: https://brew.sh, then run: brew install exiftool"
    fi
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    # Linux
    sudo apt install -y libimage-exiftool-perl 2>/dev/null \
        || sudo yum install -y perl-Image-ExifTool 2>/dev/null \
        || echo "Install exiftool manually: https://exiftool.org"
else
    # Windows — install manually
    echo "Windows: Download ExifTool from https://exiftool.org and add to PATH"
fi

echo ""
echo "Done. Test with:"
echo "  python3 process.py --help"
echo "  python3 process.py my-image.jpg --dry-run"
