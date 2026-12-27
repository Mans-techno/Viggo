from django import template
from django.utils.safestring import mark_safe

from pages.i18n import translate

register = template.Library()


@register.tag("t")
def do_t(parser, token):
    nodes = parser.parse(("endt",))
    parser.delete_first_token()
    return TNode(nodes)


class TNode(template.Node):
    """{% t %}Русский текст{% endt %} — текст на языке посетителя. Внутри только текст шаблона, без данных."""

    def __init__(self, nodes):
        self.nodes = nodes

    def render(self, context):
        return mark_safe(translate(self.nodes.render(context), context.get("LANG", "ru")))


@register.simple_tag(takes_context=True)
def tr(context, text):
    """{% tr s.name %} — перевод значения из кода (экранируется как обычно)."""
    return translate(text, context.get("LANG", "ru"))
