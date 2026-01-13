# Code to Printable

Convert GitHub projects to beautifully formatted PDF documents, optimized for printing on A4 or Letter paper.

## Features

- **GitHub Integration**: Fetch repositories directly from GitHub using URL or shorthand notation
- **Local Directory Support**: Process local project directories
- **Syntax Highlighting**: Black-and-white friendly highlighting using bold/italic styles
- **Line Numbers**: Optional line numbers for easy reference
- **Table of Contents**: Auto-generated TOC for multi-file documents
- **Paper Size Options**: Support for both A4 and Letter paper sizes
- **Customizable**: Font size, margins, headers, footers, and more
- **Smart Filtering**: Automatically excludes binary files, node_modules, build artifacts, etc.

## Installation

```bash
# Clone the repository
git clone https://github.com/nemo9cby/code-to-printable.git
cd code-to-printable

# Install dependencies
pip install -r requirements.txt

# Install the package
pip install -e .
```

## Usage

### Basic Usage

```bash
# Convert a GitHub repository
code-to-printable https://github.com/owner/repo

# Using shorthand notation
code-to-printable owner/repo

# Convert a local directory
code-to-printable /path/to/project --local
```

### Command-Line Options

```
Usage: code-to-printable [OPTIONS] SOURCE

Options:
  -o, --output PATH        Output PDF file path (default: <repo-name>.pdf)
  -b, --branch TEXT        Git branch to use (default: main/master)
  --paper [a4|letter]      Paper size (default: a4)
  --font-size FLOAT        Font size for code (default: 8.0)
  --no-line-numbers        Hide line numbers
  --no-toc                 Don't include table of contents
  --no-header              Don't include page headers
  --no-footer              Don't include page footers
  --max-file-size INTEGER  Maximum file size to include in KB (default: 100)
  --include TEXT           File patterns to include (e.g., '*.py')
  --exclude TEXT           Additional file patterns to exclude
  --local                  Treat SOURCE as a local directory path
  --method [clone|download] Method to fetch repository (default: clone)
  -v, --verbose            Enable verbose output
  --version                Show the version and exit
  --help                   Show this message and exit
```

### Examples

```bash
# Convert with specific output file
code-to-printable owner/repo -o my-project.pdf

# Use a specific branch
code-to-printable owner/repo -b develop

# Use Letter paper with larger font
code-to-printable owner/repo --paper letter --font-size 10

# Only include Python files
code-to-printable owner/repo --include "*.py"

# Exclude test files
code-to-printable owner/repo --exclude "test_*.py" --exclude "*_test.py"

# Minimal output (no TOC, no line numbers)
code-to-printable owner/repo --no-toc --no-line-numbers
```

## Output Features

### Black & White Optimized

The generated PDFs are optimized for black-and-white printing:

- **Keywords**: Bold text
- **Comments**: Italic text
- **Function/Class names**: Bold text
- **Decorators**: Italic text
- **Regular code**: Normal text

### Page Layout

- **Header**: Repository name and generation date
- **Footer**: Page numbers
- **Line numbers**: Right-aligned, subtle gray color
- **Alternating row backgrounds**: Subtle shading for better readability

### Smart File Filtering

Automatically excludes:
- Binary files (images, executables, etc.)
- Package lock files
- Build artifacts
- IDE configuration files
- Version control directories
- Virtual environments

## Development

```bash
# Install development dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black src/

# Lint code
ruff check src/
```

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
