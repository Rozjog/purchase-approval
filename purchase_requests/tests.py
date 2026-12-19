from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from approvals.models import Approval
from employees.models import Employee
from employees.views import EmployeeDetailView
from homepage.views import HomePageView

from .models import Request
from .views import (
    RequestListView,
    RequestDetailView,
    RequestCreateView,
    RequestUpdateView,
)


User = get_user_model()


class RequestTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="ivan")
        cls.employee = Employee.objects.create(
            user=cls.user,
            name="Иван Иванов",
            role="Руководитель отдела",
        )

        cls.request1 = Request.objects.create(
            name="Покупка канцтоваров",
            amount=20000,
            contractor="Комус",
            employee=cls.employee,
        )

        cls.request2 = Request.objects.create(
            name="Закупка ноутбуков",
            amount=300000,
            contractor="DNS",
            employee=cls.employee,
            status=Request.Status.APPROVED,
        )

        cls.request3 = Request.objects.create(
            name="Покупка принтера",
            amount=45000,
            contractor="Ситилинк",
            employee=cls.employee,
            status=Request.Status.CANCELLED,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_custom_queryset(self):
        self.assertEqual(Request.objects.created().count(), 1)
        self.assertEqual(Request.objects.approved().count(), 1)
        self.assertEqual(Request.objects.cancelled().count(), 1)

    def test_amount_filter(self):
        Request.objects.filter(pk=self.request2.pk).update(
            status=Request.Status.CREATED
        )
        response = self.client.get(
            reverse("purchase_requests:requests"),
            {"min_amount": "100000"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Закупка ноутбуков")
        self.assertNotContains(response, "Покупка канцтоваров")

    def test_search(self):
        Request.objects.filter(pk=self.request2.pk).update(
            status=Request.Status.CREATED
        )
        response = self.client.get(
            reverse("purchase_requests:requests"),
            {"q": "ноут"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Закупка ноутбуков")
        self.assertNotContains(response, "Покупка принтера")

    def test_generated_field(self):
        self.request1.refresh_from_db()
        self.request2.refresh_from_db()

        self.assertFalse(self.request1.requires_director)
        self.assertTrue(self.request2.requires_director)

    def test_slug_and_absolute_url(self):
        self.assertTrue(self.request1.slug)

        self.assertTrue(
            self.request1.slug.endswith(
                f"-{self.request1.pk}"
            )
        )

        url = self.request1.get_absolute_url()

        self.assertIn(self.request1.slug, url)

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Покупка канцтоваров")

    def test_missing_request(self):
        response = self.client.get(
            reverse(
                "purchase_requests:request_detail",
                kwargs={"slug": "not-existing-request"},
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_pagination(self):
        for number in range(6):
            Request.objects.create(
                name=f"Тестовая закупка {number}",
                amount=1000,
                contractor="Тестовый контрагент",
                employee=self.employee,
            )

        url = reverse("purchase_requests:requests")

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(
            len(response.context["page_obj"].object_list),
            5,
        )

        response = self.client.get(url, {"page": "2"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.context["page_obj"].object_list),
            2,
        )

    def test_pagination_preserves_filters(self):
        for number in range(7):
            Request.objects.create(
                name=f"Оборудование {number}",
                amount=100000 + number,
                contractor="DNS",
                employee=self.employee,
            )

        url = reverse("purchase_requests:requests")

        response = self.client.get(
            url,
            {
                "q": "DNS",
                "sort": "amount_desc",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_requests"], 7)

        self.assertContains(
            response,
            "?q=DNS&amp;sort=amount_desc&amp;page=2",
        )

        response = self.client.get(
            url,
            {
                "q": "DNS",
                "sort": "amount_desc",
                "page": "2",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_requests"], 7)

        for purchase_request in response.context["requests"]:
            self.assertEqual(purchase_request.contractor, "DNS")

    def test_invalid_page(self):
        response = self.client.get(
            reverse("purchase_requests:requests"),
            {"page": "999999"},
        )

        self.assertEqual(response.status_code, 404)

    def test_empty_list(self):
        response = self.client.get(
            reverse("purchase_requests:requests"),
            {"q": "not-existing-request"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_requests"], 0)

        self.assertContains(
            response,
            "По вашему запросу заявки не найдены.",
        )

    def test_sorting(self):
        response = self.client.get(
            reverse("purchase_requests:requests"),
            {"sort": "amount_desc"},
        )

        amounts = [
            purchase_request.amount
            for purchase_request in response.context["requests"]
        ]

        self.assertEqual(
            amounts,
            sorted(amounts, reverse=True),
        )

    def test_list_view_context(self):
        response = self.client.get(
            reverse("purchase_requests:requests")
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(
            response.context["view"],
            RequestListView,
        )

        self.assertEqual(
            response.context["title"],
            "Заявки на закупку",
        )

        self.assertEqual(response.context["total_requests"], 1)

        self.assertContains(
            response,
            response.context["page_description"],
        )

        self.assertContains(
            response,
            "<title>Заявки на закупку — Purchase Approval</title>",
            html=True,
        )

    def test_detail_view_context(self):
        response = self.client.get(
            self.request1.get_absolute_url()
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(
            response.context["view"],
            RequestDetailView,
        )

        self.assertEqual(
            response.context["purchase_request"],
            self.request1,
        )

        self.assertEqual(
            response.context["title"],
            f"Заявка №{self.request1.pk}: {self.request1.name}",
        )

    def test_homepage_template_view(self):
        response = self.client.get(
            reverse("homepage:index")
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(
            response.context["view"],
            HomePageView,
        )

        self.assertTemplateUsed(
            response,
            "homepage/index.html",
        )

        self.assertEqual(
            response.context["title"],
            "Главная",
        )

    def test_employee_detail_view(self):
        response = self.client.get(
            reverse(
                "employees:employee_detail",
                args=[self.employee.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(
            response.context["view"],
            EmployeeDetailView,
        )

        self.assertEqual(
            response.context["employee"],
            self.employee,
        )

        self.assertEqual(
            response.context["title"],
            f"Сотрудник: {self.employee.name}",
        )


class RequestFormScenarioTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="test_employee",
            password="TestPassword123!",
        )

        self.employee = Employee.objects.create(
            name="Тестовый сотрудник",
            role="Руководитель отдела",
            user=self.user,
        )

        self.other_user = User.objects.create_user(
            username="other_employee",
            password="TestPassword456!",
        )

        self.other_employee = Employee.objects.create(
            name="Другой сотрудник",
            role="Менеджер",
            user=self.other_user,
        )

        self.purchase_request = Request.objects.create(
            name="Тестовая заявка",
            amount=20000,
            contractor="Тестовый поставщик",
            employee=self.employee,
        )

        self.valid_data = {
            "name": "Закупка оборудования",
            "amount": "300000",
            "contractor": "Новый поставщик",
        }

        self.client.force_login(self.user)

    def test_create_form(self):
        response = self.client.get(
            reverse("purchase_requests:request_create")
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(
            response.context["view"],
            RequestCreateView,
        )

        self.assertNotIn(
            "employee",
            response.context["form"].fields,
        )

        self.assertEqual(
            response.context["title"],
            "Создание заявки",
        )

    def test_create_request(self):
        url = reverse("purchase_requests:request_create")
        old_count = Request.objects.count()

        response = self.client.post(url, self.valid_data)

        self.assertRedirects(
            response,
            reverse("purchase_requests:requests"),
        )

        self.assertEqual(
            Request.objects.count(),
            old_count + 1,
        )

        created = Request.objects.latest("id")

        self.assertEqual(created.status, Request.Status.CREATED)
        self.assertEqual(created.amount, 300000)
        self.assertEqual(created.employee, self.employee)
        self.assertTrue(created.slug)

        created.refresh_from_db()

        self.assertTrue(created.requires_director)

    def test_employee_cannot_be_changed_in_post(self):
        data = {
            **self.valid_data,
            "employee": self.other_employee.pk,
        }

        response = self.client.post(
            reverse("purchase_requests:request_create"),
            data,
        )

        self.assertEqual(response.status_code, 302)

        created = Request.objects.latest("id")

        self.assertEqual(created.employee, self.employee)
        self.assertNotEqual(created.employee, self.other_employee)

    def test_invalid_amount(self):
        data = {
            **self.valid_data,
            "amount": "0",
        }

        old_count = Request.objects.count()

        response = self.client.post(
            reverse("purchase_requests:request_create"),
            data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Request.objects.count(), old_count)

        self.assertIn(
            "amount",
            response.context["form"].errors,
        )

    def test_update_form(self):
        response = self.client.get(
            reverse(
                "purchase_requests:request_update",
                args=[self.purchase_request.pk],
            )
        )

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(
            response.context["view"],
            RequestUpdateView,
        )

        self.assertFalse(response.context["form"].is_bound)

        self.assertEqual(
            response.context["form"].instance,
            self.purchase_request,
        )

        self.assertEqual(
            response.context["title"],
            "Редактирование заявки",
        )

    def test_update_request(self):
        url = reverse(
            "purchase_requests:request_update",
            args=[self.purchase_request.pk],
        )

        old_slug = self.purchase_request.slug
        old_count = Request.objects.count()

        response = self.client.post(url, self.valid_data)

        self.assertEqual(response.status_code, 302)

        self.purchase_request.refresh_from_db()

        self.assertEqual(
            self.purchase_request.name,
            "Закупка оборудования",
        )

        self.assertEqual(self.purchase_request.amount, 300000)
        self.assertEqual(self.purchase_request.slug, old_slug)
        self.assertEqual(self.purchase_request.employee, self.employee)
        self.assertEqual(Request.objects.count(), old_count)

    def test_update_missing_request(self):
        response = self.client.get(
            reverse(
                "purchase_requests:request_update",
                args=[999999],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_update_with_approval_forbidden(self):
        Approval.objects.create(
            request=self.purchase_request,
            employee=self.employee,
        )

        url = reverse(
            "purchase_requests:request_update",
            args=[self.purchase_request.pk],
        )

        self.assertEqual(self.client.get(url).status_code, 404)

        response = self.client.post(url, self.valid_data)

        self.assertEqual(response.status_code, 404)

    def test_update_other_employee_request(self):
        self.client.force_login(self.other_user)

        url = reverse(
            "purchase_requests:request_update",
            args=[self.purchase_request.pk],
        )

        self.assertEqual(self.client.get(url).status_code, 404)

        response = self.client.post(url, self.valid_data)

        self.assertEqual(response.status_code, 404)

        self.purchase_request.refresh_from_db()

        self.assertEqual(self.purchase_request.amount, 20000)

    def test_cancel_request(self):
        url = reverse(
            "purchase_requests:request_cancel",
            args=[self.purchase_request.pk],
        )

        old_count = Request.objects.count()

        response = self.client.post(url)

        self.assertEqual(response.status_code, 302)

        self.purchase_request.refresh_from_db()

        self.assertEqual(
            self.purchase_request.status,
            Request.Status.CANCELLED,
        )

        self.assertEqual(Request.objects.count(), old_count)

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

    def test_cancel_get_not_allowed(self):
        response = self.client.get(
            reverse(
                "purchase_requests:request_cancel",
                args=[self.purchase_request.pk],
            )
        )

        self.assertEqual(response.status_code, 405)

        self.purchase_request.refresh_from_db()

        self.assertEqual(
            self.purchase_request.status,
            Request.Status.CREATED,
        )

    def test_cancel_other_employee_request(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse(
                "purchase_requests:request_cancel",
                args=[self.purchase_request.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

        self.purchase_request.refresh_from_db()

        self.assertEqual(
            self.purchase_request.status,
            Request.Status.CREATED,
        )

    def test_cancel_with_approval_forbidden(self):
        Approval.objects.create(
            request=self.purchase_request,
            employee=self.employee,
        )

        response = self.client.post(
            reverse(
                "purchase_requests:request_cancel",
                args=[self.purchase_request.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

        self.purchase_request.refresh_from_db()

        self.assertEqual(
            self.purchase_request.status,
            Request.Status.CREATED,
        )

    def test_invalid_filter(self):
        response = self.client.get(
            reverse("purchase_requests:requests"),
            {"min_amount": "abc"},
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "min_amount",
            response.context["form"].errors,
        )

    def test_anonymous_create_forbidden(self):
        self.client.logout()

        url = reverse("purchase_requests:request_create")

        response = self.client.get(url)

        self.assertRedirects(
            response,
            f"{reverse('homepage:login')}?next={url}",
        )

        old_count = Request.objects.count()

        response = self.client.post(url, self.valid_data)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Request.objects.count(), old_count)

    def test_user_without_employee(self):
        user = User.objects.create_user(
            username="unlinked_user",
            password="TestPassword789!",
        )

        self.client.force_login(user)

        old_count = Request.objects.count()

        response = self.client.post(
            reverse("purchase_requests:request_create"),
            self.valid_data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Request.objects.count(), old_count)

        self.assertIn(
            "Ваша учётная запись не связана с сотрудником.",
            response.context["form"].non_field_errors(),
        )

    def test_login_and_logout(self):
        self.client.logout()

        response = self.client.post(
            reverse("homepage:login"),
            {
                "username": "test_employee",
                "password": "TestPassword123!",
            },
        )

        self.assertRedirects(
            response,
            reverse("homepage:index"),
        )

        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(
            reverse("homepage:logout")
        )

        self.assertRedirects(
            response,
            reverse("homepage:index"),
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_csrf_protection(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)

        url = reverse("purchase_requests:request_create")

        old_count = Request.objects.count()

        response = client.post(url, self.valid_data)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Request.objects.count(), old_count)

        response = client.get(url)

        self.assertEqual(response.status_code, 200)

        token = client.cookies["csrftoken"].value

        response = client.post(
            url,
            {
                **self.valid_data,
                "csrfmiddlewaretoken": token,
            },
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            Request.objects.count(),
            old_count + 1,
        )

    def make_image(self, filename):
        buffer = BytesIO()

        image = Image.new("RGB", (10, 10), "white")
        image.save(buffer, format="PNG")

        return SimpleUploadedFile(
            filename,
            buffer.getvalue(),
            content_type="image/png",
        )

    def test_image_upload(self):
        with TemporaryDirectory() as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):

                data = {
                    **self.valid_data,
                    "image": self.make_image("test.png"),
                }

                response = self.client.post(
                    reverse("purchase_requests:request_create"),
                    data,
                )

                self.assertEqual(response.status_code, 302)

                created = Request.objects.latest("id")

                self.assertTrue(created.image)

                self.assertTrue(
                    created.image.storage.exists(
                        created.image.name
                    )
                )

                detail = self.client.get(
                    created.get_absolute_url()
                )

                self.assertEqual(detail.status_code, 200)

                self.assertContains(
                    detail,
                    created.image.url,
                )

    def test_image_update(self):
        with TemporaryDirectory() as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):

                url = reverse(
                    "purchase_requests:request_update",
                    args=[self.purchase_request.pk],
                )

                data = {
                    **self.valid_data,
                    "image": self.make_image("first.png"),
                }

                response = self.client.post(url, data)

                self.assertEqual(response.status_code, 302)

                self.purchase_request.refresh_from_db()

                old_image = self.purchase_request.image.name

                data = {
                    **self.valid_data,
                    "image": self.make_image("second.png"),
                }

                response = self.client.post(url, data)

                self.assertEqual(response.status_code, 302)

                self.purchase_request.refresh_from_db()

                self.assertNotEqual(
                    self.purchase_request.image.name,
                    old_image,
                )

                self.assertTrue(
                    self.purchase_request.image.storage.exists(
                        self.purchase_request.image.name
                    )
                )


class RequestAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="first")
        cls.other = User.objects.create_user(username="second")
        for user in (cls.user, cls.other):
            employee = Employee.objects.create(
                user=user, name=user.username, role="Сотрудник"
            )
            cls.item = Request.objects.create(
                employee=employee,
                name=user.username,
                amount=500,
                contractor="DNS",
            )
        cls.list_url = reverse("purchase_requests:requests")
        cls.detail = cls.item.get_absolute_url()
        cls.numeric = reverse(
            "purchase_requests:request_detail_by_id", args=[cls.item.pk]
        )
        cls.edit = reverse(
            "purchase_requests:request_update", args=[cls.item.pk]
        )
        cls.cancel = reverse(
            "purchase_requests:request_cancel", args=[cls.item.pk]
        )

    def test_guest(self):
        for url in (
            self.list_url,
            self.detail,
            self.numeric,
            self.edit,
            reverse("purchase_requests:request_create"),
            self.cancel,
        ):
            method = (
                self.client.post if url == self.cancel else self.client.get
            )
            self.assertRedirects(
                method(url), f"{reverse('homepage:login')}?next={url}"
            )
        for name in ("employees:employees", "purchase_requests:statistics"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_owner_scope(self):
        self.client.force_login(self.user)
        response = self.client.get(
            self.list_url,
            {
                "q": "DNS",
                "sort": "amount_desc",
                "employee": "second",
            },
        )
        self.assertNotIn("employee", response.context["form"].fields)
        self.assertEqual(
            [r.employee.user_id for r in response.context["requests"]],
            [self.user.pk],
        )
        for url in (self.detail, self.numeric, self.edit):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Request.Status.CREATED)
        self.client.force_login(self.other)
        self.assertRedirects(self.client.get(self.numeric), self.detail)

    def test_permissions(self):
        from django.contrib.auth.models import Group, Permission

        group = Group.objects.create(name="Менеджеры закупок")
        permissions = Permission.objects.filter(
            content_type__app_label="purchase_requests",
            content_type__model="request",
        )
        group.permissions.add(permissions.get(codename="view_request"))
        self.user.groups.add(group)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.assertEqual(self.client.get(self.edit).status_code, 404)
        group.permissions.add(permissions.get(codename="change_request"))
        page = self.client.get(self.list_url)
        self.assertContains(page, "Менеджер")
        self.assertContains(page, self.edit)
        self.assertNotContains(page, self.cancel)
        self.assertEqual(self.client.get(self.edit).status_code, 200)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        cancel = permissions.get(codename="cancel_request")
        self.user.user_permissions.add(cancel)
        self.assertContains(self.client.get(self.list_url), self.cancel)
        self.user.user_permissions.remove(cancel)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        group.permissions.add(cancel)
        self.user.groups.remove(group)
        self.assertNotContains(self.client.get(self.list_url), "Менеджер")
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        self.user.groups.add(group)
        self.assertRedirects(self.client.post(self.cancel), self.list_url)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Request.Status.CANCELLED)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)

    def test_admin_related_requests(self):
        admin = User.objects.create_superuser(username="admin")
        self.client.force_login(admin)
        page = self.client.get(
            reverse("admin:users_user_change", args=[self.other.pk])
        )
        self.assertContains(page, f"№{self.item.pk} {self.item.name}")
