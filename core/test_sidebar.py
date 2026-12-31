import pytest
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.test.html import Element, parse_html
from django.urls import resolve, reverse


def elements(node, tag):
    for child in node.children:
        if isinstance(child, Element):
            if child.name == tag:
                yield child
            yield from elements(child, tag)


@pytest.fixture
def layout(rf, django_user_model):
    request = rf.get(reverse("crm"))
    request.user = django_user_model(email="user@example.com")
    request.resolver_match = resolve(request.path)
    return parse_html(render_to_string("base.html", request=request))


def test_sidebar_toggle_controls_navigation(layout):
    toggle, = (dict(b.attributes) for b in elements(layout, "button")
               if ("id", "sidebar-toggle") in b.attributes)
    assert toggle["aria-label"].strip()
    assert toggle["aria-expanded"] == "true"
    assert toggle["aria-controls"] == "sidebar-nav"
    assert any(("id", "sidebar-nav") in nav.attributes for nav in elements(layout, "nav"))
    assert any(("src", static("js/sidebar.js")) in s.attributes for s in elements(layout, "script"))
    assert finders.find("js/sidebar.js")


def test_sidebar_links_keep_accessible_names_and_distinct_icons(layout):
    nav, = (n for n in elements(layout, "nav") if ("id", "sidebar-nav") in n.attributes)
    routes = {
        "dashboard": "Overview", "crm": "CRM", "finance": "Financeiro",
        "health": "Saúde", "device_list": "Devices", "alert_list": "Alerts",
        "invite_user": "Users", "profile": "Settings",
    }
    links = list(elements(nav, "a"))
    assert len(links) == len(routes)
    assert {dict(a.attributes)["href"]: dict(a.attributes)["aria-label"] for a in links} == {
        reverse(route): label for route, label in routes.items()
    }
    icons = set()
    for link in links:
        icon, = elements(link, "svg")
        assert ("aria-hidden", "true") in icon.attributes
        icons.add(str(icon))
    assert len(icons) == len(links)
