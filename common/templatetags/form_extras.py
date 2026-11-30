from django import template

register = template.Library()


@register.filter
def aria_required(bound_field):
    """Render the widget with aria-required when the field is required."""

    if bound_field.field.required:
        return bound_field.as_widget(attrs={"aria-required": "true"})
    return bound_field


@register.filter
def has_required_field(form):
    return any(field.field.required for field in form)
