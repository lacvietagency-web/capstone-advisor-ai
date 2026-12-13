"""Xuất Excel dùng chung: xlsx_response("ten.xlsx", [(tên sheet, [tiêu đề cột], [dòng…])])."""

import io

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def xlsx_response(filename, sheets):
    wb = Workbook()
    wb.remove(wb.active)
    for title, headers, rows in sheets:
        ws = wb.create_sheet(title[:31])
        ws.append(headers)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F4E79")
        for r in rows:
            ws.append([_cell(v) for v in r])
        for i, h in enumerate(headers, start=1):  # độ rộng cột theo nội dung dài nhất (tối đa 60)
            width = max([len(str(h))] + [len(str(_cell(r[i - 1]) or "")) for r in rows[:500]])
            ws.column_dimensions[get_column_letter(i)].width = min(60, width + 2)
        ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(
        buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def _cell(v):
    if v is None:
        return ""
    if hasattr(v, "tzinfo") and getattr(v, "tzinfo", None) is not None:  # openpyxl không nhận datetime có múi giờ
        from django.utils import timezone

        return timezone.localtime(v).replace(tzinfo=None)
    return v
