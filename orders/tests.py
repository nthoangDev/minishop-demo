from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Order
from .reports import revenue_by_day

Status = Order.Status


def make_order(quantity=1, unit_price="10.00", status=Status.NEW, created_at=None, **extra):
    """Tao don qua save() (dung luat that). Don o trang thai khac Moi di qua dung duong Moi -> trang thai do."""
    order = Order.objects.create(
        customer=extra.pop("customer", "An"),
        item=extra.pop("item", "But"),
        quantity=quantity,
        unit_price=unit_price,
    )
    if status != Status.NEW:
        order.status = status
        order.save()
    if created_at is not None:
        # created_at la auto_now_add nen chi ghi de duoc bang update() - chi dung de dung du lieu thu.
        Order.objects.filter(pk=order.pk).update(created_at=created_at)
    return order


def utc(*args):
    return datetime(*args, tzinfo=dt_timezone.utc)


class TotalTests(TestCase):
    def test_total_is_quantity_times_unit_price(self):
        order = make_order(quantity=3, unit_price="12000.50")
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("36001.50"))

    def test_total_is_recalculated_on_edit(self):
        order = make_order(quantity=2, unit_price="5.00")
        order.quantity = 4
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("20.00"))

    def test_client_supplied_total_is_ignored(self):
        order = Order(customer="An", item="But", quantity=1, unit_price="10", total=Decimal("999"))
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("10.00"))

    def test_partial_save_of_quantity_also_updates_total(self):
        order = make_order(quantity=2, unit_price="10")
        order.quantity = 5
        order.save(update_fields=["quantity"])
        order.refresh_from_db()
        self.assertEqual((order.quantity, order.total), (5, Decimal("50.00")))

    def test_partial_save_of_status_does_not_touch_amounts(self):
        order = make_order(quantity=2, unit_price="10")
        order.quantity = 5
        order.status = Status.DELIVERED
        order.save(update_fields=["status"])
        order.refresh_from_db()
        self.assertEqual((order.status, order.quantity, order.total), (Status.DELIVERED, 2, Decimal("20.00")))

    def test_decimal_has_no_float_rounding_error(self):
        order = make_order(quantity=3, unit_price="0.10")
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("0.30"))


class PositiveNumberTests(TestCase):
    def assert_rejected(self, field, **kwargs):
        data = {"customer": "An", "item": "But", "quantity": 1, "unit_price": "10"}
        data.update(kwargs)
        with self.assertRaises(ValidationError) as ctx:
            Order.objects.create(**data)
        # Loi phai gan dung vao o nhap (de Admin hien canh o do), khong phai loi chung chung.
        self.assertIn(field, ctx.exception.message_dict)
        self.assertEqual(Order.objects.count(), 0)

    def test_quantity_zero_rejected(self):
        self.assert_rejected("quantity", quantity=0)

    def test_quantity_negative_rejected(self):
        self.assert_rejected("quantity", quantity=-1)

    def test_unit_price_zero_rejected(self):
        self.assert_rejected("unit_price", unit_price=0)

    def test_unit_price_negative_rejected(self):
        self.assert_rejected("unit_price", unit_price="-5")

    def test_smallest_valid_values_accepted(self):
        order = make_order(quantity=1, unit_price="0.01")
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("0.01"))

    def test_database_rejects_invalid_numbers_even_if_save_is_bypassed(self):
        # bulk_create khong goi save()/full_clean(): day la lop phong thu thu hai (CheckConstraint).
        for kwargs in ({"quantity": 0, "unit_price": 5}, {"quantity": 1, "unit_price": 0}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Order.objects.bulk_create(
                    [Order(customer="An", item="But", total=0, status=Status.NEW, **kwargs)]
                )
        self.assertEqual(Order.objects.count(), 0)


class StatusTests(TestCase):
    def test_new_order_defaults_to_new(self):
        self.assertEqual(make_order().status, Status.NEW)

    def test_cannot_create_order_directly_as_delivered_or_cancelled(self):
        for status in (Status.DELIVERED, Status.CANCELLED):
            with self.assertRaises(ValidationError):
                Order.objects.create(customer="An", item="But", quantity=1, unit_price=1, status=status)
        self.assertEqual(Order.objects.count(), 0)

    def test_new_can_become_delivered(self):
        order = make_order(status=Status.DELIVERED)
        order.refresh_from_db()
        self.assertEqual(order.status, Status.DELIVERED)

    def test_new_can_become_cancelled(self):
        order = make_order(status=Status.CANCELLED)
        order.refresh_from_db()
        self.assertEqual(order.status, Status.CANCELLED)

    def test_new_order_can_still_be_edited_while_new(self):
        order = make_order(quantity=1, unit_price="10")
        order.quantity = 5
        order.save()
        order.refresh_from_db()
        self.assertEqual((order.quantity, order.total), (5, Decimal("50.00")))

    def test_final_orders_cannot_be_edited(self):
        for final in (Status.DELIVERED, Status.CANCELLED):
            order = make_order(quantity=2, status=final)
            order.quantity = 9
            with self.assertRaises(ValidationError):
                order.save()
            order.refresh_from_db()
            self.assertEqual(order.quantity, 2)

    def test_final_orders_cannot_change_status(self):
        for final in (Status.DELIVERED, Status.CANCELLED):
            for target in Status.values:
                order = make_order(status=final)
                order.status = target
                with self.assertRaises(ValidationError, msg=f"{final} -> {target}"):
                    order.save()
                order.refresh_from_db()
                self.assertEqual(order.status, final)

    def test_stale_instance_cannot_reopen_a_final_order(self):
        # Doi tuong cu con status="new" trong bo nho, nhung DB da la "cancelled".
        stale = make_order()
        other = Order.objects.get(pk=stale.pk)
        other.status = Status.CANCELLED
        other.save()
        stale.quantity = 7
        with self.assertRaises(ValidationError):
            stale.save()
        stale.refresh_from_db()
        self.assertEqual((stale.status, stale.quantity), (Status.CANCELLED, 1))

    def test_unknown_status_rejected(self):
        order = make_order()
        order.status = "shipping"
        with self.assertRaises(ValidationError):
            order.save()


class RevenueReportTests(TestCase):
    def rows(self, **kwargs):
        return [(r["day"], r["order_count"], r["revenue"]) for r in revenue_by_day(**kwargs)]

    def test_only_delivered_orders_are_counted(self):
        at = utc(2026, 12, 23, 5, 0)
        make_order(quantity=1, unit_price="100", status=Status.DELIVERED, created_at=at)
        make_order(quantity=9, unit_price="9999", status=Status.CANCELLED, created_at=at)
        make_order(quantity=9, unit_price="9999", status=Status.NEW, created_at=at)
        self.assertEqual(self.rows(), [(date(2026, 12, 23), 1, Decimal("100.00"))])

    def test_one_row_per_day_with_count_and_sum(self):
        make_order(quantity=2, unit_price="50", status=Status.DELIVERED, created_at=utc(2026, 12, 22, 1, 0))
        make_order(quantity=1, unit_price="100", status=Status.DELIVERED, created_at=utc(2026, 12, 22, 2, 0))
        make_order(quantity=1, unit_price="1000", status=Status.DELIVERED, created_at=utc(2026, 12, 23, 5, 0))
        self.assertEqual(
            self.rows(),
            [
                (date(2026, 12, 22), 2, Decimal("200.00")),
                (date(2026, 12, 23), 1, Decimal("1000.00")),
            ],
        )

    def test_day_follows_vietnam_time_not_utc(self):
        # 16:59 UTC = 23:59 gio VN (van la 22/12); 17:00 UTC = 00:00 gio VN (da sang 23/12).
        make_order(status=Status.DELIVERED, created_at=utc(2026, 12, 22, 16, 59))
        make_order(status=Status.DELIVERED, created_at=utc(2026, 12, 22, 17, 0))
        self.assertEqual(
            [(day, count) for day, count, _ in self.rows()],
            [(date(2026, 12, 22), 1), (date(2026, 12, 23), 1)],
        )

    def test_days_without_delivered_orders_have_no_row(self):
        make_order(status=Status.DELIVERED, created_at=utc(2026, 12, 22, 5, 0))
        make_order(status=Status.DELIVERED, created_at=utc(2026, 12, 25, 5, 0))
        self.assertEqual([day for day, _, _ in self.rows()], [date(2026, 12, 22), date(2026, 12, 25)])

    def test_date_range_filter_is_inclusive(self):
        for d in (22, 23, 24):
            make_order(status=Status.DELIVERED, created_at=utc(2026, 12, d, 5, 0))
        rows = self.rows(date_from=date(2026, 12, 23), date_to=date(2026, 12, 23))
        self.assertEqual([day for day, _, _ in rows], [date(2026, 12, 23)])

    def test_empty_report(self):
        self.assertEqual(self.rows(), [])


class AdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = get_user_model().objects.create_superuser("boss", "boss@example.com", "pw")

    def setUp(self):
        self.client.force_login(self.admin_user)

    def change_url(self, order):
        return reverse("admin:orders_order_change", args=[order.pk])

    def test_create_order_via_admin_computes_total_and_starts_new(self):
        response = self.client.post(
            reverse("admin:orders_order_add"),
            {"customer": "An", "item": "But", "quantity": "3", "unit_price": "12000.50"},
        )
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        self.assertEqual((order.total, order.status), (Decimal("36001.50"), Status.NEW))

    def test_admin_shows_error_for_zero_quantity(self):
        response = self.client.post(
            reverse("admin:orders_order_add"),
            {"customer": "An", "item": "But", "quantity": "0", "unit_price": "10"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "errorlist")
        self.assertEqual(Order.objects.count(), 0)

    def test_admin_shows_error_when_total_is_too_large(self):
        response = self.client.post(
            reverse("admin:orders_order_add"),
            {"customer": "An", "item": "But", "quantity": "4000000000", "unit_price": "999999999999"},
        )
        self.assertContains(response, "Thành tiền quá lớn")
        self.assertEqual(Order.objects.count(), 0)

    def test_change_status_via_admin_form(self):
        order = make_order()
        response = self.client.post(
            self.change_url(order),
            {"customer": "An", "item": "But", "quantity": "1", "unit_price": "10.00", "status": "delivered"},
        )
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, Status.DELIVERED)

    def test_final_order_cannot_be_changed_or_deleted_via_admin(self):
        order = make_order(quantity=2, status=Status.DELIVERED)
        response = self.client.post(
            self.change_url(order),
            {"customer": "X", "item": "But", "quantity": "9", "unit_price": "1", "status": "new"},
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            reverse("admin:orders_order_delete", args=[order.pk]), {"post": "yes"}
        )
        self.assertEqual(response.status_code, 403)
        order.refresh_from_db()
        self.assertEqual((order.quantity, order.status), (2, Status.DELIVERED))

    def test_bulk_action_changes_only_orders_that_are_still_new(self):
        new_order = make_order()
        delivered = make_order(status=Status.DELIVERED)
        response = self.client.post(
            reverse("admin:orders_order_changelist"),
            {"action": "mark_cancelled", "_selected_action": [new_order.pk, delivered.pk]},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        new_order.refresh_from_db()
        delivered.refresh_from_db()
        self.assertEqual(new_order.status, Status.CANCELLED)
        self.assertEqual(delivered.status, Status.DELIVERED)

    def test_revenue_report_page(self):
        make_order(quantity=2, unit_price="50", status=Status.DELIVERED, created_at=utc(2026, 12, 22, 1, 0))
        response = self.client.get(reverse("revenue_report"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "22/12/2026")

    def test_revenue_report_rejects_bad_date(self):
        response = self.client.get(reverse("revenue_report"), {"from": "abc"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "errornote")

    def test_revenue_report_rejects_nonexistent_date(self):
        response = self.client.get(reverse("revenue_report"), {"from": "2026-02-30"})
        self.assertContains(response, "errornote")

    def test_revenue_report_requires_staff_login(self):
        self.client.logout()
        response = self.client.get(reverse("revenue_report"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response["Location"])
