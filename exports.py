"""Export research reports without interpreting untrusted markup."""
from io import BytesIO
from xml.sax.saxutils import escape


def pdf_report(title, report):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, rightMargin=0.7*inch, leftMargin=0.7*inch, topMargin=0.7*inch, bottomMargin=0.7*inch)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(title), styles['Title']), Spacer(1, 12)]
    for line in report.splitlines():
        if not line.strip():
            story.append(Spacer(1, 8))
        else:
            story.append(Paragraph(escape(line), styles['BodyText']))
    document.build(story)
    return buffer.getvalue()
