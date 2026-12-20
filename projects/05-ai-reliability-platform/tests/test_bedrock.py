"""The Bedrock provider without a network: signing, the request it sends, and how it classifies failures."""

import io
import json
import unittest
import urllib.error
from datetime import UTC, datetime

from gateway.bedrock import BedrockProvider, sign
from gateway.config import Config
from gateway.providers import ProviderError, ProviderRejected, ProviderTimeout
from gateway.server import build_app

# The example credentials from AWS's public Signature Version 4 test suite.
ENV = {"AWS_ACCESS_KEY_ID": "AKIDEXAMPLE", "AWS_SECRET_ACCESS_KEY": "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY"}
MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
ANSWER = {
    "output": {"message": {"role": "assistant", "content": [{"text": "hello"}]}},
    "stopReason": "end_turn",
    "usage": {"inputTokens": 9, "outputTokens": 3},
}


def provider(reply, sent=None):
    def opener(request, timeout):
        if sent is not None:
            sent.append((request, timeout))
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode())

    return BedrockProvider("primary", MODEL, "us-east-2", env=ENV, opener=opener)


def http_error(code):
    return urllib.error.HTTPError("https://example", code, "x", {}, io.BytesIO(b"{}"))


class BedrockTests(unittest.TestCase):
    def test_signature_matches_the_aws_test_suite(self):
        now = datetime(2015, 8, 30, 12, 36, tzinfo=UTC)
        headers = sign(
            "GET", "example.amazonaws.com", "/", b"", region="us-east-1", service="service", env=ENV, now=now
        )
        expected = "5fa00fa31553b73ebf1942676e86291e8372ff2a2260956d9b8aae1d763fbf31"
        self.assertTrue(headers["authorization"].endswith(expected))

    def test_sends_a_converse_request_and_reads_the_answer(self):
        sent = []
        result = provider(ANSWER, sent).complete("hi", 32, 4.0)
        self.assertEqual((result.text, result.tokens_in, result.tokens_out), ("hello", 9, 3))
        request, timeout = sent[0]
        self.assertTrue(request.full_url.endswith("/model/us.anthropic.claude-haiku-4-5-20251001-v1%3A0/converse"))
        self.assertEqual(json.loads(request.data)["inferenceConfig"], {"maxTokens": 32})
        self.assertEqual(timeout, 4.0)

    def test_failures_are_classified(self):
        for failure, kind, retryable in (
            (http_error(429), ProviderError, True),
            (http_error(503), ProviderError, True),
            (http_error(403), ProviderError, False),
            (http_error(400), ProviderRejected, False),
            (TimeoutError(), ProviderTimeout, True),
            (urllib.error.URLError(TimeoutError()), ProviderTimeout, True),
            (urllib.error.URLError("refused"), ProviderError, True),
        ):
            with self.subTest(failure=repr(failure)), self.assertRaises(ProviderError) as caught:
                provider(failure).complete("hi", 8, 1.0)
            self.assertIs(type(caught.exception), kind)
            self.assertEqual(caught.exception.retryable, retryable)

    def test_an_answer_without_text_is_not_a_success(self):
        with self.assertRaises(ProviderRejected):
            provider({"output": {"message": {"content": []}}, "stopReason": "refusal"}).complete("hi", 8, 1.0)

    def test_needs_credentials(self):
        with self.assertRaises(ValueError):
            BedrockProvider("primary", MODEL, "us-east-2", env={})

    def test_mocks_stay_the_default(self):
        names = [type(slot.provider).__name__ for slot in build_app(Config()).gateway.slots]
        self.assertEqual(names, ["MockProvider", "MockProvider"])


if __name__ == "__main__":
    unittest.main()
