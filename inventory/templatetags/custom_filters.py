from django import template

register = template.Library()

@register.filter
def range_filter(value, arg):
    """Generate a range of numbers for pagination"""
    try:
        start = 1
        end = int(arg) + 1
        return range(start, end)
    except (ValueError, TypeError):
        return range(1, 1)
