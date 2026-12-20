"""Ensure every HTML POST form in admin templates carries a CSRF field."""
import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[1] / 'templates'
ADMIN_TEMPLATES = ('login.html', 'entity_form.html', 'entity_list.html', 'dashboard.html', 'messages.html', 'admins.html', 'service_gallery.html', 'brand_settings.html')


def test_all_admin_post_forms_have_csrf_tokens():
    count = 0
    for filename in ADMIN_TEMPLATES:
        text = (TEMPLATES / filename).read_text(encoding='utf-8')
        for match in re.finditer(r'<form\b[^>]*\bmethod\s*=\s*[\'\"]post[\'\"][^>]*>(.*?)</form\s*>', text, flags=re.I | re.S):
            count += 1
            assert re.search(r'<input\b[^>]*name=[\'\"]csrf_token[\'\"][^>]*value=[\'\"]{{\s*csrf_token\(\)\s*}}[\'\"]', match.group(1), flags=re.I), f'Missing CSRF token: {filename}'
    assert count >= 9, f'Expected at least 9 POST forms, found {count}'
