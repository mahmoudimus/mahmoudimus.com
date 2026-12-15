import re
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from xml.etree import ElementTree

from jinja2 import Environment, FileSystemLoader

from src.jinja_filters.covers import cover_art, featured_covers
from src.jinja_filters import covers


def post(slug, title="An example", content="<p>Example text</p>"):
    return SimpleNamespace(slug=slug, title=title, content=content)


class CoverTests(unittest.TestCase):
    def test_publish_rotation_and_backfill(self):
        with TemporaryDirectory() as directory:
            def article(name, suffix=".md"):
                item = post(name)
                item.source_path = Path(directory) / (name + suffix)
                item.source_path.write_text(
                    "Title\n#####\n:date: 2026-01-01\n\nBody\n" if suffix == ".rst"
                    else "+++\nDate: 2026-01-01\n+++\nBody\n"
                )
                return item

            older = article("older", ".rst")
            dji = article("decrypting-dji-assistant-logs")
            dji.cover = "echo-blue"
            newest = article("next")
            row = [newest, dji, older]
            covers.assign_covers(row, persist=False)
            self.assertEqual(newest.cover, "orbits-green")
            self.assertNotIn("Cover:", newest.source_path.read_text())
            newest = article("next")
            older = article("older", ".rst")
            row = [newest, dji, older]
            covers.assign_covers(row, persist=True)
            self.assertIn("Cover: orbits-green\n+++", newest.source_path.read_text())
            self.assertIn(":cover: current-peach\n\nBody", older.source_path.read_text())
            saved = newest.source_path.read_bytes()
            row.insert(1, article("backdated"))
            row.insert(0, article("later"))
            covers.assign_covers(row, persist=True)
            self.assertEqual(row[0].cover, "current-peach")
            self.assertEqual(newest.source_path.read_bytes(), saved)
            self.assertEqual([card["style"] for card in featured_covers(row)],
                             ["current", "orbits", "current"])

    def test_featured_cards_resolve_collisions_without_displacing_unique_choices(self):
        root = Path(__file__).resolve().parents[1] / "src/themes/zed/templates"
        env = Environment(loader=FileSystemLoader(root))
        env.filters.update(cover_art=cover_art, featured_covers=featured_covers,
                           seedint=str, domain=str)
        render = env.get_template("_macros.html").module.feature_cards
        posts = [post(slug) for slug in (
            "decrypting-dji-assistant-logs", "deobfuscating-rhadamanthys",
            "retiring-my-git-subrepo-fork-for-copybara",
        )]
        for article in posts:
            article.date = date(2026, 12, 15)
        for count in range(4):
            html = render(posts[:count])
            styles = re.findall(r'data-style="(\w+)"', html)
            colors = re.findall(r'<rect width="800" height="450" fill="(#[\da-f]+)"', html)
            self.assertEqual(len(set(styles)), count)
            self.assertEqual(len(set(colors)), count)
        self.assertEqual(styles, ["echo", "current", "orbits"])
        self.assertEqual(colors, ["#123ed9", "#ffe5cf", "#142920"])

    def test_choice_is_per_slug_and_independent_of_edits(self):
        def choice(article):
            art = cover_art(article)
            return art["style"], art["palette"]

        choices = set()
        for i in range(100):
            slug = f"entry-{i}"
            original = choice(post(slug))
            self.assertEqual(original, choice(post(slug, "New title", "<p>Rewrite</p>")))
            choices.add(original)
        self.assertEqual(len(choices), 9)

    def test_terms_use_prose_and_title_but_ignore_code_listings(self):
        content = ("<pre>noise " + "noise " * 50 + "</pre><script>noise</script>"
                   "<p>The <code>Hex-Rays</code> function and the function.</p>")
        art = cover_art(post("sample", "Teaching Hex-Rays", content))
        self.assertEqual(art["key"], "Hex-Rays")
        self.assertEqual(art["caption"], "FUNCTION")

    def test_sparse_post(self):
        self.assertEqual(cover_art(post("a", "Orbit", ""))["key"], "Orbit")
        self.assertEqual(cover_art(post("b", "?!", ""))["key"], "Notes")

    def test_svg_templates_render_and_reference_local_paths(self):
        root = Path(__file__).resolve().parents[1] / "src/themes/zed/templates"
        env = Environment(loader=FileSystemLoader(root))
        env.filters["cover_art"] = cover_art
        render = env.get_template("_cover.html").module.cover
        styles = set()
        for i in range(20):
            article = post(f"entry-{i}", "O'Brien", "<p>O'Brien &amp; friends</p>")
            svg = ElementTree.fromstring(render(article))
            styles.add(svg.get("data-style"))
            paths = {path.get("id") for path in svg.iter("path")}
            for label in svg.iter("textPath"):
                self.assertIn(label.get("href")[1:], paths)
                self.assertTrue(label.text)
            self.assertIn("O'Brien", "".join(svg.itertext()))
        self.assertEqual(styles, {"echo", "orbits", "current"})
