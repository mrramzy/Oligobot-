from prompt_builder import build_system_prompt
from prompt_provenance import psl_revision


def capture(prompts, career=""):
    sources = []
    result = build_system_prompt(
        "DIAGNOSTIC", prompts, career_context=career, mode="image", domain="hematology",
        load_specialized_prompt=prompts.get, psl_sources=sources,
    )
    return result, sources


def test_tracks_only_selected_psl_without_changing_prompt():
    prompts = {
        "system_core": "Private core",
        "prompt_injection_shield": "Private shield",
        "diagnostic_protocol": "Private protocol",
        "human_interaction": "Private interaction",
        "hematology": "Private domain",
        "pathology": "Unselected domain",
    }
    messages, sources = capture(prompts, "Career context")
    original = build_system_prompt(
        "DIAGNOSTIC", prompts, career_context="Career context", mode="image", domain="hematology",
        load_specialized_prompt=prompts.get,
    )
    assert messages == original
    assert [item["name"] for item in sources] == [
        "system_core", "prompt_injection_shield", "diagnostic_protocol",
        "human_interaction", "hematology",
    ]
    assert "Private" not in str(sources)
    revision = psl_revision(sources)
    assert psl_revision(capture({**prompts, "pathology": "Other"})[1]) == revision
    assert psl_revision(capture(prompts, "Other career context")[1]) == revision
    assert psl_revision(capture({**prompts, "hematology": "New PSL"})[1]) != revision


def test_missing_prompt_has_distinct_revision():
    _, sources = capture({})
    assert all(item["sha256"] is None for item in sources)
    assert psl_revision(sources) != psl_revision(capture({"hematology": "now available"})[1])


def test_conflicting_image_uses_core_psl_and_requests_clarification():
    from routing import image_domain

    sources = []
    domain, conflict = image_domain("pathology", "HEMATOLOGY")
    prompts = {"system_core": "Core", "pathology": "Pathology instructions"}
    rendered = build_system_prompt(
        "DIAGNOSTIC", prompts, mode="image", domain=domain, psl_sources=sources,
        load_specialized_prompt=prompts.get, domain_conflict=conflict,
    )
    contents = " ".join(item["content"] for item in rendered)
    assert "confirm the specimen type" in contents
    assert "Pathology instructions" not in contents
    assert "IMAGE FUSION PROTOCOL" not in contents
    assert "pathology" not in {item["name"] for item in sources}


def test_recognized_image_categories_select_the_corresponding_psl():
    from routing import VISUAL_DOMAINS, image_domain

    for expected in VISUAL_DOMAINS:
        domain, conflict = image_domain("diagnostic_protocol", expected.upper())
        sources = []
        build_system_prompt(
            "DIAGNOSTIC", {}, mode="image", domain=domain, domain_conflict=conflict,
            load_specialized_prompt=lambda name: f"PSL for {name}", psl_sources=sources,
        )
        assert sources[-1]["name"] == expected
