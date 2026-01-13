"""
Code Parser - Parse and syntax highlight code files.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name, get_lexer_for_filename, guess_lexer
from pygments.lexers.special import TextLexer
from pygments.token import (
    Comment,
    Error,
    Keyword,
    Name,
    Number,
    Operator,
    Punctuation,
    String,
    Token,
)
from rich.console import Console

console = Console()


@dataclass
class ParsedLine:
    """Represents a parsed line of code with syntax highlighting information."""

    line_number: int
    content: str
    tokens: list[tuple] = field(default_factory=list)


@dataclass
class ParsedFile:
    """Represents a parsed source code file."""

    path: str
    language: str
    lines: list[ParsedLine]
    total_lines: int
    encoding: str = "utf-8"

    @property
    def extension(self) -> str:
        """Get the file extension."""
        return Path(self.path).suffix


# Black and white friendly token styles
# Maps token types to (is_bold, is_italic) for monochrome printing
BW_TOKEN_STYLES = {
    Comment: (False, True),  # Italic for comments
    Comment.Single: (False, True),
    Comment.Multiline: (False, True),
    Comment.Preproc: (True, True),  # Bold italic for preprocessor
    Keyword: (True, False),  # Bold for keywords
    Keyword.Constant: (True, False),
    Keyword.Declaration: (True, False),
    Keyword.Namespace: (True, False),
    Keyword.Pseudo: (True, False),
    Keyword.Reserved: (True, False),
    Keyword.Type: (True, False),
    Name.Builtin: (True, False),  # Bold for builtins
    Name.Class: (True, False),  # Bold for class names
    Name.Decorator: (False, True),  # Italic for decorators
    Name.Exception: (True, False),  # Bold for exceptions
    Name.Function: (True, False),  # Bold for function names
    Name.Namespace: (False, True),  # Italic for namespaces
    String: (False, False),  # Regular for strings
    Number: (False, False),  # Regular for numbers
    Operator: (False, False),  # Regular for operators
    Punctuation: (False, False),  # Regular for punctuation
    Error: (True, False),  # Bold for errors
    Token: (False, False),  # Default
}


class CodeParser:
    """Parses source code files with syntax highlighting support."""

    # Language aliases
    LANGUAGE_ALIASES = {
        ".py": "python",
        ".pyw": "python",
        ".pyx": "cython",
        ".js": "javascript",
        ".jsx": "jsx",
        ".ts": "typescript",
        ".tsx": "tsx",
        ".rb": "ruby",
        ".rs": "rust",
        ".go": "go",
        ".java": "java",
        ".kt": "kotlin",
        ".kts": "kotlin",
        ".scala": "scala",
        ".cs": "csharp",
        ".fs": "fsharp",
        ".cpp": "cpp",
        ".cxx": "cpp",
        ".cc": "cpp",
        ".c": "c",
        ".h": "c",
        ".hpp": "cpp",
        ".hxx": "cpp",
        ".swift": "swift",
        ".m": "objective-c",
        ".mm": "objective-c++",
        ".php": "php",
        ".pl": "perl",
        ".pm": "perl",
        ".lua": "lua",
        ".r": "r",
        ".R": "r",
        ".jl": "julia",
        ".ex": "elixir",
        ".exs": "elixir",
        ".erl": "erlang",
        ".hrl": "erlang",
        ".hs": "haskell",
        ".ml": "ocaml",
        ".mli": "ocaml",
        ".clj": "clojure",
        ".cljs": "clojure",
        ".lisp": "lisp",
        ".el": "lisp",
        ".scm": "scheme",
        ".sh": "bash",
        ".bash": "bash",
        ".zsh": "zsh",
        ".fish": "fish",
        ".ps1": "powershell",
        ".psm1": "powershell",
        ".bat": "batch",
        ".cmd": "batch",
        ".sql": "sql",
        ".html": "html",
        ".htm": "html",
        ".xhtml": "html",
        ".css": "css",
        ".scss": "scss",
        ".sass": "sass",
        ".less": "less",
        ".xml": "xml",
        ".xsl": "xslt",
        ".xslt": "xslt",
        ".json": "json",
        ".yaml": "yaml",
        ".yml": "yaml",
        ".toml": "toml",
        ".ini": "ini",
        ".cfg": "ini",
        ".conf": "nginx",
        ".md": "markdown",
        ".markdown": "markdown",
        ".rst": "rst",
        ".tex": "latex",
        ".vim": "vim",
        ".dockerfile": "docker",
        ".tf": "terraform",
        ".hcl": "hcl",
        ".graphql": "graphql",
        ".gql": "graphql",
        ".proto": "protobuf",
        ".asm": "nasm",
        ".s": "gas",
        ".vue": "vue",
        ".svelte": "svelte",
    }

    # Special filenames
    SPECIAL_FILES = {
        "Dockerfile": "docker",
        "Makefile": "make",
        "GNUmakefile": "make",
        "Gemfile": "ruby",
        "Rakefile": "ruby",
        "Vagrantfile": "ruby",
        "CMakeLists.txt": "cmake",
        ".gitignore": "gitignore",
        ".dockerignore": "gitignore",
        ".editorconfig": "ini",
        "requirements.txt": "text",
        "Pipfile": "toml",
        "Cargo.toml": "toml",
        "go.mod": "gomod",
        "go.sum": "text",
        "package.json": "json",
        "tsconfig.json": "json",
        "composer.json": "json",
        "nginx.conf": "nginx",
        "httpd.conf": "apacheconf",
        ".htaccess": "apacheconf",
    }

    def __init__(self, tab_size: int = 4):
        """
        Initialize the parser.

        Args:
            tab_size: Number of spaces to replace tabs with
        """
        self.tab_size = tab_size

    def detect_language(self, file_path: str) -> str:
        """
        Detect the programming language of a file.

        Args:
            file_path: Path to the file

        Returns:
            Language name
        """
        path = Path(file_path)
        filename = path.name
        extension = path.suffix.lower()

        # Check special filenames first
        if filename in self.SPECIAL_FILES:
            return self.SPECIAL_FILES[filename]

        # Check extension
        if extension in self.LANGUAGE_ALIASES:
            return self.LANGUAGE_ALIASES[extension]

        return "text"

    def get_lexer(self, file_path: str, content: Optional[str] = None):
        """
        Get the appropriate Pygments lexer for a file.

        Args:
            file_path: Path to the file
            content: Optional file content for guessing

        Returns:
            Pygments lexer
        """
        try:
            return get_lexer_for_filename(file_path, stripnl=False)
        except Exception:
            pass

        language = self.detect_language(file_path)
        try:
            return get_lexer_by_name(language, stripnl=False)
        except Exception:
            pass

        if content:
            try:
                return guess_lexer(content)
            except Exception:
                pass

        return TextLexer()

    def get_token_style(self, token_type) -> tuple[bool, bool]:
        """
        Get the style for a token type.

        Args:
            token_type: Pygments token type

        Returns:
            Tuple of (is_bold, is_italic)
        """
        # Walk up the token type hierarchy to find a matching style
        while token_type:
            if token_type in BW_TOKEN_STYLES:
                return BW_TOKEN_STYLES[token_type]
            token_type = token_type.parent
        return (False, False)

    def tokenize_line(self, line: str, lexer) -> list[tuple]:
        """
        Tokenize a single line of code.

        Args:
            line: Line of code
            lexer: Pygments lexer

        Returns:
            List of (token_type, text, is_bold, is_italic) tuples
        """
        tokens = []
        for token_type, text in lexer.get_tokens(line):
            if not text:
                continue
            is_bold, is_italic = self.get_token_style(token_type)
            tokens.append((token_type, text, is_bold, is_italic))
        return tokens

    def parse_content(
        self,
        content: str,
        file_path: str,
        encoding: str = "utf-8",
    ) -> ParsedFile:
        """
        Parse code content with syntax highlighting.

        Args:
            content: Source code content
            file_path: Path to the file (for language detection)
            encoding: File encoding

        Returns:
            ParsedFile object
        """
        # Normalize line endings and expand tabs
        content = content.replace("\r\n", "\n").replace("\r", "\n")
        content = content.expandtabs(self.tab_size)

        lexer = self.get_lexer(file_path, content)
        language = self.detect_language(file_path)

        lines = content.split("\n")
        parsed_lines = []

        # Tokenize entire content
        all_tokens = list(lexer.get_tokens(content))

        current_line = 1
        current_pos = 0
        line_tokens = []

        for token_type, text in all_tokens:
            if not text:
                continue

            is_bold, is_italic = self.get_token_style(token_type)

            # Handle multi-line tokens
            token_lines = text.split("\n")
            for i, token_line in enumerate(token_lines):
                if i > 0:
                    # Save current line and start new one
                    parsed_lines.append(
                        ParsedLine(
                            line_number=current_line,
                            content=lines[current_line - 1] if current_line <= len(lines) else "",
                            tokens=line_tokens.copy(),
                        )
                    )
                    current_line += 1
                    line_tokens = []

                if token_line:
                    line_tokens.append((token_type, token_line, is_bold, is_italic))

        # Add last line
        if current_line <= len(lines):
            parsed_lines.append(
                ParsedLine(
                    line_number=current_line,
                    content=lines[current_line - 1] if current_line <= len(lines) else "",
                    tokens=line_tokens,
                )
            )

        # Add any remaining empty lines
        while len(parsed_lines) < len(lines):
            current_line = len(parsed_lines) + 1
            parsed_lines.append(
                ParsedLine(
                    line_number=current_line,
                    content=lines[current_line - 1] if current_line <= len(lines) else "",
                    tokens=[],
                )
            )

        return ParsedFile(
            path=file_path,
            language=language,
            lines=parsed_lines,
            total_lines=len(lines),
            encoding=encoding,
        )

    def parse_file(self, file_path: Path) -> Optional[ParsedFile]:
        """
        Parse a source code file.

        Args:
            file_path: Path to the file

        Returns:
            ParsedFile object or None if parsing fails
        """
        encodings = ["utf-8", "latin-1", "cp1252", "iso-8859-1"]

        for encoding in encodings:
            try:
                content = file_path.read_text(encoding=encoding)
                return self.parse_content(content, str(file_path), encoding)
            except UnicodeDecodeError:
                continue
            except Exception as e:
                console.print(f"[yellow]Warning: Failed to parse {file_path}: {e}[/yellow]")
                return None

        console.print(f"[yellow]Warning: Could not decode {file_path}[/yellow]")
        return None
