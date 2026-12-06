from django import template

from infrastructure.messages import translate

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, key: str) -> str:
    locale = context.get("locale", "ru")
    return translate(locale, key)
