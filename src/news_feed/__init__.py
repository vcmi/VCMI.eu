import html
import re

import markdown
from mkdocs.plugins import BasePlugin

EXCERPT_SEPARATOR = "<!-- more -->"

class NewsFeedPlugin(BasePlugin):
    """Describes posts in the RSS feed by the text of their excerpt. Its headings repeat the title of the post"""

    def on_page_markdown(self, text, page, config, files):
        if page.file.src_uri.startswith("blog/posts/") and EXCERPT_SEPARATOR in text:
            excerpt = re.sub(r"^#.*$", "", text.split(EXCERPT_SEPARATOR)[0], flags=re.MULTILINE)
            description = html.unescape(re.sub(r"<[^>]*>", " ", markdown.markdown(excerpt)))
            page.meta.setdefault("rss", {})["feed_description"] = " ".join(description.split())
        return text
