"""联系方式验证与 Lead 质量评分。"""
import re

_EMAIL_RE = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')
_PHONE_RE = re.compile(r'[\d\s\-\(\)\+]{7,20}')
_URL_RE = re.compile(r'^https?://[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}')

_GENERIC_NAMES = {'', 'n/a', 'unknown', 'none', '—', '-', 'null'}


def validate_email(s: str) -> bool:
    return bool(_EMAIL_RE.match(s.strip())) if s else False


def validate_phone(s: str) -> bool:
    if not s:
        return False
    digits = re.sub(r'\D', '', s)
    return 7 <= len(digits) <= 15


def validate_url(s: str) -> bool:
    return bool(_URL_RE.match(s.strip())) if s else False


def detect_contact_type(contact: str) -> str:
    if not contact:
        return 'unknown'
    contact = contact.strip()
    if validate_email(contact):
        return 'email'
    if '@' in contact and '.' in contact:
        return 'email'
    if validate_phone(contact):
        return 'phone'
    if validate_url(contact):
        return 'url'
    return 'unknown'


def score_lead(lead: dict) -> tuple[int, str]:
    """评分 0-100，返回 (score, quality_label)。"""
    score = 0
    contact = (lead.get('contact') or '').strip()

    if validate_email(contact):
        score += 40
    elif validate_phone(contact):
        score += 30
    elif validate_url(contact):
        score += 15

    name = (lead.get('name') or '').strip().lower()
    if name and name not in _GENERIC_NAMES:
        score += 10

    if lead.get('country'):
        score += 10

    if lead.get('source_url'):
        score += 5

    if lead.get('keyword'):
        score += 5

    if score >= 70:
        quality = 'high'
    elif score >= 40:
        quality = 'medium'
    else:
        quality = 'low'

    return score, quality
