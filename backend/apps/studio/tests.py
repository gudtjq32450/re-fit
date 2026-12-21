from django.contrib.auth import get_user_model
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase

from apps.catalog.models import Item
from apps.community.models import Post
from apps.studio.models import Design, Preset

User = get_user_model()


class RefitV1ApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("load_v1_data", stdout=open("/dev/null", "w"))
        cls.preset = Preset.objects.first()
        cls.alice = User.objects.create_user(username="alice", email="alice@refit.test", password="password123")
        cls.bob = User.objects.create_user(username="bob", email="bob@refit.test", password="password123")

    def test_auth_required_for_protected_endpoints(self):
        for url in [
            "/api/v1/catalog/items/",
            "/api/v1/studio/presets/",
            "/api/v1/designs/",
        ]:
            res = self.client.get(url)
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        res = self.client.post("/api/v1/sessions/", {}, format="json")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_signup_and_jwt_login(self):
        res = self.client.post(
            "/api/v1/auth/signup/",
            {"email": "new@refit.test", "nickname": "newbie", "password": "password123"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["nickname"], "newbie")

        tok = self.client.post(
            "/api/v1/auth/token/",
            {"email": "new@refit.test", "password": "password123"},
            format="json",
        )
        self.assertEqual(tok.status_code, status.HTTP_200_OK)
        self.assertIn("access", tok.data)

    def test_5_slot_limit_and_revision_conflict(self):
        self.client.force_authenticate(user=self.alice)
        ids = []
        for i in range(5):
            r = self.client.post(
                "/api/v1/designs/",
                {"name": f"D{i+1}", "preset_id": self.preset.id, "options": {"color": "navy", "size": "M"}},
                format="json",
            )
            self.assertEqual(r.status_code, status.HTTP_201_CREATED)
            self.assertEqual(r.data["slot"], i + 1)
            ids.append(r.data["id"])

        # 6th save must return 409 DESIGN_LIMIT
        r6 = self.client.post(
            "/api/v1/designs/",
            {"name": "D6", "preset_id": self.preset.id, "options": {}},
            format="json",
        )
        self.assertEqual(r6.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(r6.data["code"], "DESIGN_LIMIT")

        # Stale revision must return 409
        bad_patch = self.client.patch(
            f"/api/v1/designs/{ids[0]}/",
            {"revision": 99, "name": "Stale"},
            format="json",
        )
        self.assertEqual(bad_patch.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(bad_patch.data["code"], "REVISION_CONFLICT")

        # Valid patch increments revision
        ok_patch = self.client.patch(
            f"/api/v1/designs/{ids[0]}/",
            {"revision": 1, "options": {"color": "black"}},
            format="json",
        )
        self.assertEqual(ok_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_patch.data["revision"], 2)

        # Other user cannot modify design
        self.client.force_authenticate(user=self.bob)
        forbidden = self.client.patch(
            f"/api/v1/designs/{ids[0]}/",
            {"revision": 2, "name": "Hacked"},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

    def test_post_snapshot_independence_remix_views_and_likes(self):
        self.client.force_authenticate(user=self.alice)
        d = self.client.post(
            "/api/v1/designs/",
            {"name": "Orig", "preset_id": self.preset.id, "options": {"color": "navy", "size": "M"}},
            format="json",
        ).data

        # Publish with allow_remix=False
        p = self.client.post(
            "/api/v1/posts/",
            {"design_id": d["id"], "title": "My Post", "allow_remix": False},
            format="json",
        )
        self.assertEqual(p.status_code, status.HTTP_201_CREATED)
        post_id = p.data["post_id"]

        # Delete original design -> published snapshot must remain intact
        del_res = self.client.delete(f"/api/v1/designs/{d['id']}/")
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(Post.objects.filter(pk=post_id).exists())

        # Unauthenticated view count increments atomically
        self.client.force_authenticate(user=None)
        v1 = self.client.post(f"/api/v1/posts/{post_id}/view/")
        self.assertEqual(v1.status_code, status.HTTP_200_OK)
        self.assertEqual(v1.data["view_count"], 1)

        # Bob cannot remix when allow_remix=False
        self.client.force_authenticate(user=self.bob)
        rx = self.client.post(f"/api/v1/posts/{post_id}/remix/", {}, format="json")
        self.assertEqual(rx.status_code, status.HTTP_403_FORBIDDEN)

        # Idempotent likes
        l1 = self.client.put(f"/api/v1/posts/{post_id}/likes/")
        l2 = self.client.put(f"/api/v1/posts/{post_id}/likes/")
        self.assertEqual(l1.data["like_count"], 1)
        self.assertEqual(l2.data["like_count"], 1)
        l3 = self.client.delete(f"/api/v1/posts/{post_id}/likes/")
        self.assertEqual(l3.data["like_count"], 0)

    def test_preference_session_and_studio_edit_guardrail(self):
        self.client.force_authenticate(user=self.alice)
        s = self.client.post("/api/v1/sessions/", {}, format="json")
        self.assertEqual(s.status_code, status.HTTP_201_CREATED)
        sid = s.data["session_id"]
        self.assertEqual(len(s.data["candidates"]), 5)

        first_id = s.data["candidates"][0]["id"]
        c1 = self.client.post(f"/api/v1/sessions/{sid}/choices/", {"step": 1, "item_id": first_id}, format="json")
        self.assertFalse(c1.data["completed"])
        c2 = self.client.post(f"/api/v1/sessions/{sid}/choices/", {"step": 2, "item_id": c1.data["candidates"][0]["id"]}, format="json")
        c3 = self.client.post(f"/api/v1/sessions/{sid}/choices/", {"step": 3, "item_id": c2.data["candidates"][0]["id"]}, format="json")
        self.assertTrue(c3.data["completed"])
        self.assertEqual(len(c3.data["references"]), 3)

        # Guardrail blocks trademark brand
        blocked = self.client.post(
            "/api/v1/studio/edits/",
            {"draft": {"preset_id": self.preset.id, "color": "navy", "size": "M", "revision": 1}, "prompt": "나이키 로고 넣어줘"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid prompt edit returns patch
        ok = self.client.post(
            "/api/v1/studio/edits/",
            {"draft": {"preset_id": self.preset.id, "color": "navy", "size": "M", "revision": 2}, "prompt": "검은색으로 바꾸고 L로 키워줘"},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertEqual(ok.data["patch"], {"color": "black", "size": "L"})
