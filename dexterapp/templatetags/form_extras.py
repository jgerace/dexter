from django import template

register = template.Library()


@register.filter
def with_class(field, css_class):
    """Render a form field with a CSS class, for forms we don't define ourselves."""
    return field.as_widget(attrs={"class": css_class})
