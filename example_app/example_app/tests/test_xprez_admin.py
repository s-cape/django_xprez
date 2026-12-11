from django.test import TestCase, override_settings

from xprez.admin import XprezAdminMixin


class DummyAdmin(XprezAdminMixin):
    def xprez_allowed_modules(self, container=None):
        return [
            "xprez.VideoModule",
            "xprez.TextModule",
            "xprez.GalleryModule",
        ]


class XprezAddMenuModulesTest(TestCase):
    def test_follows_allowed_modules_order_when_add_menu_not_configured(self):
        admin = DummyAdmin()
        self.assertEqual(
            admin.xprez_add_menu_modules(),
            [
                "xprez.VideoModule",
                "xprez.TextModule",
                "xprez.GalleryModule",
            ],
        )

    @override_settings(
        XPREZ_MODULES_ADD_MENU=[
            "xprez.TextModule",
            "xprez.VideoModule",
            "xprez.GalleryModule",
        ],
    )
    def test_uses_explicit_add_menu_order_when_configured(self):
        admin = DummyAdmin()
        self.assertEqual(
            admin.xprez_add_menu_modules(),
            [
                "xprez.TextModule",
                "xprez.VideoModule",
                "xprez.GalleryModule",
            ],
        )

    @override_settings(
        XPREZ_MODULES_ADD_MENU=["xprez.TextModule", "xprez.MissingModule"],
    )
    def test_explicit_add_menu_filters_by_allowed(self):
        admin = DummyAdmin()
        self.assertEqual(
            admin.xprez_add_menu_modules(),
            ["xprez.TextModule"],
        )


class XprezModelFormPlainDataTest(TestCase):
    def test_plain_dict_updates_own_fields_and_keeps_sections(self):
        # django-xprez-mcp's record_update binds the admin form to a plain dict
        from django.contrib import admin
        from django.contrib.auth.models import User
        from django.test import RequestFactory

        from example_app.models import Page
        from example_app.tests.test_xprez_mcp import build_page

        page, section, text = build_page("About", "about")
        request = RequestFactory().post("/")
        request.user = User.objects.create_superuser("root")
        model_admin = admin.site._registry[Page]
        form_class = model_admin.get_form(request, page, change=True, fields=["title"])
        form = form_class(data={"title": "Renamed"}, instance=page)
        self.assertTrue(form.is_valid(), form.errors)
        model_admin.save_model(request, page, form, change=True)

        page.refresh_from_db()
        self.assertEqual(page.title, "Renamed")
        self.assertTrue(page.sections.filter(pk=section.pk).exists())
