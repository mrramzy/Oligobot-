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
