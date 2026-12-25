"""Markdown to HTML, following CommonMark and GitHub so pages look the same in both places."""

from __future__ import annotations

import html
import re
from collections.abc import Sequence

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from markdown_it.utils import EnvType, OptionsDict
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.lexers.special import TextLexer
from pygments.util import ClassNotFound

_FORMATTER = HtmlFormatter(cssclass="highlight", wrapcode=True)


def _slugify(text: str) -> str:
    """Return the heading id that GitHub would use."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def _plain_text(inline: Token) -> str:
    return "".join(
        " " if child.type == "softbreak" else child.content
        for child in inline.children or []
        if child.type in ("text", "code_inline", "softbreak")
    )


def _toc_html(headings: list[tuple[int, str, str]]) -> str:
    """Build nested lists from (level, id, text) headings."""
    out = ['<div class="toc">\n']
    open_levels: list[int] = []
    for level, slug, text in headings:
        while len(open_levels) > 1 and level < open_levels[-1]:
            out.append("</li>\n</ul>\n")
            open_levels.pop()
        if not open_levels or level > open_levels[-1]:
            out.append("<ul>\n")
            open_levels.append(level)
        else:
            out.append("</li>\n")
        out.append(f'<li><a href="#{html.escape(slug)}">{html.escape(text)}</a>')
    out.append("</li>\n</ul>\n" * len(open_levels))
    out.append("</div>\n")
    return "".join(out)


def _add_heading_links(state: StateCore) -> None:
    """Give each heading an id and a link to itself, and fill in [TOC] markers."""
    used: set[str] = set()
    headings: list[tuple[int, str, str]] = []
    markers: list[int] = []

    for index, token in enumerate(state.tokens):
        if token.type == "paragraph_open" and state.tokens[index + 1].content.strip() == "[TOC]":
            markers.append(index)
        if token.type != "heading_open":
            continue
        inline = state.tokens[index + 1]
        text = _plain_text(inline).strip()
        base = slug = _slugify(text)
        count = 0
        while slug in used:
            count += 1
            slug = f"{base}-{count}"
        used.add(slug)
        token.attrSet("id", slug)
        headings.append((int(token.tag[1:]), slug, text))

        link = Token("html_inline", "", 0)
        link.content = (
            f'<a class="flydocs-anchor" href="#{html.escape(slug)}" '
            'title="Permanent link" data-pagefind-ignore>#</a>'
        )
        inline.children = [*(inline.children or []), link]

    for index in reversed(markers):
        toc = Token("html_block", "", 0)
        toc.content = _toc_html(headings)
        state.tokens[index : index + 3] = [toc]


def _render_code(
    self: RendererHTML, tokens: Sequence[Token], idx: int, options: OptionsDict, env: EnvType
) -> str:
    language = tokens[idx].info.strip().split(maxsplit=1)
    try:
        lexer = get_lexer_by_name(language[0]) if language else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    return highlight(tokens[idx].content, lexer, _FORMATTER)


def create_renderer() -> MarkdownIt:
    """Return the Markdown renderer for documentation pages."""
    md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    md.core.ruler.push("heading_links", _add_heading_links)
    md.add_render_rule("fence", _render_code)
    md.add_render_rule("code_block", _render_code)
    return md
