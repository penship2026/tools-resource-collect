"""设置页配置与 Pages 隔离的离线回归。"""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "collector"))

import generate  # noqa: E402
import git_sync  # noqa: E402
import settings_store  # noqa: E402


class SettingsStoreTest(unittest.TestCase):
    def test_reserved_sections_cannot_be_removed(self):
        sections = generate.load_sections_yaml()
        with self.assertRaises(ValueError):
            settings_store.normalize_sections([s for s in sections if s["id"] != "k12"])

    def test_keyword_counts_are_enforced(self):
        sections = generate.load_sections_yaml()
        with self.assertRaises(ValueError):
            settings_store.normalize_topics([{
                "id": "bad", "section": "tools", "title": "坏主题",
                "must_keywords": ["a", "b", "c", "d", "e"],
                "channels": ["bilibili"],
            }], sections)

    def test_dump_round_trip(self):
        sections = generate.load_sections_yaml()
        topics = generate.load_topics_yaml(generate.TOPICS_FILE)
        tmp = tempfile.mkdtemp(prefix="jiye-settings-")
        sp = os.path.join(tmp, "sections.yml")
        tp = os.path.join(tmp, "topics.yml")
        with open(sp, "w", encoding="utf-8") as fh:
            fh.write(settings_store.dump_sections(sections))
        with open(tp, "w", encoding="utf-8") as fh:
            fh.write(settings_store.dump_topics(topics))
        got_sections = generate.load_sections_yaml(sp)
        got_topics = generate.load_topics_yaml(tp, sections_path=sp)
        self.assertEqual(len(got_sections), len(sections))
        self.assertEqual(len(got_topics), len(topics))
        self.assertEqual(got_topics[0]["must_keywords"], topics[0]["must_keywords"])

    def test_merge_section_preserves_reserved_age(self):
        sections = generate.load_sections_yaml()
        merged, _ = settings_store.merge_section(sections, "infant-care", {
            "title": "婴幼儿照护", "description": "0–3 岁照护",
        })
        item = next(s for s in merged if s["id"] == "infant-care")
        self.assertEqual(item["title"], "婴幼儿照护")
        self.assertEqual((item["age_min_months"], item["age_max_months"]), (0, 36))
        self.assertEqual(len(merged), len(sections))

    def test_merge_topic_updates_fields_without_losing_section(self):
        sections = generate.load_sections_yaml()
        topics = generate.load_topics_yaml(generate.TOPICS_FILE)
        merged = settings_store.merge_topic(topics, "daily-website", {
            "title": "每天一个网站",
            "any_keywords": ["网站", "工具"],
            "channels": ["bilibili", "wechat"],
        })
        item = next(t for t in merged if t["id"] == "daily-website")
        self.assertEqual(item["section"], "tools")
        self.assertEqual(item["title"], "每天一个网站")
        self.assertEqual(item["any_keywords"], ["网站", "工具"])
        self.assertEqual(item["channels"], ["bilibili", "wechat"])

    def test_merge_can_create_section_and_topic(self):
        sections = generate.load_sections_yaml()
        created_sections, _ = settings_store.merge_section(sections, "coding", {
            "title": "编程启蒙", "description": "全龄编程与计算思维",
            "order": 8, "enabled": True,
        })
        self.assertEqual(len(created_sections), len(sections) + 1)
        item = next(s for s in created_sections if s["id"] == "coding")
        self.assertEqual(item["title"], "编程启蒙")
        self.assertIsNone(item["age_min_months"])

        topics = generate.load_topics_yaml(generate.TOPICS_FILE)
        created_topics = settings_store.merge_topic(topics, "coding-kids", {
            "section": "coding", "title": "少儿编程",
            "must_keywords": ["少儿编程"], "any_keywords": [],
            "channels": ["bilibili", "xhs"], "enabled": True,
        })
        topic = next(t for t in created_topics if t["id"] == "coding-kids")
        self.assertEqual(topic["section"], "coding")
        self.assertEqual(topic["channels"], ["bilibili", "xhs"])

    def test_git_path_whitelist(self):
        self.assertTrue(git_sync._allowed("assets/data/index.js"))
        self.assertTrue(git_sync._allowed("assets/data/collections/daily-website.js"))
        self.assertFalse(git_sync._allowed("collector/server.py"))
        self.assertFalse(git_sync._allowed("docs/PLAN.md"))


class SettingsSaveSyncTest(unittest.TestCase):
    """保存板块/主题后必须同步 sections.js,否则 verify 必报「注册表不一致」。

    以前 save_* 只写 yml 不刷新 sections.js,任何改到板块字段的保存都会 400,
    但 yml 已经落盘(半写)。这里用临时数据目录复现并锁住修复。
    """

    PATCH_NAMES = ("SECTIONS_FILE", "TOPICS_FILE", "SECTIONS_JS", "INDEX_JS",
                   "COLLECTIONS_DIR", "SITE_JS", "BACKUP_DIR")

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jiye-save-")
        self.real = {name: getattr(generate, name) for name in self.PATCH_NAMES}
        os.makedirs(os.path.join(self.tmp, "collections"), exist_ok=True)
        shutil.copyfile(self.real["SECTIONS_FILE"], os.path.join(self.tmp, "sections.yml"))
        shutil.copyfile(self.real["TOPICS_FILE"], os.path.join(self.tmp, "topics.yml"))
        with open(os.path.join(self.tmp, "index.js"), "w", encoding="utf-8") as fh:
            fh.write("window.COLLECTION_INDEX = [];\n")
        generate.SECTIONS_FILE = os.path.join(self.tmp, "sections.yml")
        generate.TOPICS_FILE = os.path.join(self.tmp, "topics.yml")
        generate.SECTIONS_JS = os.path.join(self.tmp, "sections.js")
        generate.INDEX_JS = os.path.join(self.tmp, "index.js")
        generate.COLLECTIONS_DIR = os.path.join(self.tmp, "collections")
        generate.SITE_JS = os.path.join(self.tmp, "site.js")  # 不存在 → 跳过站点配置比对
        generate.BACKUP_DIR = os.path.join(self.tmp, "backups")
        # 先把注册表与配置对齐,模拟正常站点
        generate.sync_sections_registry()

    def tearDown(self):
        for name, value in self.real.items():
            setattr(generate, name, value)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_initial_state_verifies(self):
        self.assertTrue(generate.verify_data(log=lambda *a: None)["ok"])

    def test_save_new_section_syncs_registry(self):
        before = [s["id"] for s in generate.read_sections_js()]
        res = settings_store.save_section("coding-kids", {
            "title": "编程启蒙", "description": "全龄编程与计算思维",
            "order": 99, "enabled": True,
        })
        self.assertTrue(res["verify"]["ok"])
        after = [s["id"] for s in generate.read_sections_js()]
        self.assertIn("coding-kids", after)
        self.assertEqual(len(after), len(before) + 1)
        self.assertTrue(generate.verify_data(log=lambda *a: None)["ok"])

    def test_save_section_toggle_syncs_enabled(self):
        res = settings_store.save_section("humanities", {"enabled": False})
        self.assertTrue(res["verify"]["ok"])
        got = next(s for s in generate.read_sections_js() if s["id"] == "humanities")
        self.assertFalse(got["enabled"])
        self.assertTrue(generate.verify_data(log=lambda *a: None)["ok"])

    def test_save_topic_heals_registry_drift(self):
        # 人为制造历史漂移:注册表里少一项
        payload = [s for s in generate.read_sections_js() if s["id"] != "humanities"]
        with open(generate.SECTIONS_JS, "w", encoding="utf-8") as fh:
            fh.write("window.SECTIONS = %s;\n" % json.dumps(payload, ensure_ascii=False))
        self.assertFalse(generate.verify_data(log=lambda *a: None)["ok"])
        res = settings_store.save_topic("daily-website", {"title": "每天一个网站"})
        self.assertTrue(res["verify"]["ok"])
        self.assertIn("humanities", [s["id"] for s in generate.read_sections_js()])


class PagesArtifactTest(unittest.TestCase):
    def test_pages_workflow_excludes_collector(self):
        path = os.path.join(ROOT, ".github", "workflows", "pages.yml")
        text = open(path, encoding="utf-8").read()
        self.assertIn("upload-pages-artifact", text)
        self.assertIn("rm -rf _site/collector", text)
        self.assertIn("_site/topics.yml", text)
        self.assertIn("cp -R assets/. _site/assets/", text)
        self.assertIn("mine-io.html", text)


if __name__ == "__main__":
    unittest.main()
