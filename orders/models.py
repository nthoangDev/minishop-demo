from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.core.exceptions import ValidationError

# Create your models here.


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Mới"
        DELIVERED = "delivered", "Đã giao"
        CANCELLED = "cancelled", "Hủy"

    ALLOWED_TRANSITIONS = {
        Status.NEW: {Status.DELIVERED, Status.CANCELLED},
    }
    FINAL_STATUSES = {Status.DELIVERED, Status.CANCELLED}

    customer = models.CharField("Khách hàng", max_length=200)
    item = models.CharField("Mặt hàng", max_length=200)
    quantity = models.PositiveIntegerField("Số lượng", validators=[MinValueValidator(1)])
    unit_price = models.DecimalField("Đơn giá", max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    total = models.DecimalField("Thành tiền", max_digits=18, decimal_places=2, editable=False)
    status = models.CharField("Trạng thái", max_length=10, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField("Ngày tạo", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="order_quantity_gt_0"),
            models.CheckConstraint(condition=models.Q(unit_price__gt=0), name="order_unit_price_gt_0"),
        ]

    def _check_status_rules(self):
        if self._state.adding:
            if self.status != self.Status.NEW:
                raise ValidationError({"status": "Đơn mới tạo phải ở trạng thái Mới."})
            return

        old_status = Order.objects.values_list("status", flat=True).get(pk=self.pk)
        if old_status in self.FINAL_STATUSES:
            raise ValidationError("Đơn đã giao hoặc đã hủy thì không được sửa.")
        if self.status != old_status and self.status not in self.ALLOWED_TRANSITIONS[old_status]:
            raise ValidationError({"status": "Không thể chuyển trạng thái theo hướng này."})

    def clean(self):
        super().clean()
        self._check_status_rules()

    def save(self, *args, **kwargs):
        self.full_clean(exclude=["total"])
        self.total = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def __str__(self):
        return f"#{self.pk} {self.customer} - {self.item}"