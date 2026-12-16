"""Independent smoke: protected mode refuses missing transport before any side effect."""
import unittest
from unittest.mock import Mock, patch

from distillflow import r43_external_q01 as external
from distillflow._ollama import InferenceError


class ProtectedPathNoFallback(unittest.TestCase):
    def test_missing_backend_refuses_before_network_or_legacy_dispatch(self):
        forbidden_exchange = Mock(side_effect=AssertionError("no role exchange on missing backend"))
        forbidden_provider = Mock(side_effect=AssertionError("no provider invocation"))
        with (
            patch.object(external.local, "dispatch", side_effect=AssertionError("legacy dispatch")),
            patch("socket.create_connection", side_effect=AssertionError("network dial")),
        ):
            with self.assertRaisesRegex(InferenceError, "Q01_PROTECTED_BACKEND_REQUIRED"):
                external.dispatch_external_protected(
                    forbidden_provider,
                    object(),
                    verifier=object(),
                    exchange=forbidden_exchange,
                    ready=object(),
                    transport=None,
                )
        forbidden_exchange.assert_not_called()
        self.assertEqual(forbidden_provider.mock_calls, [])


if __name__ == "__main__":
    unittest.main()
