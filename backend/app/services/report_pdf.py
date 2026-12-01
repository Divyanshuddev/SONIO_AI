import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_analysis_pdf(
    report: dict[str, Any],
    stems: list[dict[str, Any]] | None = None,
) -> bytes:
    """Build a structured, multi-section PDF music analysis report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"SONIQ AI Report - {report.get('filename', 'Track')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SoniqTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#4C1D95"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "SoniqH2",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#0E7490"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "SoniqBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    note_style = ParagraphStyle(
        "SoniqNote",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#475569"),
    )

    story = []
    general = report.get("general", {})
    theory = report.get("music_theory", {})
    rhythm = report.get("rhythm", {})
    structure = report.get("structure", {})
    vocals = report.get("vocals", {})
    production = report.get("production", {})
    instruments = report.get("instruments", [])

    story.append(Paragraph("SONIQ AI — Music Intelligence Report", title_style))
    story.append(
        Paragraph(
            f"<b>Track:</b> {report.get('filename', 'Audio File')} &nbsp;|&nbsp; "
            f"<b>Analysis ID:</b> {report.get('analysis_id', '')}",
            body_style,
        )
    )
    story.append(Spacer(1, 10))

    # 1. Overview table
    story.append(Paragraph("1. Song Overview & Loudness", h2_style))
    overview_rows = [
        ["Duration", f"{general.get('duration_seconds', 0)}s", "Tempo (BPM)", f"{general.get('tempo_bpm', 0)} BPM"],
        [
            "Key / Scale",
            f"{general.get('musical_key', '-')} {general.get('scale_type', '')}",
            "Time Signature",
            str(general.get("time_signature", "4/4")),
        ],
        [
            "Est. Genre",
            str(general.get("estimated_genre", "-")),
            "Mood",
            str(general.get("musical_mood", "-")),
        ],
        [
            "Loudness (Approx)",
            f"{general.get('integrated_loudness_lufs_approx', 0)} LUFS",
            "Dynamic Range",
            f"{general.get('dynamic_range_db', 0)} dB",
        ],
    ]
    story.append(_styled_table(overview_rows, [1.4 * inch, 2.0 * inch, 1.4 * inch, 2.0 * inch]))

    # 2. Instruments
    story.append(Paragraph("2. Detected Instruments (Acoustic Estimates)", h2_style))
    if instruments:
        inst_rows = [["Instrument", "Role", "Band", "Presence", "Confidence"]]
        for inst in instruments[:12]:
            inst_rows.append(
                [
                    str(inst.get("name", "")),
                    str(inst.get("role", "")).capitalize(),
                    str(inst.get("frequency_band_hz", "")),
                    f"{inst.get('presence_percentage', 0)}%",
                    f"{round(float(inst.get('confidence', 0)) * 100)}%",
                ]
            )
        story.append(_styled_table(inst_rows, [2.3 * inch, 0.9 * inch, 1.3 * inch, 1.0 * inch, 1.3 * inch], header=True))
    else:
        story.append(Paragraph("No instrument layers crossed detection threshold.", body_style))

    # 3. Music Theory & Chords
    story.append(Paragraph("3. Music Theory & Chord Progression", h2_style))
    story.append(
        Paragraph(
            f"<b>Scale:</b> {theory.get('scale_identification', '-')} &nbsp;|&nbsp; "
            f"<b>Harmonic Summary:</b> {theory.get('harmonic_progression_summary', '-')}",
            body_style,
        )
    )
    story.append(Paragraph(str(theory.get("transcription_disclaimer", "")), note_style))
    chords = theory.get("chord_progression", [])[:16]
    if chords:
        chord_rows = [["Time", "Chord", "Quality", "Roman", "Conf"]]
        for c in chords:
            chord_rows.append(
                [
                    f"{c.get('start')}s–{c.get('end')}s",
                    str(c.get("chord")),
                    str(c.get("quality")),
                    str(c.get("roman_numeral")),
                    f"{round(float(c.get('confidence', 0)) * 100)}%",
                ]
            )
        story.append(Spacer(1, 4))
        story.append(_styled_table(chord_rows, [1.4 * inch, 1.1 * inch, 1.8 * inch, 1.1 * inch, 1.4 * inch], header=True))

    # 4. Song Structure
    story.append(Paragraph("4. Song Structure & Arrangement", h2_style))
    sections = structure.get("sections", [])
    if sections:
        sec_rows = [["Section", "Start–End", "Duration", "Energy", "Dominant Role"]]
        for s in sections[:14]:
            sec_rows.append(
                [
                    str(s.get("label")),
                    f"{s.get('start')}s – {s.get('end')}s",
                    f"{s.get('duration')}s",
                    f"{round(float(s.get('energy', 0)) * 100)}%",
                    str(s.get("dominant_role")),
                ]
            )
        story.append(_styled_table(sec_rows, [1.6 * inch, 1.5 * inch, 1.0 * inch, 1.0 * inch, 1.7 * inch], header=True))

    # 5. Rhythm & Vocals
    story.append(Paragraph("5. Rhythm & Vocals", h2_style))
    story.append(
        Paragraph(
            f"<b>Tempo Stability:</b> {round(float(rhythm.get('tempo_stability', 0)) * 100)}% &nbsp;|&nbsp; "
            f"<b>Groove:</b> {rhythm.get('groove_feel', '-')} &nbsp;|&nbsp; "
            f"<b>Swing Ratio:</b> {rhythm.get('swing_ratio', 0.5)}",
            body_style,
        )
    )
    story.append(
        Paragraph(
            f"<b>Vocals Detected:</b> {'Yes' if vocals.get('vocals_detected') else 'No'} "
            f"({round(float(vocals.get('vocal_presence_ratio', 0)) * 100)}% activity) &nbsp;|&nbsp; "
            f"<b>Register:</b> {vocals.get('approximate_register', '-')}",
            body_style,
        )
    )
    story.append(Paragraph(f"<b>Lyrics Status:</b> {vocals.get('lyrics_status', '-')}", note_style))

    # 6. Production & Stems
    story.append(Paragraph("6. Production Mix Estimates & Stem Separation", h2_style))
    story.append(
        Paragraph(
            f"<b>Stereo Width:</b> {production.get('stereo_width_label', '-')} ({production.get('stereo_width_index', 0)}) &nbsp;|&nbsp; "
            f"<b>Reverb:</b> {production.get('reverb_estimate', {}).get('character', '-')} (~{production.get('reverb_estimate', {}).get('estimated_rt60_sec', 0)}s RT60) &nbsp;|&nbsp; "
            f"<b>Compression:</b> {production.get('compression_estimate', {}).get('character', '-')}",
            body_style,
        )
    )
    if stems:
        stem_names = ", ".join(s.get("stem_name", "") for s in stems)
        story.append(
            Paragraph(
                f"<b>Separated Stems ({stems[0].get('model_name', 'htdemucs')}):</b> {stem_names}",
                body_style,
            )
        )
    else:
        story.append(Paragraph("<b>Separated Stems:</b> Not generated yet for this analysis.", note_style))

    doc.build(story)
    return buffer.getvalue()


def _styled_table(rows: list[list[str]], col_widths: list[float], header: bool = False) -> Table:
    table = Table(rows, colWidths=col_widths)
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        cmds.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E1B4B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    else:
        cmds.extend(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
            ]
        )
    table.setStyle(TableStyle(cmds))
    return table
