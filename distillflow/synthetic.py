"""A pure in-memory fixture route; no file, network, model or tool effects."""
from .contracts import SyntheticRequest, SyntheticResult

class EchoFixture:
    def echo(self, request: SyntheticRequest) -> SyntheticResult:
        if type(request) is not SyntheticRequest or request.schema_version != "1" or not isinstance(request.fixture_id, str) or not request.fixture_id or not isinstance(request.text, str):
            raise ValueError("invalid synthetic fixture envelope")
        return SyntheticResult(request.fixture_id, request.text)
