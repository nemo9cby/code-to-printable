"""
GitHub Repository Fetcher - Clone or download GitHub repositories.
"""

import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import urlparse

import requests
from git import Repo
from rich.console import Console

console = Console()


class GitHubFetcher:
    """Fetches GitHub repositories either by cloning or downloading as ZIP."""

    # Common patterns to exclude from processing
    EXCLUDE_PATTERNS = [
        r"^\.git(/|$)",
        r"^\.github(/|$)",
        r"^node_modules(/|$)",
        r"^vendor(/|$)",
        r"^\.venv(/|$)",
        r"^venv(/|$)",
        r"^__pycache__(/|$)",
        r"^\.pytest_cache(/|$)",
        r"^\.mypy_cache(/|$)",
        r"^dist(/|$)",
        r"^build(/|$)",
        r"^\.next(/|$)",
        r"^\.nuxt(/|$)",
        r"^target(/|$)",  # Rust/Java build output
        r"^\.idea(/|$)",
        r"^\.vscode(/|$)",
        r"\.pyc$",
        r"\.pyo$",
        r"\.class$",
        r"\.o$",
        r"\.so$",
        r"\.dll$",
        r"\.exe$",
        r"\.min\.js$",
        r"\.min\.css$",
        r"\.map$",
        r"package-lock\.json$",
        r"yarn\.lock$",
        r"pnpm-lock\.yaml$",
        r"Cargo\.lock$",
        r"poetry\.lock$",
        r"\.DS_Store$",
        r"Thumbs\.db$",
    ]

    # Binary file extensions to skip
    BINARY_EXTENSIONS = {
        ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg", ".webp",
        ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
        ".zip", ".tar", ".gz", ".rar", ".7z", ".bz2",
        ".mp3", ".mp4", ".avi", ".mov", ".wav", ".flac",
        ".ttf", ".otf", ".woff", ".woff2", ".eot",
        ".exe", ".dll", ".so", ".dylib", ".bin",
        ".pyc", ".pyo", ".class", ".o", ".obj",
        ".sqlite", ".db", ".sqlite3",
    }

    def __init__(self, max_file_size: int = 100 * 1024):
        """
        Initialize the fetcher.

        Args:
            max_file_size: Maximum file size to include (default 100KB)
        """
        self.max_file_size = max_file_size
        self._temp_dir: Optional[Path] = None

    def parse_github_url(self, url: str) -> Tuple[str, str, Optional[str]]:
        """
        Parse a GitHub URL to extract owner, repo, and optional branch.

        Args:
            url: GitHub repository URL or shorthand (owner/repo)

        Returns:
            Tuple of (owner, repo, branch)

        Raises:
            ValueError: If the URL is invalid
        """
        # Handle shorthand format: owner/repo
        if re.match(r"^[\w.-]+/[\w.-]+$", url):
            parts = url.split("/")
            return parts[0], parts[1], None

        # Handle full GitHub URLs
        parsed = urlparse(url)
        if parsed.netloc not in ("github.com", "www.github.com"):
            raise ValueError(f"Not a valid GitHub URL: {url}")

        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) < 2:
            raise ValueError(f"Invalid GitHub repository URL: {url}")

        owner = path_parts[0]
        repo = path_parts[1].replace(".git", "")

        # Check for branch in URL (e.g., /tree/branch-name)
        branch = None
        if len(path_parts) >= 4 and path_parts[2] == "tree":
            branch = "/".join(path_parts[3:])

        return owner, repo, branch

    def clone_repository(
        self,
        url: str,
        branch: Optional[str] = None,
        depth: int = 1,
    ) -> Path:
        """
        Clone a GitHub repository.

        Args:
            url: GitHub repository URL or shorthand
            branch: Specific branch to clone
            depth: Clone depth (1 for shallow clone)

        Returns:
            Path to the cloned repository
        """
        owner, repo, url_branch = self.parse_github_url(url)
        branch = branch or url_branch

        clone_url = f"https://github.com/{owner}/{repo}.git"

        self._temp_dir = Path(tempfile.mkdtemp(prefix="code-to-printable-"))
        repo_path = self._temp_dir / repo

        console.print(f"[blue]Cloning repository:[/blue] {owner}/{repo}")

        clone_args = {"depth": depth}
        if branch:
            clone_args["branch"] = branch
            console.print(f"[blue]Branch:[/blue] {branch}")

        try:
            Repo.clone_from(clone_url, repo_path, **clone_args)
            console.print(f"[green]Successfully cloned to:[/green] {repo_path}")
            return repo_path
        except Exception as e:
            console.print(f"[red]Failed to clone repository:[/red] {e}")
            raise

    def download_repository(
        self,
        url: str,
        branch: Optional[str] = None,
    ) -> Path:
        """
        Download a GitHub repository as a ZIP file.

        Args:
            url: GitHub repository URL or shorthand
            branch: Specific branch to download

        Returns:
            Path to the extracted repository
        """
        import zipfile

        owner, repo, url_branch = self.parse_github_url(url)
        branch = branch or url_branch or "main"

        zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"

        self._temp_dir = Path(tempfile.mkdtemp(prefix="code-to-printable-"))

        console.print(f"[blue]Downloading repository:[/blue] {owner}/{repo}")
        console.print(f"[blue]Branch:[/blue] {branch}")

        try:
            response = requests.get(zip_url, stream=True, timeout=60)
            response.raise_for_status()
        except requests.exceptions.HTTPError:
            # Try 'master' branch if 'main' fails
            if branch == "main":
                branch = "master"
                zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"
                response = requests.get(zip_url, stream=True, timeout=60)
                response.raise_for_status()
            else:
                raise

        zip_path = self._temp_dir / f"{repo}.zip"
        with open(zip_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        # Extract ZIP
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(self._temp_dir)

        # Find extracted directory
        extracted_dirs = [
            d for d in self._temp_dir.iterdir()
            if d.is_dir() and d.name.startswith(repo)
        ]
        if not extracted_dirs:
            raise ValueError("Could not find extracted repository directory")

        repo_path = extracted_dirs[0]
        console.print(f"[green]Successfully downloaded to:[/green] {repo_path}")
        return repo_path

    def fetch(
        self,
        url: str,
        branch: Optional[str] = None,
        method: str = "clone",
    ) -> Path:
        """
        Fetch a GitHub repository.

        Args:
            url: GitHub repository URL or shorthand
            branch: Specific branch to fetch
            method: 'clone' or 'download'

        Returns:
            Path to the fetched repository
        """
        if method == "download":
            return self.download_repository(url, branch)
        return self.clone_repository(url, branch)

    def should_exclude(self, path: str) -> bool:
        """Check if a path should be excluded based on patterns."""
        for pattern in self.EXCLUDE_PATTERNS:
            if re.search(pattern, path):
                return True
        return False

    def is_binary(self, file_path: Path) -> bool:
        """Check if a file is binary."""
        if file_path.suffix.lower() in self.BINARY_EXTENSIONS:
            return True

        # Check file content for binary data
        try:
            with open(file_path, "rb") as f:
                chunk = f.read(8192)
                if b"\x00" in chunk:
                    return True
        except Exception:
            return True

        return False

    def get_files(self, repo_path: Path) -> list[Tuple[Path, str]]:
        """
        Get all processable files from a repository.

        Args:
            repo_path: Path to the repository

        Returns:
            List of (file_path, relative_path) tuples
        """
        files = []

        for file_path in repo_path.rglob("*"):
            if not file_path.is_file():
                continue

            rel_path = str(file_path.relative_to(repo_path))

            # Skip excluded paths
            if self.should_exclude(rel_path):
                continue

            # Skip binary files
            if self.is_binary(file_path):
                continue

            # Skip files that are too large
            try:
                if file_path.stat().st_size > self.max_file_size:
                    continue
            except OSError:
                continue

            files.append((file_path, rel_path))

        # Sort files by path for consistent ordering
        files.sort(key=lambda x: x[1])

        return files

    def cleanup(self):
        """Remove temporary directory."""
        if self._temp_dir and self._temp_dir.exists():
            shutil.rmtree(self._temp_dir, ignore_errors=True)
            self._temp_dir = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False
