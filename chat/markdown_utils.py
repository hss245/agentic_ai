from __future__ import annotations
import bleach
import markdown as md

_MD_EXTENSIONS = ["extra", "sane_lists", "nl2br"]

ALLOWED_TAGS = [
    "p", "br", "strong", "em", "u", "s", "del", "ins",
    "ul", "ol", "li",
    "h1", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "hr",
    "code", "pre",
    "a",
    "table", "thead", "tbody", "tr", "th", "td",
    "span", "div",
]

ALLOWED_ATTRS = {
    "a": ["href", "title", "rel", "target"],
    "code": ["class"],
    "pre":  ["class"],
    "th":   ["align"],
    "td":   ["align"],
    "span": ["class"],
    "div":  ["class"],
}

ALLOWED_PROTOCOLS = ["http", "https", "mailto"]

def render_markdown(text: str) -> str:
    if not text:
        return ""
    try:
        html = md.markdown(text, extensions=_MD_EXTENSIONS, output_format="html5")
    except Exception:
        from django.utils.html import escape
        return escape(text).replace("\n", "<br>")
    cleaned = bleach.clean(html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS, protocols=ALLOWED_PROTOCOLS, strip=True,)
    cleaned = bleach.linkify(
        cleaned,
        callbacks=[lambda attrs, new=False: {**attrs, (None, "target"): "_blank", (None, "rel"): "noopener noreferrer"}],
        skip_tags=["pre", "code"],
    )
    return cleaned