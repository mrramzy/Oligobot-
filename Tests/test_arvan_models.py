import httpx

from scripts.arvan_models import list_models


def test_read_only_catalog_exposes_only_catalog_fields():
    def respond(request):
        assert request.method == "GET"
        assert request.url.path == "/v1/models"
        assert request.headers["Authorization"] == "Bearer example-token"
        return httpx.Response(200, json={"data": [
            {"id": "gemini-2.5-flash-lite", "capabilities": {"vision": True},
             "pricing": {"output": 10}, "secret": "private"},
            {"id": "example-token"},
        ]})
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = list_models(client, "https://arvancloudai.ir/v1", "example-token")
        assert list_models(client, "https://example.com", "example-token") == {
            "error": "invalid_arvan_endpoint"
        }
    assert result == {"status": 200, "models": ["gemini-2.5-flash-lite"],
                      "metadata_keys": ["capabilities", "pricing"]}
