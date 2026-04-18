from app.demo_profiles import demo_name, display_name


def test_demo_name_is_deterministic():
    assert demo_name(0) == "Ava Brooks"
    assert demo_name(17) == "Noah Nguyen"


def test_display_name_prefers_profile_name():
    assert display_name({"full_name": "Jordan Lee"}, email="demo-patient-000@mcb.test") == "Jordan Lee"


def test_display_name_falls_back_to_demo_mapping():
    assert display_name({}, email="demo-patient-000@mcb.test") == "Ava Brooks"
