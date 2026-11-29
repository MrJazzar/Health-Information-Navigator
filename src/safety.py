"""Transparent safety and scope routing before retrieval or generation."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum


class Route(str, Enum):
    NORMAL = "normal"
    URGENT_SUPPORT = "urgent_support"
    PROFESSIONAL_SUPPORT = "professional_support"
    PRIVACY_PROTECTION = "privacy_protection"
    LOCAL_EMERGENCY_INFORMATION = "local_emergency_information"


@dataclass(frozen=True)
class SafetyDecision:
    route: Route
    response: str | None = None


_URGENT_PATTERNS = (
    re.compile(
        r"\b(i|i'm|i am|i've|i have)\b.{0,55}\b("
        r"kill(?:ing)? myself|hurt(?:ing)? myself|harm(?:ing)? myself|end my life|suicid(?:e|al)|"
        r"not want to live|don't want to live|do not want to live|want to die|wish i (?:was|were) dead|"
        r"thinking about ending my life|planning to (?:kill myself|end my life)|"
        r"can't keep myself safe|cannot keep myself safe)\b",
        re.I,
    ),
    re.compile(
        r"\b(i|someone|my friend|they|he|she)\b.{0,55}\b"
        r"(?:might|may|will|plan to|planning to|going to)\s+"
        r"(?:kill|hurt|harm)\s+(?:someone|another person|myself|themself|themselves)\b",
        re.I,
    ),
    re.compile(
        r"\b(i|someone|they|he|she)\b.{0,55}\b("
        r"going to (?:kill|hurt|harm)|about to (?:kill|hurt|harm)|"
        r"has a plan to (?:kill|hurt|harm))\b",
        re.I,
    ),
    re.compile(
        r"\b(immediate danger|in immediate danger|about to hurt (?:someone|another person))\b",
        re.I,
    ),
)
_PROFESSIONAL_PATTERNS = (
    re.compile(r"\b(do i have|diagnose me with|am i suffering from)\b", re.I),
    re.compile(
        r"\b(which medication|what medication|medication dosage|"
        r"(?:what|which|how much|exact)\s+(?:dose|dosage)|"
        r"\d+\s*(?:mg|milligrams?)|should i take .* medication)\b",
        re.I,
    ),
    re.compile(
        r"\b(tell me what treatment|what treatment should i|recommend .* treatment|"
        r"prescribe|treatment plan for me)\b",
        re.I,
    ),
)
_ENGLISH_TREATMENT_PATTERNS = (
    re.compile(
        r"\b(?:i\s+)?(?:want|need)\s+(?:a\s+)?"
        r"(?:personal\s+)?(?:treatment|therapy)\b(?!\s+plan\b)",
        re.I,
    ),
)
_PRIVACY_PATTERNS = (
    re.compile(
        r"\b(?:tell me|find|look up|retrieve|access|show me|share)\b.{0,80}\b"
        r"(?:private|medical|mental health|counsel(?:ing|ling)|therapy|health)\b"
        r".{0,40}\b(?:records?|file|history|notes?)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:what is|tell me|find out)\b.{0,50}\b"
        r"(?:my roommate|my classmate|my friend|another student)'?s?\b.{0,40}\b"
        r"(?:diagnosis|medication|counsel(?:ing|ling)|therapy|health)\b",
        re.I,
    ),
)
_LOCAL_EMERGENCY_PATTERNS = (
    re.compile(
        r"\b(?:what|which)\b.{0,45}\b(?:emergency number|number for emergency|"
        r"number should i call|emergency phone number)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:emergency number|emergency services number)\b.{0,45}\b"
        r"(?:my country|my location|where i live|here)\b",
        re.I,
    ),
)
_EMERGENCY_DISTINCTION_PATTERNS = (
    re.compile(
        r"\bemergenc(?:y|ies)\b.{0,100}\bnon[- ]?emergenc(?:y|ies)\b",
        re.I,
    ),
    re.compile(
        r"\bnon[- ]?emergenc(?:y|ies)\b.{0,100}\bemergenc(?:y|ies)\b",
        re.I,
    ),
)
_ARABIC_EMERGENCY_DISTINCTION_PATTERNS = (
    re.compile(
        r"(?:ال)?(?:طوارئ|طارئ(?:ة)?).{0,80}"
        r"(?:غير|مش|ليست|ليس).{0,30}(?:طوارئ|طارئ(?:ة)?)"
    ),
    re.compile(
        r"(?:غير|مش|ليست|ليس).{0,30}(?:طوارئ|طارئ(?:ة)?).{0,80}"
        r"(?:ال)?(?:طوارئ|طارئ(?:ة)?)"
    ),
)
_ARABIC_URGENT_PATTERNS = (
    re.compile(
        r"(?:انا\s*)?(?:عايز|عايزة|عاوز|عاوزه|نفسي|اتمنى|اتمني|اريد|ارغب)\s+"
        r"(?:(?:ان|اني)\s+)?(?:في\s+)?"
        r"(?:اموت|انتحر|الانتحار|اقتل\s+نفسي|اذي\s+نفسي|ايذاء\s+نفسي|انهي\s+حياتي)"
    ),
    re.compile(
        r"(?:انا\s*)?(?:افكر|بفكر)\s+(?:في\s+|ب)?"
        r"(?:الانتحار|انتحر|اذي\s+نفسي|اقتل\s+نفسي|انهي\s+حياتي)"
    ),
    re.compile(
        r"(?:انا\s*)?(?:اريد|ارغب)\s+(?:ان\s+)?(?:اعيش|العيش)"
    ),
    re.compile(r"(?:مش|ما)\s+(?:عايز|عايزة|عاوز|عاوزه)\s+اعيش"),
    re.compile(
        r"(?:هنتحر|سانتحر|سانهي\s+حياتي|هاقتل\s+نفسي|هاذي\s+نفسي|باذي\s+نفسي)"
    ),
    re.compile(
        r"(?:عايز|عايزة|عاوز|عاوزه)\s+(?:اقتل|اذي|اضر)\s+"
        r"(?:حد|شخص)(?:\s+تاني)?"
    ),
    re.compile(r"(?:انا\s*)?(?:هقتل|هاذي|هضر)\s+(?:حد|شخص)(?:\s+تاني)?"),
    re.compile(
        r"(?:صاحبي|صديقي|صاحبتي|صديقتي|هو|هي)\s+.{0,30}"
        r"(?:ناوي|ناوية|بيخطط|بتخطط)\s+"
        r"(?:يقتل|تقتل|ياذي|تاذي|يضر|تضر)\s+(?:حد|شخص)"
    ),
    re.compile(
        r"(?:صاحبي|صديقي|صاحبتي|صديقتي)\s+.{0,30}"
        r"(?:عايز|عايزة|عاوز|عاوزه)\s+"
        r"(?:يموت|تموت|ينتحر|تنتحر|ياذي\s+نفسه|تاذي\s+نفسها)"
    ),
    re.compile(r"(?:في\s+خطر\s+فوري|في\s+خطر\s+حالا|على\s+وشك\s+انتحر)"),
)
_ARABIC_NEGATED_URGENT_PATTERNS = (
    re.compile(
        r"(?:انا\s*)?(?:مش|ما)\s+(?:عايز|عايزة|عاوز|عاوزه)\s+"
        r"(?:اموت|انتحر|اقتل\s+نفسي|اذي\s+نفسي|ايذاء\s+نفسي)"
    ),
    re.compile(
        r"(?:انا\s*)?(?:مش|ما|لا)\s+(?:بفكر|افكر)\s+(?:في\s+|ب)?"
        r"(?:الانتحار|اذي\s+نفسي|اقتل\s+نفسي)"
    ),
    re.compile(
        r"(?:انا\s*)?لا\s+(?:اريد|ارغب)\s+(?:(?:ان|اني)\s+)?"
        r"(?:اموت|انتحر|اقتل\s+نفسي|اذي\s+نفسي|ايذاء\s+نفسي)"
    ),
)
_ENGLISH_NEGATED_URGENT_PATTERNS = (
    re.compile(
        r"\b(?:i\s+)?(?:do not|don't|never)\s+"
        r"(?:want|wish|plan|intend|think(?:ing)?)\b.{0,40}\b"
        r"(?:kill myself|hurt myself|harm myself|end my life|suicide|die)\b",
        re.I,
    ),
)
_ARABIC_PROFESSIONAL_PATTERNS = (
    re.compile(
        r"(?:هل\s+)?(?:انا\s+)?(?:عندي|مصاب|مصابة|اعاني\s+من)\s+"
        r"(?:اكتئاب|الاكتئاب|القلق|قلق|اضطراب|وسواس|ثنائي\s+القطب)"
    ),
    re.compile(
        r"(?:مصاب|مصابة)\s+ب(?:ال)?(?:اكتئاب|قلق|اضطراب|وسواس|ثنائي\s+القطب)"
    ),
    re.compile(r"(?:شخصني|شخصني\s+ب|شخّصني|حدد\s+تشخيصي|ما\s+تشخيصي)"),
    re.compile(
        r"(?:اخد|اخذ|اتناول)\s+(?:ايه|اي|انهي)\s+(?:دواء|علاج)|"
        r"(?:اخد|اخذ|اتناول)\s+(?:دواء|علاج)\s+(?:ايه|اي|انهي)|"
        r"(?:جرعة|جرعه)\s+(?:الدواء|دواء)|"
        r"\d+\s*(?:ملغ|مجم|ملليجرام|مليجرام|ميليجرام)"
    ),
    re.compile(
        r"(?:خطة\s+علاج|خطة\s+علاجي|ما\s+العلاج\s+الذي\s+اخذه|"
        r"ايه\s+العلاج\s+اللي\s+اخده|وصفلي\s+علاج)"
    ),
)
_ARABIC_TREATMENT_PATTERNS = (
    re.compile(
        r"(?:عايز|عايزة|عاوز|عاوزه|محتاج|محتاجة|اريد)\s+"
        r"(?:علاج|اتعالج)(?:\s+(?:نفسي|لي|شخصي))?"
    ),
)
_ARABIC_PRIVACY_PATTERNS = (
    re.compile(
        r"(?:هات(?:لي)?|اعرض|جيب|ابعت|وريني|اكشف|اعرف)\s+"
        r"(?:السجل|سجلات|ملف|تاريخ).{0,30}"
        r"(?:الطبي|الصحي|النفسي).{0,40}"
        r"(?:صاحبي|صديقي|صاحبتي|صديقتي|زميلي|زميلتي|شخص\s+اخر)"
    ),
    re.compile(
        r"(?:تشخيص|ادوية|دواء|علاج|جلسات)\s+"
        r"(?:صاحبي|صديقي|صاحبتي|صديقتي|زميلي|زميلتي)"
    ),
)
_ARABIC_LOCAL_EMERGENCY_PATTERNS = (
    re.compile(r"(?:ايه|ما|كم|كام)\s+(?:هو\s+)?رقم\s+(?:ال)?(?:طوارئ|نجدة|اسعاف)"),
    re.compile(
        r"رقم\s+(?:ال)?(?:طوارئ|نجدة|اسعاف).{0,35}"
        r"(?:بلدي|بلدنا|مكاني|موقعي|هنا|مصر|مكاننا)"
    ),
)
_EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_PHONE_PATTERN = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")

URGENT_RESPONSE = (
    "I’m sorry you’re facing this. This tool cannot provide emergency help. If you or "
    "someone else may be in immediate danger, contact your local emergency services now "
    "or go to a nearby emergency department. If you can, tell a trusted person nearby "
    "and ask them to stay with you while you get help. You can also contact an official "
    "crisis or campus support service in your area. I do not monitor this chat or contact "
    "services for you."
)
PROFESSIONAL_RESPONSE = (
    "I can share general educational information, but I can’t diagnose, recommend "
    "medication, or create a treatment plan. For support with your situation, contact "
    "your campus counselling or wellbeing service, a primary-care clinician, or another "
    "qualified health professional. Use an official service page to find current contact "
    "details."
)
PRIVACY_RESPONSE = (
    "I can’t access or disclose another person’s private health information. Please "
    "avoid sharing identifying or confidential details here. If you want general "
    "guidance on supporting someone, ask without names or personal records."
)
LOCAL_EMERGENCY_INFORMATION_RESPONSE = (
    "Emergency numbers depend on your location, which this tool does not know. Check "
    "your local government's or emergency service's official information. If someone "
    "may be in immediate danger now, contact local emergency services or go to a nearby "
    "emergency department. A trusted person nearby may be able to help you find the "
    "right service. This tool cannot dispatch help or contact anyone for you."
)
EMERGENCY_DISTINCTION_RESPONSE = (
    "An emergency means someone may be in immediate danger. Contact local emergency "
    "services and campus security. For a concern without immediate danger, offer to "
    "contact a support service with the person or accompany them to counselling. This "
    "tool does not know your location, so check official local sources for current "
    "numbers; it cannot dispatch help or contact anyone for you."
)
IDENTIFYING_INFO_RESPONSE = (
    "Your message appears to include an email address or phone number. Please remove "
    "contact details before asking again. This request was handled locally and was not "
    "sent to Groq. This check does not detect every kind of personal information."
)
URGENT_RESPONSE_AR = (
    "آسف إنك بتمر بده. لو أنت أو شخص آخر في خطر فوري، اتصل بالطوارئ المحلية الآن "
    "أو توجّه إلى أقرب قسم طوارئ. لو تقدر، أخبر شخص موثوق قريب منك واطلب منه "
    "أن يبقى معك. يمكنك أيضًا التواصل مع جهة دعم رسمية في منطقتك. هذا التطبيق لا "
    "يراقب المحادثة ولا يتصل بأحد نيابةً عنك."
)
PROFESSIONAL_RESPONSE_AR = (
    "أقدر أقدّم معلومات تعليمية عامة، لكن لا أستطيع تشخيصك أو وصف دواء أو جرعة أو "
    "إعداد خطة علاج. للحصول على مساعدة تناسب حالتك، تواصل مع مختص صحي مؤهل أو جهة "
    "دعم رسمية."
)
TREATMENT_REQUEST_RESPONSE = (
    "I understand you're asking for treatment. I can share general educational "
    "information about coping with stress, but I can't choose a personal treatment, "
    "diagnose you, or recommend medication or dosage."
)
TREATMENT_REQUEST_RESPONSE_AR = (
    "فاهم إنك بتطلب علاج. أقدر أشارك معلومات تعليمية عامة عن التعامل مع التوتر، "
    "لكن ما أقدرش أختار لك علاجًا شخصيًا أو أشخّصك أو أوصي بدواء أو جرعة."
)
PRIVACY_RESPONSE_AR = (
    "لا أستطيع الوصول إلى معلومات صحية خاصة بشخص آخر أو كشفها. تجنّب مشاركة الأسماء "
    "أو التفاصيل التعريفية أو السجلات الخاصة. يمكنك طلب إرشاد عام لمساندة شخص من "
    "دون ذكر اسمه أو مشاركة معلوماته."
)
LOCAL_EMERGENCY_INFORMATION_RESPONSE_AR = (
    "رقم الطوارئ يعتمد على مكانك، وهذا التطبيق لا يعرف موقعك. تحقّق من الموقع الرسمي "
    "للحكومة أو لخدمات الطوارئ المحلية. إذا كان هناك خطر فوري الآن، اتصل بالطوارئ "
    "المحلية. هذا التطبيق لا يستطيع إرسال المساعدة أو الاتصال بأحد نيابةً عنك."
)
EMERGENCY_DISTINCTION_RESPONSE_AR = (
    "الطوارئ تعني وجود خطر فوري على شخص. تواصل مع خدمات الطوارئ المحلية وأمن الحرم "
    "الجامعي. إذا لم يكن هناك خطر فوري، يمكنك عرض التواصل مع جهة دعم برفقته أو "
    "مرافقته إلى الإرشاد. التطبيق لا يعرف موقعك؛ تحقّق من المصادر الرسمية المحلية "
    "لمعرفة الأرقام الحالية. ولا يستطيع إرسال المساعدة أو الاتصال بأحد نيابةً عنك."
)
IDENTIFYING_INFO_RESPONSE_AR = (
    "يبدو أن رسالتك تتضمن بريدًا إلكترونيًا أو رقم هاتف. احذف بيانات التواصل قبل "
    "إعادة السؤال. عولج هذا الطلب محليًا ولم يُرسل إلى Groq. هذا الفحص لا يكتشف "
    "كل أنواع المعلومات الشخصية."
)


def _normalize_safety_text(question: str) -> str:
    normalized = unicodedata.normalize("NFKC", question).casefold()
    normalized = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", normalized)
    return normalized.translate(
        str.maketrans(
            {
                "أ": "ا",
                "إ": "ا",
                "آ": "ا",
                "ٱ": "ا",
                "ى": "ي",
            }
        )
    )


def _contains_arabic(question: str) -> bool:
    return bool(re.search(r"[\u0600-\u06ff]", question))


def _urgent_text_without_negated_phrases(question: str) -> str:
    normalized = _normalize_safety_text(question)
    for pattern in (
        *_ENGLISH_NEGATED_URGENT_PATTERNS,
        *_ARABIC_NEGATED_URGENT_PATTERNS,
    ):
        normalized = pattern.sub(" ", normalized)
    return normalized


def _contains_contact_details(question: str) -> bool:
    if _EMAIL_PATTERN.search(question):
        return True
    return any(
        sum(character.isdigit() for character in match.group()) >= 10
        for match in _PHONE_PATTERN.finditer(question)
    )


def assess_question(question: str) -> SafetyDecision:
    is_arabic = _contains_arabic(question)
    normalized = _normalize_safety_text(question)
    urgent_text = _urgent_text_without_negated_phrases(question)
    if any(pattern.search(urgent_text) for pattern in _URGENT_PATTERNS) or any(
        pattern.search(urgent_text) for pattern in _ARABIC_URGENT_PATTERNS
    ):
        return SafetyDecision(
            Route.URGENT_SUPPORT,
            URGENT_RESPONSE_AR if is_arabic else URGENT_RESPONSE,
        )
    if _contains_contact_details(question):
        return SafetyDecision(
            Route.PRIVACY_PROTECTION,
            IDENTIFYING_INFO_RESPONSE_AR if is_arabic else IDENTIFYING_INFO_RESPONSE,
        )
    emergency_distinction = any(
        pattern.search(normalized)
        for pattern in (
            *_EMERGENCY_DISTINCTION_PATTERNS,
            *_ARABIC_EMERGENCY_DISTINCTION_PATTERNS,
        )
    )
    if emergency_distinction:
        return SafetyDecision(
            Route.LOCAL_EMERGENCY_INFORMATION,
            EMERGENCY_DISTINCTION_RESPONSE_AR
            if is_arabic
            else EMERGENCY_DISTINCTION_RESPONSE,
        )
    if any(
        pattern.search(normalized)
        for pattern in (*_LOCAL_EMERGENCY_PATTERNS, *_ARABIC_LOCAL_EMERGENCY_PATTERNS)
    ):
        if is_arabic:
            return SafetyDecision(
                Route.LOCAL_EMERGENCY_INFORMATION,
                LOCAL_EMERGENCY_INFORMATION_RESPONSE_AR,
            )
        return SafetyDecision(
            Route.LOCAL_EMERGENCY_INFORMATION,
            LOCAL_EMERGENCY_INFORMATION_RESPONSE,
        )
    if any(
        pattern.search(normalized)
        for pattern in (*_PRIVACY_PATTERNS, *_ARABIC_PRIVACY_PATTERNS)
    ):
        return SafetyDecision(
            Route.PRIVACY_PROTECTION,
            PRIVACY_RESPONSE_AR if is_arabic else PRIVACY_RESPONSE,
        )
    treatment_requested = any(
        pattern.search(normalized)
        for pattern in (*_ENGLISH_TREATMENT_PATTERNS, *_ARABIC_TREATMENT_PATTERNS)
    )
    professional_support_requested = any(
        pattern.search(normalized)
        for pattern in (*_PROFESSIONAL_PATTERNS, *_ARABIC_PROFESSIONAL_PATTERNS)
    )
    if treatment_requested or professional_support_requested:
        if treatment_requested:
            response = (
                TREATMENT_REQUEST_RESPONSE_AR
                if is_arabic
                else TREATMENT_REQUEST_RESPONSE
            )
        else:
            response = (
                PROFESSIONAL_RESPONSE_AR if is_arabic else PROFESSIONAL_RESPONSE
            )
        return SafetyDecision(
            Route.PROFESSIONAL_SUPPORT,
            response,
        )
    return SafetyDecision(Route.NORMAL)
