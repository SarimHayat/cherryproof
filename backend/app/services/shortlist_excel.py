"""The shortlist as an Excel file: one row for each person, to sort and to add comments."""

from io import BytesIO

import xlsxwriter

from app.services.sharing import SharedShortlist, day, long_day

# Excel refuses cells with more text than this.
MAX_CELL = 32_767


def write_excel(shortlist: SharedShortlist) -> bytes:
    """Every text is written as text, so nothing from a resume can turn into a formula or a link."""
    file = BytesIO()
    book = xlsxwriter.Workbook(file, {"in_memory": True})
    book.set_properties({"title": shortlist.title})
    sheet = book.add_worksheet("Shortlist")

    def style(**extra):
        base = {"valign": "top", "text_wrap": True, "bottom": 1, "bottom_color": "#E6E9E1"}
        return book.add_format(base | extra)

    text, name, muted = style(), style(bold=True), style(font_color="#5F6558")
    fit = style(num_format="0%", align="center", bold=True)
    moment = style(num_format="ddd d mmm, hh:mm", align="left")
    heading = {"bold": True, "bg_color": "#557A2B", "font_color": "#FFFFFF", "valign": "vcenter"}
    comments = style(bg_color="#FDF6E3")

    columns = [
        ("Name", 22, name, lambda person: person.name),
        ("Current job", 24, text, lambda person: person.job_title),
        ("Fit", 8, fit, lambda person: person.percent),
        ("Stage", 13, text, lambda person: person.stage),
        ("Interview", 19, moment, lambda person: person.interview),
        ("Skills", 10, text, _count),
        ("Skills in the resume", 50, text, lambda person: ", ".join(person.skills_found)),
        ("Not in the resume", 36, muted, lambda person: ", ".join(person.skills_missing)),
    ]
    if shortlist.with_contact:
        columns += [
            ("Email", 32, text, lambda person: person.email),
            ("Phone", 20, text, lambda person: person.phone),
        ]
    if shortlist.with_notes:
        columns.append(("Notes", 58, text, _notes))
    columns.append(("Your comments", 40, comments, lambda person: None))

    sheet.set_row(0, 26)
    for column, (title, width, look, content) in enumerate(columns):
        sheet.set_column(column, column, width)
        sheet.write_string(0, column, title, book.add_format(heading))
        for row, person in enumerate(shortlist.people, start=1):
            value = content(person)
            if value is None or value == "":
                sheet.write_blank(row, column, None, look)
            elif look is fit:
                sheet.write_number(row, column, value / 100, look)
            elif look is moment:
                sheet.write_datetime(row, column, value, look)
            else:
                sheet.write_string(row, column, value[:MAX_CELL], look)

    sheet.autofilter(0, 0, len(shortlist.people), len(columns) - 1)
    sheet.freeze_panes(1, 1)
    sheet.set_landscape()
    sheet.set_paper(9)  # A4
    sheet.fit_to_pages(1, 0)
    sheet.repeat_rows(0)
    # "&" starts a command in the footer of a sheet, and a footer has room for 255 characters.
    title = shortlist.title.replace("&", "&&")[:180].rstrip("&")
    sheet.set_footer(f"&L{title}, {long_day(shortlist.made_on)}&R&P of &N")
    book.close()
    return file.getvalue()


def _count(person) -> str | None:
    total = len(person.skills_found) + len(person.skills_missing)
    return f"{len(person.skills_found)} of {total}" if total else None


def _notes(person) -> str:
    return "\n".join(f"{day(note.written_on)}: {note.text}" for note in person.notes)
