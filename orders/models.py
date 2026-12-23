from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal

# Create your models here.


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Mới"
        DELIVERED = "delivered", "Đã giao"
        CANCELLED = "cancelled", "Hủy"

    customer = models.CharField("Khách hàng", max_length=200)
    item = models.CharField("Mặt hàng", max_length=200)
    quantity = models.PositiveIntegerField("Số lượng", validators=[MinValueValidator(1)])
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
        
    def save(self, *args, **kwargs):
            self.full_clean(exclude=["total"])
            self.total = self.quantity * self.unit_price
            super().save(*args, **kwargs)

    def __str__(self):
            return f"#{self.pk} {self.customer} - {self.item}"