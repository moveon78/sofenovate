import importlib

from database import StudentProfile


main = importlib.import_module("main")


def test_confirmed_portrait_dimension_is_not_overwritten_by_auto_update():
    profile = StudentProfile(user_id=1, portrait_dimensions={}, portrait_history=[])
    assert main._apply_portrait_dimension_update(
        profile, "learning_pace", "偏好稳步吃透", "用户主动填写", 1.0, "manual", True
    )
    assert not main._apply_portrait_dimension_update(
        profile, "learning_pace", "偏好快速推进", "来自单次练习", 0.4, "practice"
    )
    dimensions = main._portrait_dimensions(profile)
    assert dimensions["learning_pace"]["value"] == "偏好稳步吃透"
    assert profile.portrait_history[-1]["applied"] is False


def test_profile_payload_translates_internal_resource_enum():
    profile = StudentProfile(user_id=1, portrait_dimensions={}, portrait_history=[])
    main._apply_portrait_dimension_update(
        profile, "resource_preference", "presentation_deck", "来自资源学习进度", 0.6, "resource"
    )
    payload = main._profile_payload(profile)
    assert payload["portrait_dimensions"]["resource_preference"]["value"] == "偏好 PPT 学习课件"
