from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.utils.dateparse import parse_date

from .reports import revenue_by_day


def _parse_date_param(request, name, errors):
    raw = request.GET.get(name, "").strip()
    if not raw:
        return None
    try:
        value = parse_date(raw)  # None neu sai dinh dang
    except ValueError:  # dung dinh dang nhung ngay khong ton tai, vd 2026-02-30
        value = None
    if value is None:
        errors.append(f"Ngày không hợp lệ: {raw} (cần dạng YYYY-MM-DD).")
    return value


@staff_member_required
def revenue_report(request):
    errors = []
    date_from = _parse_date_param(request, "from", errors)
    date_to = _parse_date_param(request, "to", errors)

    rows = [] if errors else list(revenue_by_day(date_from, date_to))
    context = {
        "rows": rows,
        "total_orders": sum(r["order_count"] for r in rows),
        "total_revenue": sum(r["revenue"] for r in rows),
        "errors": errors,
        "date_from": request.GET.get("from", ""),
        "date_to": request.GET.get("to", ""),
    }
    return render(request, "orders/revenue_report.html", context)
