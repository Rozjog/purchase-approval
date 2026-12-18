from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from django.test import TestCase
from django.urls import reverse

from .models import User


class UserTests(TestCase):
    def setUp(self):
        self.data = {
            "username": "alex",
            "display_name": "Алексей",
            "email": "alex@example.com",
            "password1": "Strong-test-4215",
            "password2": "Strong-test-4215",
        }

    def test_registration_login_and_profile(self):
        url = reverse("users:register")
        bad = self.client.post(url, {**self.data, "password2": "wrong"})
        self.assertIn("password2", bad.context["form"].errors)
        self.assertFalse(User.objects.exists())
        self.assertRedirects(
            self.client.post(url, self.data), reverse("users:register_done")
        )
        user = User.objects.get(username="alex")
        self.assertTrue(user.check_password(self.data["password1"]))
        duplicate = self.client.post(
            url,
            {
                **self.data,
                "username": "bob",
                "email": "ALEX@example.com",
            },
        )
        self.assertIn("email", duplicate.context["form"].errors)
        login = reverse("homepage:login")
        bad = self.client.post(login, {"username": "alex", "password": "bad"})
        self.assertContains(bad, "Неверное имя пользователя или пароль.")
        profile = reverse("users:profile")
        self.assertRedirects(
            self.client.get(profile), f"{login}?next={profile}"
        )
        self.assertRedirects(
            self.client.post(
                login,
                {
                    "username": "alex",
                    "password": self.data["password1"],
                    "next": profile,
                },
            ),
            profile,
        )
        self.assertRedirects(
            self.client.post(
                profile,
                {
                    "display_name": "Александр",
                    "email": "new@example.com",
                    "username": "changed",
                },
            ),
            profile,
        )
        user.refresh_from_db()
        self.assertEqual(user.username, "alex")
        self.assertEqual(user.display_name, "Александр")
        self.assertEqual(user.email, "new@example.com")

    def test_password_change_and_reset(self):
        user = User.objects.create_user(
            "alex", self.data["email"], self.data["password1"]
        )
        self.client.force_login(user)
        changed = "Change-2458-example"
        response = self.client.post(
            reverse("users:password_change"),
            {
                "old_password": self.data["password1"],
                "new_password1": changed,
                "new_password2": changed,
            },
        )
        self.assertRedirects(response, reverse("users:password_change_done"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(changed))
        self.client.logout()
        with TemporaryDirectory() as directory, self.settings(
            EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend",
            EMAIL_FILE_PATH=directory,
        ):
            url = reverse("users:password_reset")
            done = reverse("users:password_reset_done")
            unknown = self.client.post(url, {"email": "unknown@example.com"})
            self.assertRedirects(unknown, done)
            self.assertFalse(list(Path(directory).iterdir()))
            self.assertRedirects(
                self.client.post(url, {"email": user.email}), done
            )
            (message,) = Path(directory).iterdir()
            mail = BytesParser(policy=policy.default).parsebytes(
                message.read_bytes()
            )
            link = next(
                line
                for line in mail.get_content().splitlines()
                if line.startswith("http")
            )
        path = urlsplit(link).path
        form = self.client.get(path, follow=True)
        self.assertTrue(form.context["validlink"])
        password = "Reset-4567-example"
        result = self.client.post(
            form.request["PATH_INFO"],
            {
                "new_password1": password,
                "new_password2": password,
            },
        )
        self.assertRedirects(result, reverse("users:password_reset_complete"))
        self.assertFalse(
            self.client.get(path, follow=True).context["validlink"]
        )
        self.assertTrue(self.client.login(username="alex", password=password))
