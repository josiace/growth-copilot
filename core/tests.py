from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from django.urls import reverse

import json, os, re

from .models import Article, Click, Conversion, Post, Project

UTM_PAGE = "utm_source=growth-page&amp;utm_medium=referral&amp;utm_campaign=growth-copilot"
UTM_BLOG = "utm_source=growth-blog&amp;utm_medium=referral&amp;utm_campaign=growth-copilot"


class TrackedLinksTests(TestCase):
    def setUp(self):
        self.p = Project.objects.create(name="Sunu", description="Ce que fait Sunu", audience="Tous",
                                        url="https://sunu.example.com")
        self.empty = Project.objects.create(name="Vide", description="Desc", audience="Tous", url="")

    def test_landing_bouton_utm(self):
        r = self.client.get(reverse("landing", args=[self.p.pk]))
        self.assertContains(r, "Visiter Sunu")
        self.assertContains(r, f"https://sunu.example.com?{UTM_PAGE}")

    def test_landing_utm_content_code_valide(self):
        post = Post.objects.create(project=self.p, channel="whatsapp", text="t", scheduled_for="2025-01-01")
        r = self.client.get(reverse("landing", args=[self.p.pk]) + "?utm_content=" + post.code)
        self.assertContains(r, f"https://sunu.example.com?{UTM_PAGE}&amp;utm_content={post.code}")

    def test_landing_utm_content_code_invalide(self):
        r = self.client.get(reverse("landing", args=[self.p.pk]) + "?utm_content=nope")
        self.assertContains(r, f"https://sunu.example.com?{UTM_PAGE}")
        self.assertNotContains(r, "utm_content=nope")

    def test_landing_url_avec_query(self):
        self.p.url = "https://sunu.example.com/?lang=fr"
        self.p.save()
        r = self.client.get(reverse("landing", args=[self.p.pk]))
        self.assertContains(r, f"https://sunu.example.com/?lang=fr&amp;{UTM_PAGE}")

    def test_landing_url_vide(self):
        r = self.client.get(reverse("landing", args=[self.empty.pk]))
        self.assertNotContains(r, "Visiter")

    def test_landing_post_lead_avec_src_valide(self):
        post = Post.objects.create(project=self.p, channel="whatsapp", text="t", scheduled_for="2025-01-01")
        r = self.client.post(reverse("landing", args=[self.p.pk]), {"name": "Ali", "phone": "+22370000000", "src": post.code})
        self.assertContains(r, "Merci Ali")
        lead = self.p.lead_set.get()
        self.assertEqual(lead.post, post)
        self.assertEqual(self.p.conversion_set.get().kind, "lead")

    def test_article_bouton_utm(self):
        Article.objects.create(project=self.p, title="Titre", slug="titre", body="Corps", published=True)
        r = self.client.get(reverse("blog_article", args=[self.p.pk, "titre"]))
        self.assertContains(r, f"https://sunu.example.com?{UTM_BLOG}")

    def test_article_url_vide_revient_landing(self):
        Article.objects.create(project=self.empty, title="Titre", slug="titre-vide", body="Corps", published=True)
        r = self.client.get(reverse("blog_article", args=[self.empty.pk, "titre-vide"]))
        self.assertContains(r, "En savoir plus")
        self.assertContains(r, f'href="{reverse("landing", args=[self.empty.pk])}"')

    def test_blog_index_bouton_utm(self):
        r = self.client.get(reverse("blog_index", args=[self.p.pk]))
        self.assertContains(r, f"https://sunu.example.com?{UTM_BLOG}")

    def test_blog_index_url_vide_revient_landing(self):
        r = self.client.get(reverse("blog_index", args=[self.empty.pk]))
        self.assertContains(r, f'href="{reverse("landing", args=[self.empty.pk])}"')


class ReferralTests(TestCase):
    def setUp(self):
        self.p = Project.objects.create(name="Sunu", description="Desc", audience="Tous", url="https://sunu.example.com")

    def _inscription(self):
        return self.client.post(reverse("landing", args=[self.p.pk]), {"name": "Ali", "phone": "+22370000000"})

    def test_parrainage_active_affiche_le_bloc(self):
        self.p.referral_enabled = True
        self.p.save()
        r = self._inscription()
        self.assertContains(r, "Merci Ali")
        self.assertContains(r, "Parraine tes proches")
        self.assertContains(r, f"ref={self.p.lead_set.get().code}")
        self.assertContains(r, "Partager sur WhatsApp")

    def test_parrainage_desactive_masque_le_bloc(self):
        r = self._inscription()
        self.assertContains(r, "Merci Ali")
        self.assertNotContains(r, "Parraine tes proches")
        self.assertNotContains(r, "Partager sur WhatsApp")


class DesignRegressionTests(TestCase):
    def setUp(self):
        self.p = Project.objects.create(name="Sunu", description="Desc", audience="Tous", url="https://sunu.example.com")
        post = Post.objects.create(project=self.p, channel="whatsapp", text="t", scheduled_for="2025-01-01", status="published")
        Click.objects.create(post=post)
        Conversion.objects.create(project=self.p, post=post, kind="order", value=5000)

    def test_results_donnees_graphiques(self):
        r = self.client.get(reverse("results", args=[self.p.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "id=\"chart-line\"")
        m = re.search(r'<script id="chart-data" type="application/json">(.*?)</script>', r.content.decode(), re.S)
        self.assertIsNotNone(m)
        data = json.loads(m.group(1))
        self.assertEqual(len(data["clicks"]), 7)
        self.assertEqual(sum(data["clicks"]), 1)
        self.assertIn("svgLineChart", r.content.decode())
        self.assertNotIn("'none')\"", r.content.decode())

    def test_calendrier_attribut_style_unique(self):
        Post.objects.create(project=self.p, channel="whatsapp", text="t", scheduled_for=timezone.localdate(), status="published")
        r = self.client.get(reverse("calendar", args=[self.p.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "background:#eef1f6;box-shadow:0 0 0 2px #f2b632;")
        self.assertNotContains(r, 'style="background:#eef1f6" style=')

    def test_today_points_regularite(self):
        r = self.client.get(reverse("today", args=[self.p.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "dot-now")
        self.assertNotContains(r, "box-shadow:0 0 0 2px #f2b632,0 0 0 4px #fff{%")

class PwaTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        call_command("collectstatic", interactive=False, verbosity=0, clear=True)

    def test_page_accueil_installe_l_app(self):
        r = self.client.get(reverse("home"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'rel="manifest"')
        self.assertContains(r, 'rel="apple-touch-icon"')
        self.assertContains(r, "serviceWorker")

    def test_manifeste_valide(self):
        r = self.client.get("/static/manifest.webmanifest")
        self.assertEqual(r.status_code, 200)
        m = json.loads(b"".join(r.streaming_content).decode())
        self.assertEqual(m["name"], "Growth Copilot")
        self.assertEqual(m["display"], "standalone")
        self.assertEqual(m["theme_color"], "#141b34")
        self.assertTrue(all(i["src"].startswith("/static/icons/") for i in m["icons"]))

    def test_fichiers_pwa_sertis(self):
        for url, attendu in [("/static/sw.js", b"caches.open"), ("/static/offline.html", "hors ligne".encode()),
                             ("/static/icons/icon-192.png", b"PNG"), ("/static/icons/icon-512.png", b"PNG"),
                             ("/static/icons/icon-maskable-512.png", b"PNG"), ("/static/icons/apple-touch-icon.png", b"PNG")]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            content = b"".join(r.streaming_content) if hasattr(r, "streaming_content") else r.content
            self.assertIn(attendu, content, url)

    def test_pages_publiques_declarent_le_theme(self):
        p = Project.objects.create(name="Sunu", description="Desc", audience="Tous", url="https://sunu.example.com")
        r = self.client.get(reverse("landing", args=[p.pk]))
        self.assertContains(r, 'name="theme-color"')
        self.assertContains(r, "/static/manifest.webmanifest")

    def test_service_worker_sert_a_la_racine(self):
        r = self.client.get("/sw.js")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "text/javascript")
        self.assertEqual(r["Service-Worker-Allowed"], "/")
        self.assertIn(b"caches.open", b"".join(r.streaming_content) if hasattr(r, "streaming_content") else r.content)

    def test_page_accueil_enregistre_le_sw_racine(self):
        r = self.client.get(reverse("home"))
        self.assertContains(r, "serviceWorker.register('/sw.js')")

    def test_service_worker_public_meme_avec_mot_de_passe(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {"APP_PASSWORD": "secret"}):
            r = self.client.get("/sw.js")
        self.assertEqual(r.status_code, 200)

class AdminLinkTests(TestCase):
    def test_bouton_admin_pour_superuser(self):
        from django.contrib.auth.models import User
        User.objects.create_superuser("boss", "boss@example.com", "motdepasse-fort")
        self.client.force_login(User.objects.get(username="boss"))
        r = self.client.get(reverse("home"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Administration (super admin)")
        self.assertContains(r, 'href="/admin/"')

    def test_pas_de_bouton_admin_sans_compte_staff(self):
        r = self.client.get(reverse("home"))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "Administration (super admin)")

    def test_admin_enregistre_tous_les_modeles(self):
        from django.contrib import admin
        from .models import Article, Conversion, Click, Lead, Post, Project, Promo, Setting
        for m in (Project, Post, Click, Conversion, Lead, Promo, Article, Setting):
            self.assertIn(m, admin.site._registry)

    def test_page_connexion_admin(self):
        r = self.client.get("/admin/login/")
        self.assertEqual(r.status_code, 200)
