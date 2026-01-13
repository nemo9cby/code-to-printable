"""
PDF Generator - Generate beautifully formatted PDF documents for printing.
"""

import datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from rich.console import Console

from .parser import ParsedFile, ParsedLine

console = Console()


@dataclass
class PDFSettings:
    """Settings for PDF generation."""

    paper_size: str = "a4"  # 'a4' or 'letter'
    font_size: float = 8.0  # Main code font size
    line_spacing: float = 1.2  # Line height multiplier
    margin_top: float = 2.0  # cm
    margin_bottom: float = 2.0  # cm
    margin_left: float = 1.5  # cm
    margin_right: float = 1.5  # cm
    show_line_numbers: bool = True
    line_number_width: float = 1.0  # cm
    include_toc: bool = True
    include_header: bool = True
    include_footer: bool = True
    header_text: str = ""
    two_column: bool = False
    syntax_highlighting: bool = True

    @property
    def page_size(self):
        """Get the page size tuple."""
        if self.paper_size.lower() == "letter":
            return LETTER
        return A4

    @property
    def page_width(self) -> float:
        """Get page width in points."""
        return self.page_size[0]

    @property
    def page_height(self) -> float:
        """Get page height in points."""
        return self.page_size[1]

    @property
    def content_width(self) -> float:
        """Get content area width in points."""
        return self.page_width - (self.margin_left + self.margin_right) * cm

    @property
    def content_height(self) -> float:
        """Get content area height in points."""
        header_space = 0.8 * cm if self.include_header else 0
        footer_space = 0.8 * cm if self.include_footer else 0
        return (
            self.page_height
            - (self.margin_top + self.margin_bottom) * cm
            - header_space
            - footer_space
        )


class PDFGenerator:
    """Generates PDF documents from parsed source code files."""

    # Monospace fonts to try (in order of preference)
    MONO_FONTS = [
        ("DejaVuSansMono", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        ("DejaVuSansMono-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        ("DejaVuSansMono-Oblique", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Oblique.ttf"),
        ("DejaVuSansMono-BoldOblique", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-BoldOblique.ttf"),
        ("LiberationMono", "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"),
        ("LiberationMono-Bold", "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"),
        ("LiberationMono-Italic", "/usr/share/fonts/truetype/liberation/LiberationMono-Italic.ttf"),
    ]

    def __init__(self, settings: Optional[PDFSettings] = None):
        """
        Initialize the PDF generator.

        Args:
            settings: PDF generation settings
        """
        self.settings = settings or PDFSettings()
        self._register_fonts()
        self._setup_styles()

    def _register_fonts(self):
        """Register available monospace fonts."""
        self.mono_font = "Courier"
        self.mono_bold = "Courier-Bold"
        self.mono_italic = "Courier-Oblique"
        self.mono_bold_italic = "Courier-BoldOblique"

        for font_name, font_path in self.MONO_FONTS:
            try:
                if Path(font_path).exists():
                    pdfmetrics.registerFont(TTFont(font_name, font_path))
                    if "Bold" not in font_name and "Oblique" not in font_name and "Italic" not in font_name:
                        self.mono_font = font_name
                    elif "BoldOblique" in font_name or "BoldItalic" in font_name:
                        self.mono_bold_italic = font_name
                    elif "Bold" in font_name:
                        self.mono_bold = font_name
                    elif "Oblique" in font_name or "Italic" in font_name:
                        self.mono_italic = font_name
            except Exception:
                pass

    def _setup_styles(self):
        """Set up paragraph styles."""
        self.styles = getSampleStyleSheet()

        # Title style
        self.styles.add(
            ParagraphStyle(
                "CodeTitle",
                parent=self.styles["Heading1"],
                fontSize=18,
                spaceAfter=12,
                alignment=TA_CENTER,
                textColor=colors.black,
            )
        )

        # Subtitle style
        self.styles.add(
            ParagraphStyle(
                "CodeSubtitle",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=20,
                alignment=TA_CENTER,
                textColor=colors.gray,
            )
        )

        # File header style
        self.styles.add(
            ParagraphStyle(
                "FileHeader",
                parent=self.styles["Heading2"],
                fontSize=11,
                spaceBefore=12,
                spaceAfter=6,
                textColor=colors.black,
                backColor=colors.Color(0.95, 0.95, 0.95),
                borderPadding=4,
                leftIndent=4,
                rightIndent=4,
            )
        )

        # Code style
        self.styles.add(
            ParagraphStyle(
                "Code",
                parent=self.styles["Normal"],
                fontName=self.mono_font,
                fontSize=self.settings.font_size,
                leading=self.settings.font_size * self.settings.line_spacing,
                textColor=colors.black,
                leftIndent=0,
                rightIndent=0,
                spaceBefore=0,
                spaceAfter=0,
            )
        )

        # Line number style
        self.styles.add(
            ParagraphStyle(
                "LineNumber",
                parent=self.styles["Normal"],
                fontName=self.mono_font,
                fontSize=self.settings.font_size * 0.85,
                leading=self.settings.font_size * self.settings.line_spacing,
                textColor=colors.Color(0.5, 0.5, 0.5),
                alignment=TA_RIGHT,
            )
        )

        # TOC entry style
        self.styles.add(
            ParagraphStyle(
                "TOCEntry",
                parent=self.styles["Normal"],
                fontSize=9,
                leftIndent=10,
                spaceBefore=2,
                spaceAfter=2,
            )
        )

    def _escape_xml(self, text: str) -> str:
        """Escape special XML characters."""
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&apos;")
        )

    def _format_line(self, line: ParsedLine) -> str:
        """
        Format a parsed line as ReportLab-compatible markup.

        Args:
            line: ParsedLine object

        Returns:
            Formatted string with markup
        """
        if not line.tokens:
            return self._escape_xml(line.content) or " "

        parts = []
        for token_type, text, is_bold, is_italic in line.tokens:
            escaped = self._escape_xml(text)
            if not escaped.strip() and not escaped:
                continue

            if is_bold and is_italic:
                font = self.mono_bold_italic
            elif is_bold:
                font = self.mono_bold
            elif is_italic:
                font = self.mono_italic
            else:
                font = self.mono_font

            if font != self.mono_font:
                parts.append(f'<font name="{font}">{escaped}</font>')
            else:
                parts.append(escaped)

        result = "".join(parts)
        return result if result.strip() else " "

    def _create_code_table(
        self,
        parsed_file: ParsedFile,
        max_width: float,
    ) -> Table:
        """
        Create a table for code display with line numbers.

        Args:
            parsed_file: ParsedFile object
            max_width: Maximum width for the table

        Returns:
            Table object
        """
        data = []
        line_num_width = self.settings.line_number_width * cm
        code_width = max_width - line_num_width - 8  # 8 for padding

        for line in parsed_file.lines:
            if self.settings.show_line_numbers:
                line_num = Paragraph(
                    str(line.line_number),
                    self.styles["LineNumber"],
                )
            else:
                line_num = ""

            formatted = self._format_line(line)
            code = Paragraph(formatted, self.styles["Code"])

            if self.settings.show_line_numbers:
                data.append([line_num, code])
            else:
                data.append([code])

        if not data:
            data = [["(empty file)"]]

        if self.settings.show_line_numbers:
            col_widths = [line_num_width, code_width]
        else:
            col_widths = [max_width - 8]

        table = Table(data, colWidths=col_widths, repeatRows=0)

        # Table styling
        style_commands = [
            ("ALIGN", (0, 0), (0, -1), "RIGHT"),
            ("ALIGN", (1, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTNAME", (0, 0), (-1, -1), self.mono_font),
            ("FONTSIZE", (0, 0), (-1, -1), self.settings.font_size),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]

        # Add subtle alternating row backgrounds for better readability
        for i in range(len(data)):
            if i % 2 == 0:
                style_commands.append(
                    ("BACKGROUND", (0, i), (-1, i), colors.Color(0.98, 0.98, 0.98))
                )

        # Add separator between line numbers and code
        if self.settings.show_line_numbers:
            style_commands.append(
                ("LINEAFTER", (0, 0), (0, -1), 0.5, colors.Color(0.85, 0.85, 0.85))
            )

        table.setStyle(TableStyle(style_commands))
        return table

    def _add_header_footer(
        self,
        canvas_obj: canvas.Canvas,
        doc: BaseDocTemplate,
        repo_name: str,
    ):
        """Add header and footer to pages."""
        canvas_obj.saveState()

        page_width = self.settings.page_width
        page_height = self.settings.page_height

        # Header
        if self.settings.include_header:
            header_y = page_height - self.settings.margin_top * cm + 0.3 * cm
            canvas_obj.setFont("Helvetica", 8)
            canvas_obj.setFillColor(colors.gray)

            # Left: repo name
            header_text = self.settings.header_text or repo_name
            canvas_obj.drawString(
                self.settings.margin_left * cm,
                header_y,
                header_text,
            )

            # Right: date
            date_str = datetime.date.today().strftime("%Y-%m-%d")
            canvas_obj.drawRightString(
                page_width - self.settings.margin_right * cm,
                header_y,
                date_str,
            )

            # Header line
            canvas_obj.setStrokeColor(colors.Color(0.85, 0.85, 0.85))
            canvas_obj.setLineWidth(0.5)
            canvas_obj.line(
                self.settings.margin_left * cm,
                header_y - 0.15 * cm,
                page_width - self.settings.margin_right * cm,
                header_y - 0.15 * cm,
            )

        # Footer
        if self.settings.include_footer:
            footer_y = self.settings.margin_bottom * cm - 0.3 * cm
            canvas_obj.setFont("Helvetica", 8)
            canvas_obj.setFillColor(colors.gray)

            # Center: page number
            page_num = f"Page {doc.page}"
            canvas_obj.drawCentredString(
                page_width / 2,
                footer_y,
                page_num,
            )

            # Footer line
            canvas_obj.setStrokeColor(colors.Color(0.85, 0.85, 0.85))
            canvas_obj.setLineWidth(0.5)
            canvas_obj.line(
                self.settings.margin_left * cm,
                footer_y + 0.3 * cm,
                page_width - self.settings.margin_right * cm,
                footer_y + 0.3 * cm,
            )

        canvas_obj.restoreState()

    def generate(
        self,
        parsed_files: list[ParsedFile],
        output_path: Path,
        repo_name: str = "Repository",
        repo_url: str = "",
    ):
        """
        Generate a PDF document from parsed files.

        Args:
            parsed_files: List of ParsedFile objects
            output_path: Output PDF file path
            repo_name: Repository name for the title
            repo_url: Repository URL for the subtitle
        """
        console.print(f"[blue]Generating PDF:[/blue] {output_path}")

        # Calculate frame dimensions
        header_space = 0.8 * cm if self.settings.include_header else 0
        footer_space = 0.8 * cm if self.settings.include_footer else 0

        frame_x = self.settings.margin_left * cm
        frame_y = self.settings.margin_bottom * cm + footer_space
        frame_width = self.settings.content_width
        frame_height = (
            self.settings.page_height
            - self.settings.margin_top * cm
            - self.settings.margin_bottom * cm
            - header_space
            - footer_space
        )

        frame = Frame(
            frame_x,
            frame_y,
            frame_width,
            frame_height,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )

        def add_header_footer(canvas_obj, doc):
            self._add_header_footer(canvas_obj, doc, repo_name)

        template = PageTemplate(
            id="main",
            frames=[frame],
            onPage=add_header_footer,
        )

        doc = BaseDocTemplate(
            str(output_path),
            pagesize=self.settings.page_size,
            leftMargin=0,
            rightMargin=0,
            topMargin=0,
            bottomMargin=0,
        )
        doc.addPageTemplates([template])

        # Build content
        story = []

        # Title page
        story.append(Spacer(1, 2 * cm))
        story.append(Paragraph(self._escape_xml(repo_name), self.styles["CodeTitle"]))

        if repo_url:
            story.append(
                Paragraph(self._escape_xml(repo_url), self.styles["CodeSubtitle"])
            )

        story.append(Spacer(1, 0.5 * cm))

        # File count and stats
        total_lines = sum(f.total_lines for f in parsed_files)
        stats_text = f"{len(parsed_files)} files | {total_lines:,} lines"
        story.append(Paragraph(stats_text, self.styles["CodeSubtitle"]))

        story.append(Spacer(1, 0.5 * cm))

        # Generation date
        date_text = f"Generated on {datetime.date.today().strftime('%B %d, %Y')}"
        story.append(Paragraph(date_text, self.styles["CodeSubtitle"]))

        # Table of Contents
        if self.settings.include_toc and len(parsed_files) > 1:
            story.append(PageBreak())
            story.append(Paragraph("Table of Contents", self.styles["Heading1"]))
            story.append(Spacer(1, 0.5 * cm))

            for i, pf in enumerate(parsed_files, 1):
                toc_entry = f"{i}. {self._escape_xml(pf.path)}"
                story.append(Paragraph(toc_entry, self.styles["TOCEntry"]))

        # Code files
        for parsed_file in parsed_files:
            story.append(PageBreak())

            # File header
            header = f"<b>{self._escape_xml(parsed_file.path)}</b>"
            lang_info = f" ({parsed_file.language})" if parsed_file.language != "text" else ""
            line_info = f" - {parsed_file.total_lines} lines"
            header += f"<font size='8' color='gray'>{lang_info}{line_info}</font>"

            story.append(Paragraph(header, self.styles["FileHeader"]))
            story.append(Spacer(1, 0.3 * cm))

            # Code table
            code_table = self._create_code_table(
                parsed_file,
                frame_width,
            )
            story.append(code_table)

        # Build the PDF
        try:
            doc.build(story)
            console.print(f"[green]Successfully generated:[/green] {output_path}")
        except Exception as e:
            console.print(f"[red]Failed to generate PDF:[/red] {e}")
            raise

    def generate_simple(
        self,
        parsed_files: list[ParsedFile],
        output_path: Path,
        repo_name: str = "Repository",
    ):
        """
        Generate a simpler PDF without complex layouts.

        This is a fallback method that uses SimpleDocTemplate.
        """
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=self.settings.page_size,
            leftMargin=self.settings.margin_left * cm,
            rightMargin=self.settings.margin_right * cm,
            topMargin=self.settings.margin_top * cm,
            bottomMargin=self.settings.margin_bottom * cm,
        )

        story = []
        max_width = self.settings.content_width

        # Title
        story.append(Paragraph(self._escape_xml(repo_name), self.styles["CodeTitle"]))
        story.append(Spacer(1, 1 * cm))

        # Files
        for parsed_file in parsed_files:
            story.append(PageBreak())

            # File header
            header = f"<b>{self._escape_xml(parsed_file.path)}</b>"
            story.append(Paragraph(header, self.styles["FileHeader"]))
            story.append(Spacer(1, 0.3 * cm))

            # Code
            code_table = self._create_code_table(parsed_file, max_width)
            story.append(code_table)

        doc.build(story)
