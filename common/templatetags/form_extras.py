from django import forms, template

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


def _visible_fields(form):
    hidden = getattr(form, "hidden_field_names", ())
    return [field for field in form if field.name not in hidden]


@register.filter
def main_fields(form):
    """Pole mimo sbalenou část „Další údaje“."""

    more = more_fields(form)
    return [field for field in _visible_fields(form) if field not in more]


@register.filter
def more_fields(form):
    """Pole ve sbalené části „Další údaje“.

    Povinný text, který uživatel musí sám vyplnit, se nikdy nesbalí.
    """

    more = getattr(form, "more_fields", ())
    return [
        field
        for field in _visible_fields(form)
        if field.name in more
        and not (
            field.field.required
            and isinstance(
                field.field.widget, (forms.TextInput, forms.Textarea)
            )
        )
    ]


@register.filter
def has_error_or_text(fields):
    """Sbalená část se otevře, je-li v ní chyba nebo vyplněný text."""

    return any(
        field.errors
        or (
            isinstance(field.field.widget, (forms.TextInput, forms.Textarea))
            and str(field.value() or "").strip()
        )
        for field in fields
    )
