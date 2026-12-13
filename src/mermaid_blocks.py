"""Preserve explicitly fenced Mermaid source while building reusable diagram cards."""
from html import escape

from markdown.extensions import Extension
from markdown.extensions.attr_list import get_attrs_and_remainder
from markdown.extensions.fenced_code import FencedBlockPreprocessor


class MermaidBlockPreprocessor(FencedBlockPreprocessor):
    def run(self, lines):
        def replace(match):
            language = match.group("lang") or ""
            if match.group("attrs"):
                attrs, remainder = get_attrs_and_remainder(match.group("attrs"))
                if remainder:
                    return match.group(0)
                _, classes, _ = self.handle_attrs(attrs)
                language = classes[0] if classes else ""
            if language.lower() != "mermaid":
                return match.group(0)

            source = escape(match.group("code"))
            card = f'''<figure class="mermaid-card">
  <div class="mermaid-toolbar">
    <span class="mermaid-label">Mermaid 图表</span>
    <div class="mermaid-actions">
      <button type="button" data-copy="markdown" hidden>复制 Markdown</button>
      <button type="button" data-copy="source" hidden>复制源码</button>
    </div>
  </div>
  <div class="mermaid-preview" hidden></div>
  <details class="mermaid-source" open>
    <summary>查看 Mermaid 源码</summary>
    <pre><code class="language-mermaid">{source}</code></pre>
  </details>
  <p class="mermaid-status" role="status" aria-live="polite"></p>
</figure>'''
            return "\n" + self.md.htmlStash.store(card) + "\n"

        # Match all fences, including ordinary ones, so nested Markdown examples
        # remain examples. Stash Mermaid before fenced_code/codehilite processes it.
        return self.FENCED_BLOCK_RE.sub(replace, "\n".join(lines)).split("\n")


class MermaidExtension(Extension):
    def extendMarkdown(self, md):
        md.preprocessors.register(
            MermaidBlockPreprocessor(md, {}), "mermaid_blocks", 26
        )
