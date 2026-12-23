from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "item", "quantity", "unit_price", "total", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("customer", "item")
    date_hierarchy = "created_at"
    fields = ("customer", "item", "quantity", "unit_price", "total", "status", "created_at")
    actions = ["mark_delivered", "mark_cancelled"]

    def get_readonly_fields(self, request, obj=None):
        # total do server tinh, created_at do he thong dien.
        # Don moi tao luon la "Moi": o trang them moi, status chi de xem.
        if obj is None:
            return ("total", "status", "created_at")
        return ("total", "created_at")

    def has_change_permission(self, request, obj=None):
        # Don da giao/huy: chi xem, khong co nut Luu.
        if obj is not None and obj.status in Order.FINAL_STATUSES:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        # De bai khong noi ve xoa don; khong cho xoa de giu so lieu bao cao.
        return False

    def _change_status(self, request, queryset, new_status):
        done, failed = 0, []
        for order in queryset:
            order.status = new_status
            try:
                order.save()  # qua save() de luat o models.py luon duoc ap dung
                done += 1
            except ValidationError as e:
                failed.append(f"#{order.pk}: {' '.join(e.messages)}")
        if done:
            self.message_user(request, f"Đã cập nhật {done} đơn.", messages.SUCCESS)
        if failed:
            self.message_user(request, "Không đổi được: " + "; ".join(failed), messages.WARNING)

    @admin.action(description="Đánh dấu Đã giao")
    def mark_delivered(self, request, queryset):
        self._change_status(request, queryset, Order.Status.DELIVERED)

    @admin.action(description="Đánh dấu Hủy")
    def mark_cancelled(self, request, queryset):
        self._change_status(request, queryset, Order.Status.CANCELLED)
