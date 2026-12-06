from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from example_app.models import Page
from xprez.models import NumbersModule, Section, TextModule


def _setup_user_and_login(client):
    User = get_user_model()
    User.objects.create_user(
        username="staff", password="pass", is_staff=True, is_superuser=True
    )
    client.login(username="staff", password="pass")


class AddViewTest(TestCase):
    def setUp(self):
        _setup_user_and_login(self.client)
        self.page = Page.objects.create(title="Test Page", slug="test-page")

    def test_empty_section_creates_section_without_modules(self):
        url = reverse("admin:page_add", args=[self.page.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        section = Section.objects.get(container=self.page)
        self.assertEqual(section.modules.count(), 0)
        self.assertIn(section.instance_key, response.json()[0]["html"])

    def test_section_with_module_creates_both(self):
        url = reverse("admin:page_add", args=[self.page.pk, "xprez.TextModule"])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        section = Section.objects.get(container=self.page)
        self.assertEqual(section.modules.count(), 1)
        self.assertIsInstance(section.modules.first().polymorph, TextModule)

    def test_module_in_existing_section_creates_module_only(self):
        section = Section.objects.create(container=self.page, position=0, saved=True)
        url = reverse(
            "admin:page_add", args=[self.page.pk, section.pk, "xprez.TextModule"]
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Section.objects.filter(container=self.page).count(), 1)
        self.assertEqual(section.modules.count(), 1)

    def test_unknown_content_type_returns_404(self):
        url = reverse("admin:page_add", args=[self.page.pk, "xprez.NoSuchModule"])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_unknown_container_returns_404(self):
        url = reverse("admin:page_add", args=[99999])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_requires_staff(self):
        self.client.logout()
        url = reverse("admin:page_add", args=[self.page.pk])
        self.assertIn(self.client.get(url).status_code, (302, 403))


class CssVariablesTest(TestCase):
    def setUp(self):
        self.page = Page.objects.create(title="Test Page", slug="test-page")

    def test_background_color(self):
        section = Section.objects.create(
            container=self.page, saved=True, background_color="#eee"
        )
        self.assertIn(
            "--x-section-background-color: #eee", section.render_css_variables()
        )

    def test_value_cannot_end_the_style_tag(self):
        section = Section.objects.create(
            container=self.page,
            saved=True,
            background_color="</style><script>x()</script>",
        )
        css = section.render_css_variables()
        self.assertNotIn("script", css)
        self.assertNotIn("background-color", css)
        self.assertEqual(css.count("</style>"), 1)


class SectionGapTest(TestCase):
    def setUp(self):
        self.page = Page.objects.create(title="Test Page", slug="test-page")
        self.section = Section.objects.create(container=self.page, saved=True)

    def test_default_gap_y_follows_gap(self):
        config = self.section.build_config(0)
        self.assertEqual(config.gap_y_choice, config.gap_choice)
        css = config.get_css_variables()
        self.assertEqual(css["gap-y"], css["gap"])

    def test_default_gap_y_follows_overridden_gap_setting(self):
        with self.settings(
            XPREZ_DEFAULTS={"section_config": {"default": {"gap_choice": "large"}}}
        ):
            config = self.section.build_config(0)
        self.assertEqual(config.gap_y_choice, "large")

    def test_separate_gap_y(self):
        config, _ = self.section.get_or_create_config(0)
        config.saved = True
        config.gap_choice = "small"
        config.gap_y_choice = "custom"
        config.gap_y_custom = 7
        config.save()
        css = Section.objects.get(pk=self.section.pk).render_css_variables()
        self.assertIn("--x-gap: 20px", css)
        self.assertIn("--x-gap-y: 7px", css)


class NumbersModuleTest(TestCase):
    def setUp(self):
        page = Page.objects.create(title="Test Page", slug="test-page")
        section = Section.objects.create(container=page, saved=True)
        self.module = NumbersModule.objects.create(section=section, saved=True)
        self.item = self.module.items.get()
        self.item.number = 1234567

    def test_thousands_separator_default_on(self):
        self.assertEqual(self.item.number_display(), "1,234,567")

    def test_thousands_separator_off(self):
        self.item.thousands_separator = False
        self.assertEqual(self.item.number_display(), "1234567")

    def test_caption_align_default_right(self):
        self.assertEqual(self.module.get_css_variables()["caption-align"], "right")

    def test_caption_align(self):
        self.module.caption_align = "center"
        self.assertEqual(self.module.get_css_variables()["caption-align"], "center")

    def test_item_form_format_select(self):
        form_class = self.module.get_admin_item_form_class(self.item)
        self.assertEqual(form_class.__name__, "NumbersItemForm")
        for raw, expected in (
            ("False", False),
            ("True", True),
            ("false", False),
            ("true", True),
            (False, False),
            (True, True),
        ):
            form = form_class(
                None,
                instance=self.item,
                data={
                    "number": "1234567",
                    "caption": "",
                    "suffix": "",
                    "thousands_separator": raw,
                },
            )
            self.assertTrue(form.is_valid(), form.errors)
            self.assertIs(form.save(commit=False).thousands_separator, expected)

    def test_item_form_format_select_renders_saved_value(self):
        self.item.thousands_separator = False
        form_class = self.module.get_admin_item_form_class(self.item)
        html = str(form_class(None, instance=self.item)["thousands_separator"])
        self.assertIn('<option value="False" selected>1000</option>', html)
