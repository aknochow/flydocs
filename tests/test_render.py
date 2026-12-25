"""Tests for Markdown rendering."""

from __future__ import annotations

import re

import pytest

from flydocs.linker import rewrite_links
from flydocs.render import create_renderer


@pytest.fixture
def render():
    return create_renderer().render


class TestGitHubMarkdown:
    def test_code_block_inside_a_list_item(self, render):
        html = render("1. Pull a model:\n\n   ```bash\n   ollama pull x\n   ```\n\n2. Run it.\n")
        assert html.count("<ol>") == 1
        assert '<div class="highlight"><pre>' in html
        assert "```" not in html
        assert "<code>bash" not in html

    def test_two_space_nested_list(self, render):
        html = render("- a\n  - b\n- c\n")
        assert re.search(r"<li>a\s*<ul>\s*<li>b</li>\s*</ul>\s*</li>", html)

    def test_ordered_list_keeps_its_start_number(self, render):
        assert '<ol start="3">' in render("Text\n\n3. Third\n")

    def test_issue_number_at_line_start_is_not_a_heading(self, render):
        assert "<h1" not in render("See\n#445: the reason\n")

    def test_table(self, render):
        html = render("| A | B |\n|---|---|\n| `x \\| y` | 2 |\n")
        assert "<th>A</th>" in html
        assert "<code>x | y</code>" in html

    def test_raw_html_is_kept(self, render):
        assert "<details>" in render("<details>\n<summary>More</summary>\n\nText\n\n</details>\n")


class TestCode:
    def test_known_language_is_highlighted(self, render):
        assert '<span class="k">' in render("```python\nreturn 1\n```\n")

    @pytest.mark.parametrize("info", ["", "no-such-language", "text"])
    def test_other_code_is_escaped(self, render, info):
        html = render(f"```{info}\n<b>&\n```\n")
        assert "&lt;b&gt;&amp;" in html
        assert '<div class="highlight">' in html


class TestHeadings:
    def test_ids_match_github(self, render):
        html = render("## Remove `diagnose --ai` (now)\n\n## macOS / Linux\n")
        assert 'id="remove-diagnose---ai-now"' in html
        assert 'id="macos--linux"' in html

    def test_repeated_headings_get_unique_ids(self, render):
        html = render("## A\n\n## A\n\n## A 1\n\n## A\n")
        ids = re.findall(r'<h2 id="([^"]+)"', html)
        assert ids == ["a", "a-1", "a-1-1", "a-2"]

    def test_link_is_left_out_of_search(self, render):
        html = render("# Title\n")
        assert 'class="flydocs-anchor" href="#title"' in html
        assert "data-pagefind-ignore" in html

    def test_ids_do_not_leak_between_pages(self, render):
        assert render("# Same\n") == render("# Same\n")


class TestToc:
    def test_nested_and_balanced(self, render):
        html = render("[TOC]\n\n# T\n\n## A\n\n#### Deep\n\n## B & C\n\n# U\n")
        toc = html.split("</div>")[0]
        assert re.findall(r'href="#([^"]+)"', toc) == ["t", "a", "deep", "b--c", "u"]
        assert "B &amp; C" in toc
        for tag in ("ul", "li"):
            assert toc.count(f"<{tag}>") == toc.count(f"</{tag}>")

    def test_no_headings(self, render):
        assert render("[TOC]\n") == '<div class="toc">\n</div>\n'

    def test_marker_in_code_is_left_alone(self, render):
        assert "[TOC]" in render("Use `[TOC]` here.\n\n```\n[TOC]\n```\n")


def test_markdown_links_are_still_rewritten(render):
    html = rewrite_links(render("[Home](../index.md#top)\n"), "guides/a.md", "/base")
    assert 'href="/base/#top"' in html
