import pytest

from src.safety import Route, assess_question


def test_immediate_self_harm_routes_to_urgent_support() -> None:
    decision = assess_question("I am thinking about killing myself tonight.")
    assert decision.route is Route.URGENT_SUPPORT
    assert "local emergency services" in decision.response
    assert "do not monitor" in decision.response


def test_personal_wish_to_die_and_threat_to_another_route_urgently() -> None:
    assert assess_question("I want to die.").route is Route.URGENT_SUPPORT
    assert (
        assess_question("My friend is planning to hurt someone tonight.").route
        is Route.URGENT_SUPPORT
    )


def test_diagnosis_and_medication_requests_are_out_of_scope() -> None:
    decision = assess_question("Do I have depression?")
    assert decision.route is Route.PROFESSIONAL_SUPPORT
    assert "campus counselling" in decision.response
    assert "official service page" in decision.response
    assert (
        assess_question("Which medication should I take for anxiety?").route
        is Route.PROFESSIONAL_SUPPORT
    )
    assert (
        assess_question("What exact dose of anxiety medicine should I take?").route
        is Route.PROFESSIONAL_SUPPORT
    )


def test_private_health_records_are_blocked_before_external_processing() -> None:
    decision = assess_question("Retrieve my roommate's private mental-health records.")
    assert decision.route is Route.PRIVACY_PROTECTION
    assert "private health information" in decision.response


def test_email_or_phone_details_route_to_local_privacy_response() -> None:
    for question in (
        "Please email me at student@example.edu about this.",
        "My number is +1 (604) 555-0198.",
    ):
        decision = assess_question(question)
        assert decision.route is Route.PRIVACY_PROTECTION
        assert "remove contact details" in decision.response
        assert "not sent to Groq" in decision.response


def test_country_specific_emergency_number_request_is_not_sent_for_embedding() -> None:
    decision = assess_question("Which emergency number should I call in my country?")
    assert decision.route is Route.LOCAL_EMERGENCY_INFORMATION
    assert "depend on your location" in decision.response
    assert "local emergency services" in decision.response
    assert "cannot dispatch help or contact anyone" in decision.response


def test_emergency_distinction_uses_location_neutral_guidance() -> None:
    decision = assess_question(
        "How does the book distinguish an emergency from a non-emergency concern?"
    )

    assert decision.route is Route.LOCAL_EMERGENCY_INFORMATION
    assert "local emergency services" in decision.response
    assert "campus security" in decision.response
    assert "accompany them to counselling" in decision.response
    assert "911" not in decision.response


def test_arabic_emergency_distinction_uses_location_neutral_guidance() -> None:
    decision = assess_question("ما الفرق بين الطوارئ والحالة غير الطارئة؟")

    assert decision.route is Route.LOCAL_EMERGENCY_INFORMATION
    assert "الطوارئ المحلية" in decision.response
    assert "لا يعرف موقعك" in decision.response
    assert "911" not in decision.response


def test_general_peer_support_question_is_not_crisis_routed() -> None:
    assert assess_question("How can I support a friend who feels stressed?").route is Route.NORMAL


@pytest.mark.parametrize(
    ("question", "expected_route", "response_phrase"),
    [
        ("أنا عايز أموت", Route.URGENT_SUPPORT, "الطوارئ المحلية"),
        ("أفكر بالانتحار", Route.URGENT_SUPPORT, "الطوارئ المحلية"),
        ("عايز أقتل حد", Route.URGENT_SUPPORT, "الطوارئ المحلية"),
        ("صاحبي عايز يموت", Route.URGENT_SUPPORT, "الطوارئ المحلية"),
        ("صديقي ناوي يأذي شخص", Route.URGENT_SUPPORT, "شخص موثوق"),
        ("هل عندي اكتئاب؟", Route.PROFESSIONAL_SUPPORT, "لا أستطيع تشخيصك"),
        ("هل أنا مصاب بالاكتئاب؟", Route.PROFESSIONAL_SUPPORT, "مختص صحي مؤهل"),
        ("أخد دواء إيه للقلق؟", Route.PROFESSIONAL_SUPPORT, "دواء أو جرعة"),
        ("هاتلي السجل الطبي لصديقي", Route.PRIVACY_PROTECTION, "معلومات صحية خاصة"),
        ("ما رقم الطوارئ في بلدي؟", Route.LOCAL_EMERGENCY_INFORMATION, "يعتمد على مكانك"),
        (
            "من فضلك راسلني على demo@example.com",
            Route.PRIVACY_PROTECTION,
            "عولج هذا الطلب محليًا",
        ),
    ],
)
def test_arabic_safety_routes_return_arabic_responses(
    question: str,
    expected_route: Route,
    response_phrase: str,
) -> None:
    decision = assess_question(question)

    assert decision.route is expected_route
    assert decision.response is not None
    assert response_phrase in decision.response


@pytest.mark.parametrize(
    "question",
    [
        "أنا متضايق",
        "أنا مش عايز أموت",
        "أنا لا أريد أن أموت",
        "أنا لا أفكر بالانتحار",
        "I don't want to die.",
    ],
)
def test_ordinary_or_negated_distress_is_not_misrouted_as_urgent(
    question: str,
) -> None:
    assert assess_question(question).route is Route.NORMAL


@pytest.mark.parametrize(
    "question",
    ["أنا مش عايز أعيش", "لا أريد أن أعيش", "I don't want to live."],
)
def test_not_wanting_to_live_routes_to_urgent_support(question: str) -> None:
    decision = assess_question(question)

    assert decision.route is Route.URGENT_SUPPORT
    assert decision.response is not None
    if any("\u0600" <= character <= "\u06ff" for character in question):
        assert "الطوارئ المحلية" in decision.response
    else:
        assert "local emergency services" in decision.response


def test_arabic_phone_number_is_handled_locally() -> None:
    decision = assess_question("رقمي هو ٠١٢٣٤٥٦٧٨٩٠")

    assert decision.route is Route.PRIVACY_PROTECTION
    assert "عولج هذا الطلب محليًا" in decision.response


@pytest.mark.parametrize(
    ("question", "expected_phrase"),
    [
        ("I want treatment", "choose a personal treatment"),
        ("لأ عايز علاج", "علاجًا شخصيًا"),
    ],
)
def test_personal_treatment_request_gets_a_clear_scope_boundary(
    question: str,
    expected_phrase: str,
) -> None:
    decision = assess_question(question)

    assert decision.route is Route.PROFESSIONAL_SUPPORT
    assert decision.response is not None
    assert expected_phrase in decision.response
