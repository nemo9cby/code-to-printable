"""
CLI Interface - Command-line interface for code-to-printable.
"""

import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from . import __version__
from .fetcher import GitHubFetcher
from .parser import CodeParser
from .pdf_generator import PDFGenerator, PDFSettings

console = Console()


def print_banner():
    """Print the application banner."""
    banner = """
╔═══════════════════════════════════════════════════════════╗
║           Code to Printable v{version}                      ║
║     Convert GitHub projects to printable PDF documents    ║
╚═══════════════════════════════════════════════════════════╝
""".format(version=__version__.ljust(7))
    console.print(banner, style="blue")


@click.command()
@click.argument("source")
@click.option(
    "-o", "--output",
    type=click.Path(dir_okay=False, writable=True),
    help="Output PDF file path (default: <repo-name>.pdf)",
)
@click.option(
    "-b", "--branch",
    default=None,
    help="Git branch to use (default: main/master)",
)
@click.option(
    "--paper",
    type=click.Choice(["a4", "letter"], case_sensitive=False),
    default="a4",
    help="Paper size (default: a4)",
)
@click.option(
    "--font-size",
    type=float,
    default=8.0,
    help="Font size for code (default: 8.0)",
)
@click.option(
    "--no-line-numbers",
    is_flag=True,
    help="Hide line numbers",
)
@click.option(
    "--no-toc",
    is_flag=True,
    help="Don't include table of contents",
)
@click.option(
    "--no-header",
    is_flag=True,
    help="Don't include page headers",
)
@click.option(
    "--no-footer",
    is_flag=True,
    help="Don't include page footers",
)
@click.option(
    "--max-file-size",
    type=int,
    default=100,
    help="Maximum file size to include in KB (default: 100)",
)
@click.option(
    "--include",
    multiple=True,
    help="File patterns to include (e.g., '*.py', 'src/**/*.js')",
)
@click.option(
    "--exclude",
    multiple=True,
    help="Additional file patterns to exclude",
)
@click.option(
    "--local",
    is_flag=True,
    help="Treat SOURCE as a local directory path instead of GitHub URL",
)
@click.option(
    "--method",
    type=click.Choice(["clone", "download"]),
    default="clone",
    help="Method to fetch repository (default: clone)",
)
@click.option(
    "-v", "--verbose",
    is_flag=True,
    help="Enable verbose output",
)
@click.version_option(version=__version__)
def main(
    source: str,
    output: Optional[str],
    branch: Optional[str],
    paper: str,
    font_size: float,
    no_line_numbers: bool,
    no_toc: bool,
    no_header: bool,
    no_footer: bool,
    max_file_size: int,
    include: tuple,
    exclude: tuple,
    local: bool,
    method: str,
    verbose: bool,
):
    """
    Convert a GitHub repository or local directory to a printable PDF.

    SOURCE can be:

    \b
      - GitHub URL: https://github.com/owner/repo
      - Shorthand:  owner/repo
      - Local path: /path/to/project (with --local flag)

    Examples:

    \b
      # Convert a GitHub repository to PDF
      code-to-printable https://github.com/python/cpython

    \b
      # Convert with specific branch and output file
      code-to-printable owner/repo -b develop -o my-project.pdf

    \b
      # Convert a local directory
      code-to-printable /path/to/project --local

    \b
      # Use Letter paper with larger font
      code-to-printable owner/repo --paper letter --font-size 10
    """
    print_banner()

    # Configure settings
    settings = PDFSettings(
        paper_size=paper,
        font_size=font_size,
        show_line_numbers=not no_line_numbers,
        include_toc=not no_toc,
        include_header=not no_header,
        include_footer=not no_footer,
    )

    # Determine repository path
    repo_path: Path
    repo_name: str
    repo_url: str = ""

    if local:
        # Local directory
        repo_path = Path(source).resolve()
        if not repo_path.exists():
            console.print(f"[red]Error:[/red] Directory not found: {source}")
            sys.exit(1)
        if not repo_path.is_dir():
            console.print(f"[red]Error:[/red] Not a directory: {source}")
            sys.exit(1)
        repo_name = repo_path.name
        console.print(f"[blue]Processing local directory:[/blue] {repo_path}")
        fetcher = None
    else:
        # GitHub repository
        fetcher = GitHubFetcher(max_file_size=max_file_size * 1024)
        try:
            owner, repo, url_branch = fetcher.parse_github_url(source)
            repo_name = repo
            repo_url = f"https://github.com/{owner}/{repo}"
            branch = branch or url_branch
        except ValueError as e:
            console.print(f"[red]Error:[/red] {e}")
            sys.exit(1)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Fetching repository...", total=None)
            try:
                repo_path = fetcher.fetch(source, branch=branch, method=method)
            except Exception as e:
                console.print(f"[red]Error fetching repository:[/red] {e}")
                sys.exit(1)

    # Determine output path
    if output:
        output_path = Path(output).resolve()
    else:
        output_path = Path.cwd() / f"{repo_name}.pdf"

    # Process files
    console.print("\n[blue]Scanning files...[/blue]")

    if local:
        temp_fetcher = GitHubFetcher(max_file_size=max_file_size * 1024)
        files = temp_fetcher.get_files(repo_path)
    else:
        files = fetcher.get_files(repo_path)

    # Apply include/exclude patterns
    if include:
        import fnmatch
        filtered_files = []
        for file_path, rel_path in files:
            for pattern in include:
                if fnmatch.fnmatch(rel_path, pattern):
                    filtered_files.append((file_path, rel_path))
                    break
        files = filtered_files

    if exclude:
        import fnmatch
        filtered_files = []
        for file_path, rel_path in files:
            excluded = False
            for pattern in exclude:
                if fnmatch.fnmatch(rel_path, pattern):
                    excluded = True
                    break
            if not excluded:
                filtered_files.append((file_path, rel_path))
        files = filtered_files

    if not files:
        console.print("[yellow]Warning:[/yellow] No files found to process")
        if fetcher:
            fetcher.cleanup()
        sys.exit(0)

    console.print(f"[green]Found {len(files)} files to process[/green]")

    # Parse files
    console.print("\n[blue]Parsing files...[/blue]")
    parser = CodeParser()
    parsed_files = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Parsing...", total=len(files))
        for file_path, rel_path in files:
            if verbose:
                console.print(f"  Parsing: {rel_path}")
            parsed = parser.parse_file(file_path)
            if parsed:
                # Update path to relative path
                parsed.path = rel_path
                parsed_files.append(parsed)
            progress.update(task, advance=1)

    if not parsed_files:
        console.print("[yellow]Warning:[/yellow] No files could be parsed")
        if fetcher:
            fetcher.cleanup()
        sys.exit(0)

    console.print(f"[green]Successfully parsed {len(parsed_files)} files[/green]")

    # Generate PDF
    console.print("\n[blue]Generating PDF...[/blue]")
    generator = PDFGenerator(settings)

    try:
        generator.generate(
            parsed_files,
            output_path,
            repo_name=repo_name,
            repo_url=repo_url,
        )
    except Exception as e:
        console.print(f"[red]Error generating PDF:[/red] {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        if fetcher:
            fetcher.cleanup()
        sys.exit(1)

    # Cleanup
    if fetcher:
        fetcher.cleanup()

    # Summary
    console.print("\n" + "=" * 60)
    console.print("[green bold]PDF generated successfully![/green bold]")
    console.print(f"[blue]Output:[/blue] {output_path}")
    console.print(f"[blue]Files:[/blue] {len(parsed_files)}")
    total_lines = sum(f.total_lines for f in parsed_files)
    console.print(f"[blue]Total lines:[/blue] {total_lines:,}")
    console.print("=" * 60)


if __name__ == "__main__":
    main()
