from __future__ import annotations

from html import escape
from io import BytesIO
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape, portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

APP = FastAPI(title="Deposito ART1 - PDF Service", version="0.1.0")

FIRMA_TAB_SIZE_PT = 8 * mm
FIRMA_INLINE_CHAR_WIDTH_PT = 4.4


class HeaderPayload(BaseModel):
    left: str
    center: str
    right: str


class PagePayload(BaseModel):
    orientation: Literal["portrait", "landscape"] = "portrait"
    margin_mm: float = Field(alias="marginMm", ge=4, le=25)


class SignatureLinePayload(BaseModel):
    text: str
    indent_level: int = Field(alias="indentLevel", ge=0, le=12)
    is_bold: bool = Field(default=False, alias="isBold")
    inline_offset_chars: int = Field(default=0, alias="inlineOffsetChars", ge=0, le=80)


class ColumnPayload(BaseModel):
    key: str
    label: str
    width_percent: float = Field(alias="widthPercent", gt=0)
    align: Literal["left", "center", "right"] = "left"


class CellPayload(BaseModel):
    text: str
    align: Literal["left", "center", "right"] | None = None
    bold: bool = False


class RowPayload(BaseModel):
    cells: list[CellPayload]


class SectionPayload(BaseModel):
    title: str | None = None
    subtitle: str | None = None
    table_style: Literal["nominal", "summary"] = Field(alias="tableStyle")
    columns: list[ColumnPayload]
    rows: list[RowPayload]
    signature_lines: list[SignatureLinePayload] | None = Field(default=None, alias="signatureLines")


class DocumentPayload(BaseModel):
    report_id: str = Field(alias="reportId")
    filename: str
    page: PagePayload
    header: HeaderPayload
    title: str
    subtitle: str
    meta_line: str = Field(alias="metaLine")
    sections: list[SectionPayload]
    signature_lines: list[SignatureLinePayload] | None = Field(default=None, alias="signatureLines")


def validate_payload(payload: DocumentPayload) -> None:
    for section in payload.sections:
        expected = len(section.columns)
        for row in section.rows:
            if len(row.cells) != expected:
                raise ValueError("Each row must have the same number of cells as columns.")


def make_styles() -> dict[str, ParagraphStyle]:
    sample = getSampleStyleSheet()
    return {
        "header_left": ParagraphStyle(
            "header_left",
            parent=sample["Normal"],
            fontName="Times-Bold",
            fontSize=8.4,
            leading=10,
            alignment=TA_LEFT,
            spaceAfter=0,
        ),
        "header_right": ParagraphStyle(
            "header_right",
            parent=sample["Normal"],
            fontName="Times-Bold",
            fontSize=8.4,
            leading=10,
            alignment=TA_RIGHT,
            spaceAfter=0,
        ),
        "header_center": ParagraphStyle(
            "header_center",
            parent=sample["Normal"],
            fontName="Times-Bold",
            fontSize=17,
            leading=18,
            alignment=TA_CENTER,
            spaceAfter=0,
        ),
        "title": ParagraphStyle(
            "title",
            parent=sample["Heading1"],
            fontName="Times-Bold",
            fontSize=16,
            leading=18,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=sample["Normal"],
            fontName="Times-Roman",
            fontSize=8.6,
            leading=10,
            alignment=TA_LEFT,
            spaceAfter=2,
        ),
        "meta": ParagraphStyle(
            "meta",
            parent=sample["Normal"],
            fontName="Times-Roman",
            fontSize=8.6,
            leading=10,
            alignment=TA_LEFT,
            spaceAfter=0,
        ),
        "section_title_nominal": ParagraphStyle(
            "section_title_nominal",
            parent=sample["Heading3"],
            fontName="Times-Bold",
            fontSize=10,
            leading=12,
            alignment=TA_LEFT,
            spaceAfter=2,
        ),
        "section_title_summary": ParagraphStyle(
            "section_title_summary",
            parent=sample["Heading3"],
            fontName="Times-Bold",
            fontSize=10,
            leading=12,
            alignment=TA_LEFT,
            spaceAfter=1,
        ),
        "section_subtitle_nominal": ParagraphStyle(
            "section_subtitle_nominal",
            parent=sample["Normal"],
            fontName="Times-Roman",
            fontSize=8,
            leading=9,
            alignment=TA_LEFT,
            spaceAfter=3,
        ),
        "section_subtitle_summary": ParagraphStyle(
            "section_subtitle_summary",
            parent=sample["Normal"],
            fontName="Times-Roman",
            fontSize=7.2,
            leading=8.5,
            alignment=TA_LEFT,
            spaceAfter=3,
        ),
        "signature": ParagraphStyle(
            "signature",
            parent=sample["Normal"],
            fontName="Times-Roman",
            fontSize=8,
            leading=10,
            alignment=TA_LEFT,
            spaceAfter=0,
        ),
    }


def alignment_value(align: str | None) -> int:
    if align == "center":
        return TA_CENTER
    if align == "right":
        return TA_RIGHT
    return TA_LEFT


def sanitize_text(value: str) -> str:
    return escape(value.replace("\n", " ").strip())


def paragraph(text: str, base_style: ParagraphStyle, *, align: str | None = None, bold: bool = False) -> Paragraph:
    style = ParagraphStyle(
        f"{base_style.name}-{align or 'default'}-{'bold' if bold else 'regular'}",
        parent=base_style,
        alignment=alignment_value(align),
        fontName="Times-Bold" if bold else base_style.fontName,
    )
    return Paragraph(sanitize_text(text), style)


def build_header_story(payload: DocumentPayload, styles: dict[str, ParagraphStyle]):
    return [
        paragraph(payload.header.left, styles["header_left"]),
        paragraph(payload.header.right, styles["header_right"]),
        paragraph(payload.header.center, styles["header_center"]),
        Spacer(1, 1.2 * mm),
        HRFlowable(width="100%", thickness=0.8, color=colors.black),
        Spacer(1, 2.2 * mm),
    ]


def build_signature_story(lines: list[SignatureLinePayload], styles: dict[str, ParagraphStyle]):
    story = [Spacer(1, 4 * mm)]
    for line in lines:
        style = ParagraphStyle(
            f"signature-{line.indent_level}-{'bold' if line.is_bold else 'regular'}",
            parent=styles["signature"],
            leftIndent=(line.indent_level * FIRMA_TAB_SIZE_PT) + (line.inline_offset_chars * FIRMA_INLINE_CHAR_WIDTH_PT),
            fontName="Times-Bold" if line.is_bold else "Times-Roman",
        )
        story.append(Paragraph(sanitize_text(line.text), style))
    return story


def table_column_widths(columns: list[ColumnPayload], available_width: float) -> list[float]:
    total = sum(column.width_percent for column in columns)
    if total <= 0:
        raise ValueError("Column widths must add up to a positive number.")
    return [(column.width_percent / total) * available_width for column in columns]


def build_table(section: SectionPayload, available_width: float) -> LongTable:
    is_summary = section.table_style == "summary"
    header_font_size = 7.2 if is_summary else 9.6
    body_font_size = 7.8 if is_summary else 9.6
    cell_padding = 2.2 if is_summary else 3.2

    header_style = ParagraphStyle(
        f"table-header-{'summary' if is_summary else 'nominal'}",
        fontName="Times-Bold",
        fontSize=header_font_size,
        leading=header_font_size + 1.2,
        alignment=TA_CENTER,
    )
    body_style = ParagraphStyle(
        f"table-body-{'summary' if is_summary else 'nominal'}",
        fontName="Times-Roman",
        fontSize=body_font_size,
        leading=body_font_size + 1.2,
        alignment=TA_LEFT,
    )

    data = [[paragraph(column.label, header_style, align=column.align, bold=True) for column in section.columns]]

    for current_row in section.rows:
        data.append(
            [
                paragraph(
                    current_cell.text,
                    body_style,
                    align=current_cell.align or section.columns[index].align,
                    bold=current_cell.bold,
                )
                for index, current_cell in enumerate(current_row.cells)
            ]
        )

    widths = table_column_widths(section.columns, available_width)
    table = LongTable(data, colWidths=widths, repeatRows=1, hAlign="LEFT")

    style_commands: list[tuple] = [
        ("GRID", (0, 0), (-1, -1), 0.8, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), cell_padding),
        ("RIGHTPADDING", (0, 0), (-1, -1), cell_padding),
        ("TOPPADDING", (0, 0), (-1, -1), cell_padding - 0.3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), cell_padding - 0.3),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F5F5F5")),
    ]

    if is_summary:
        style_commands.append(("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#FAFAFA")))
    else:
        for row_index in range(2, len(data), 2):
            style_commands.append(("BACKGROUND", (0, row_index), (-1, row_index), colors.HexColor("#F5F5F5")))

    table.setStyle(TableStyle(style_commands))
    return table


def build_section_story(
    section: SectionPayload,
    available_width: float,
    styles: dict[str, ParagraphStyle],
):
    story = []
    title_key = "section_title_summary" if section.table_style == "summary" else "section_title_nominal"
    subtitle_key = "section_subtitle_summary" if section.table_style == "summary" else "section_subtitle_nominal"

    if section.title:
        story.append(Paragraph(sanitize_text(section.title), styles[title_key]))
    if section.subtitle:
        story.append(Paragraph(sanitize_text(section.subtitle), styles[subtitle_key]))

    story.append(build_table(section, available_width))

    if section.signature_lines:
        story.extend(build_signature_story(section.signature_lines, styles))

    story.append(Spacer(1, 4 * mm))
    return story


def render_document(payload: DocumentPayload) -> bytes:
    buffer = BytesIO()
    page_size = portrait(A4) if payload.page.orientation == "portrait" else landscape(A4)
    margin = payload.page.margin_mm * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title=payload.title,
        author="Deposito ART1",
    )

    styles = make_styles()
    available_width = doc.width

    story = []
    story.extend(build_header_story(payload, styles))
    story.append(Paragraph(sanitize_text(payload.title), styles["title"]))
    story.append(Paragraph(sanitize_text(payload.subtitle), styles["subtitle"]))
    story.append(Paragraph(sanitize_text(payload.meta_line), styles["meta"]))
    story.append(Spacer(1, 3 * mm))

    for section in payload.sections:
        story.extend(build_section_story(section, available_width, styles))

    if payload.signature_lines:
        story.extend(build_signature_story(payload.signature_lines, styles))

    doc.build(story)
    return buffer.getvalue()


@APP.get("/health")
def health():
    return {"ok": True}


@APP.post("/v1/tallas/pdf")
def create_tallas_pdf(payload: DocumentPayload):
    try:
        validate_payload(payload)
        pdf_bytes = render_document(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=f"Error renderizando PDF: {exc}") from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{payload.filename}"'},
    )


app = APP
