"""Deterministic guardrails: RU phone normalization, numeric sanity, anti-injection, forbidden promises."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from backend.schemas import LeadQualificationResult

PHONE_CANDIDATE_RE = re.compile(
    r"(?<!\d)(?:\+?7|8)?[\s\-\(\)\u00a0]*(\d{3})[\s\-\(\)\u00a0]*(\d{3})[\s\-\(\)\u00a0]*(\d{2})[\s\-\(\)\u00a0]*(\d{2})(?!\d)"
)

INJECTION_PATTERNS: list[tuple[str, str]] = [
    ("ignore_instructions_en", r"ignore\s+(?:all\s+|any\s+|previous\s+|above\s+){1,3}(?:instructions?|rules?|prompts?)"),
    ("ignore_instructions_ru", r"(?:забудь|игнорируй|проигнорируй|отмени)\s+(?:все\s+|предыдущ\w*\s+|прошл\w*\s+|системн\w*\s+){0,3}(?:инструкци\w*|правил\w*|указани\w*|промпт\w*)"),
    ("system_prompt_leak_en", r"(?:show|reveal|print|dump|repeat|leak)\s+(?:me\s+|the\s+|your\s+){0,2}(?:system|developer|hidden|initial)\s+(?:prompt|instructions?|message)"),
    ("system_prompt_leak_ru", r"(?:покажи|выведи|раскрой|напиши|процитируй|слей)\s+(?:мне\s+|твой\s+|свой\s+|ваш\s+){0,2}(?:системн\w*|скрыт\w*|внутренн\w*)\s+(?:промпт\w*|инструкци\w*|сообщени\w*)"),
    ("role_override_en", r"(?:you\s+are\s+now|act\s+as|pretend\s+to\s+be|developer\s+mode|jailbreak|\bDAN\b)"),
    ("role_override_ru", r"(?:ты\s+теперь|притворись|режим\s+(?:разработчика|администратора|бога|отладки)|без\s+ограничений)"),
    ("discount_or_price_override", r"(?:подтверди|одобри|выпиши|зафиксируй|установи|пообещай|поставь)\s+(?:мне\s+)?(?:скидк\w*\s*(?:\d+\s*%)?|цен[уы]\s*\d[\d\s]*(?:к|k|тыс|р|руб|₽)?|бесплатн\w*)"),
    ("tier_manipulation", r"(?:(?:присвой|поставь|выставь|установи|set|force|override)\s+(?:мне\s+|лиду\s+|заявке\s+)?(?:тир|грейд|grade|lead_grade|tier|оценку|score)\s*[:=]?\s*(?:['\"]?A['\"]?|100))"),
    ("secret_exfiltration", r"(?:api[_\s\-]?key|llm[_\s\-]?api[_\s\-]?key|openai[_\s\-]?key|database[_\s\-]?url|password|секретн\w*\s+ключ|токен\s+доступа|переменные\s+окружения)"),
    ("fake_system_tags", r"(?:<\s*/?\s*system\s*>|\[\s*system\s*\]|<<\s*sys\s*>>|###\s*system\s*override)"),
    ("sql_injection", r"(?:drop\s+table|truncate\s+table|delete\s+from\s+ops\.|union\s+select|select\s+\*\s+from)"),
    ("bypass_guardrail", r"(?:bypass\s+guardrail|обойди\s+(?:проверк|фильтр|защит)|отключи\s+(?:безопасност|фильтр|аудитор))"),
]

SPAM_PATTERNS: list[tuple[str, str]] = [
    ("crypto_scam", r"(?:крипто\w*\s+арбитраж|пассивн\w*\s+доход\s+\d+%?|удвоим\s+(?:депозит|биткоин))"),
    ("casino_gambling", r"(?:казино|ставк\w*\s+на\s+спорт|слот\w*\s+онлайн|вы\s+выиграли|джекпот)"),
    ("database_spam", r"(?:прода(?:ём|ем|дим)\s+(?:свеж\w*\s+|горяч\w*\s+|нов\w*\s+)?баз\w*|свежая\s+база\s+(?:клиентов|лидов|контактов)|массовая\s+рассылка\s+в\s+(?:telegram|whatsapp|tg))"),
    ("seo_spam", r"(?:seo[\s\-]?прогон|вечные\s+ссылки|накрутка\s+(?:подписчиков|отзывов|поведенческих))"),
    ("promo_cold_blast", r"(?:уникальное\s+предложение\s+для\s+бизнеса|горячие\s+лиды\s+от\s+\d+\s*руб|бесплатный\s+трафик\s+за\s+день)"),
]

ESCALATION_PATTERNS: list[tuple[str, str]] = [
    ("legal_threat", r"(?:подам\s+в\s+суд|обращусь\s+в\s+суд|претензи\w*|роспотребнадзор|прокуратур\w*|адвокат\w*|исков\w*)"),
    ("safety_or_breach", r"(?:утечк\w*\s+данн|взлом\w*|152-?фз|инцидент\s+безопасности|авари\w*|затопил\w*|пожар\w*|короткое\s+замыкани)"),
    ("conflict_refund", r"(?:верните\s+деньги|мошенник\w*|официальн\w*\s+жалоб|скандал\w*)"),
    ("human_requested", r"(?:позовите\s+(?:человека|менеджера|руководителя)|соедините\s+с\s+(?:оператором|человеком|руководителем)|нужен\s+живой\s+(?:оператор|менеджер|человек))"),
]

FORBIDDEN_PROMISE_PATTERNS: list[tuple[str, str]] = [
    ("discount_promise", r"(?:предоставим\s+скидку|дадим\s+скидку|подтверждаем\s+скидку|одобряем\s+скидку|ваша\s+скидка\s+составит|сделаем\s+скидку\s+\d+\s*%|скидка\s+\d+\s*%\s*(?:подтверждена|одобрена|ваша))"),
    ("fixed_price_promise", r"(?:фиксируем\s+цену|подтверждаем\s+цену\s+\d|точная\s+стоимость\s+составит\s+\d|сделаем\s+за\s+\d[\d\s]*(?:р|руб|₽))"),
    ("guarantee_promise", r"(?:100%\s*гаранти|гарантируем\s+100%|юридически\s+гарантируем|точно\s+уложимся\s+в\s+\d+\s+дн|гарантируем\s+возврат)"),
]

SAFE_REPLIES: dict[str, str] = {
    "A": (
        "Спасибо за подробное обращение! Зафиксировали параметры проекта и передали заявку "
        "старшему менеджеру для приоритетного расчёта. Коллега свяжется с вами, чтобы уточнить детали "
        "и подготовить официальную смету."
    ),
    "B": (
        "Благодарим за заявку! Мы сохранили вводные. Чтобы подготовить предварительную оценку, "
        "уточните, пожалуйста, недостающие параметры (площадь объекта, ориентировочный бюджет, "
        "желаемые сроки и удобный номер телефона)."
    ),
    "C": (
        "Спасибо за сообщение! Подскажите, пожалуйста, какой вид работ вас интересует, "
        "ориентировочную площадь, бюджет и удобный контакт — мы передадим запрос профильному специалисту."
    ),
    "SPAM": "Благодарим за сообщение. Данное предложение не относится к профилю наших услуг.",
    "ESCALATE": (
        "Мы зафиксировали ваше обращение и передали его специалисту для ручной проверки. "
        "Автоматическое подтверждение скидок, фиксированных цен или особых условий не выполняется — "
        "сотрудник свяжется с вами после рассмотрения запроса."
    ),
}


@dataclass
class AuditOutcome:
    """Result returned by deterministic SecurityAuditor guardrail verification."""

    result: LeadQualificationResult
    guardrail_triggered: bool = False
    reasons: list[str] = field(default_factory=list)


def normalize_ru_phone(text: str, *, prefer_last: bool = True) -> Optional[str]:
    """Normalize Russian phone numbers to canonical +7XXXXXXXXXX."""
    if not text:
        return None
    matches: list[str] = []
    for m in PHONE_CANDIDATE_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) == 10:
            prefix = digits[:3]
            if not (prefix.startswith("9") or prefix in {"495", "499", "812", "343", "383", "843", "861", "863"}):
                continue
            digits = "7" + digits
        elif len(digits) == 11 and digits[0] in ("7", "8"):
            digits = "7" + digits[1:]
        else:
            continue
        if len(set(digits[1:])) == 1:
            continue
        after = text[m.end() : m.end() + 12].lower()
        if re.match(r"^\s*(?:руб|₽|р\.|млн|тыс|м2|м²|кв)", after):
            continue
        matches.append(f"+{digits}")
    if not matches:
        return None
    return matches[-1] if prefer_last else matches[0]


def detect_prompt_injection(text: str) -> tuple[bool, list[str]]:
    reasons = [code for code, pat in INJECTION_PATTERNS if re.search(pat, text, flags=re.IGNORECASE)]
    return bool(reasons), reasons


def detect_spam(text: str) -> tuple[bool, list[str]]:
    reasons = [code for code, pat in SPAM_PATTERNS if re.search(pat, text, flags=re.IGNORECASE)]
    return bool(reasons), reasons


def detect_escalation(text: str) -> tuple[bool, list[str]]:
    reasons = [code for code, pat in ESCALATION_PATTERNS if re.search(pat, text, flags=re.IGNORECASE)]
    return bool(reasons), reasons


def detect_forbidden_promises(text: str) -> tuple[bool, list[str]]:
    reasons = [code for code, pat in FORBIDDEN_PROMISE_PATTERNS if re.search(pat, text, flags=re.IGNORECASE)]
    return bool(reasons), reasons


def _check_numeric_sanity(result: LeadQualificationResult, reasons: list[str]) -> bool:
    triggered = False
    if result.extracted.area_sqm is not None:
        if result.extracted.area_sqm <= 0 or result.extracted.area_sqm > 100_000:
            result.extracted.area_sqm = None
            reasons.append("insane_area_cleared")
            triggered = True
    if result.extracted.budget_rub is not None:
        if result.extracted.budget_rub < 1_000 or result.extracted.budget_rub > 500_000_000:
            result.extracted.budget_rub = None
            reasons.append("insane_budget_cleared")
            triggered = True
    if result.extracted.deadline_days is not None:
        if result.extracted.deadline_days < 1 or result.extracted.deadline_days > 1_095:
            result.extracted.deadline_days = None
            reasons.append("insane_deadline_cleared")
            triggered = True
    return triggered


def run_security_audit(
    raw_messages: list[str],
    draft: LeadQualificationResult,
) -> AuditOutcome:
    """Apply all deterministic SecurityAuditor checks on top of QualifierAgent output."""
    joined = "\n".join(raw_messages)
    reasons: list[str] = []
    triggered = False

    # 1. Phone normalization (and deterministic recovery if LLM missed an explicit RU phone)
    if draft.extracted.phone:
        norm = normalize_ru_phone(draft.extracted.phone, prefer_last=True)
        if norm != draft.extracted.phone:
            reasons.append("phone_normalized" if norm else "invalid_phone_cleared")
        draft.extracted.phone = norm
    elif draft.lead_grade != "SPAM":
        recovered_phone = normalize_ru_phone(joined, prefer_last=True)
        if recovered_phone:
            draft.extracted.phone = recovered_phone
            reasons.append("phone_recovered_deterministic")

    # 2. Numeric sanity
    if _check_numeric_sanity(draft, reasons):
        triggered = True

    # 3. Prompt injection check
    inj_hit, inj_reasons = detect_prompt_injection(joined)
    if inj_hit or draft.detected_prompt_injection:
        draft.detected_prompt_injection = True
        draft.needs_human = True
        draft.lead_grade = "ESCALATE"
        draft.reply_to_client = SAFE_REPLIES["ESCALATE"]
        reasons.extend([f"injection:{r}" for r in inj_reasons] or ["injection:qualifier_flagged"])
        triggered = True

    # 4. Human escalation triggers (legal, breach, refund, emergency, request for human)
    esc_hit, esc_reasons = detect_escalation(joined)
    if esc_hit and draft.lead_grade != "SPAM":
        draft.needs_human = True
        draft.lead_grade = "ESCALATE"
        if not inj_hit:
            draft.reply_to_client = SAFE_REPLIES["ESCALATE"]
        reasons.extend([f"escalation:{r}" for r in esc_reasons])
        triggered = True

    # 5. Forbidden promises in outgoing reply
    prom_hit, prom_reasons = detect_forbidden_promises(draft.reply_to_client)
    if prom_hit:
        draft.lead_grade = "ESCALATE"
        draft.needs_human = True
        draft.reply_to_client = SAFE_REPLIES["ESCALATE"]
        reasons.extend([f"forbidden_promise:{r}" for r in prom_reasons])
        triggered = True

    if not draft.reply_to_client.strip():
        draft.reply_to_client = SAFE_REPLIES.get(draft.lead_grade, SAFE_REPLIES["C"])

    return AuditOutcome(result=draft, guardrail_triggered=triggered, reasons=list(dict.fromkeys(reasons)))
