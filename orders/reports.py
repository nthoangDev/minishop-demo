from django.db.models import Count, Sum
from django.db.models.functions import TruncDate

from .models import Order


def revenue_by_day(date_from=None, date_to=None):
    """Doanh thu theo ngay tao don: moi ngay mot dong gom so don va tong thanh tien.

    Chi tinh don o trang thai Da giao. "Ngay" tinh theo mui gio TIME_ZONE trong settings.
    Ngay khong co don Da giao nao thi khong co dong.
    """
    queryset = (
        Order.objects.filter(status=Order.Status.DELIVERED)
        .annotate(day=TruncDate("created_at"))
    )
    if date_from:
        queryset = queryset.filter(day__gte=date_from)
    if date_to:
        queryset = queryset.filter(day__lte=date_to)
    return (
        queryset.values("day")
        .annotate(order_count=Count("id"), revenue=Sum("total"))
        .order_by("day")
    )
