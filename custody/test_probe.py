"""New envelope and output checks only. No AWS calls."""
import json
import os
import unittest
from unittest.mock import patch, Mock
import probe as p


class TestEnvelope(unittest.TestCase):
    def test_subject(self):
        env = "aws-custody-writer"
        def check(sub):
            body = p.encode(dict(sub=sub, aud="sts.amazonaws.com",
                                 iss="https://token.actions.githubusercontent.com", run_id="123",
                                 sha="a"*40, ref="refs/heads/experiment/aws-custody-probe"))
            p.check_context("test." + p.base64.urlsafe_b64encode(body).decode() + ".test",
                            env, "123", "a"*40)
        check("repo:eleancorleone-png@348854985/DistillFlow@1483442645:environment:aws-custody-writer")
        for other in (p.expected_subject("aws-custody-reader"), f"repo:{p.REPO}:environment:{env}"):
            with self.assertRaises(ValueError):
                check(other)

    def test_binding(self):
        r = p.reservation("101", "a"*40)
        data = p.capture(r)
        p.verify(data, r, p.digest(data))
        bad = json.loads(data)
        bad[3] = bad[3].replace("CLEAN", "UNKNOWN")
        altered = p.encode(bad)
        for body, reserve, sha in [(data, r, "0"*64), (altered, r, p.digest(altered)),
                                   (data, p.reservation("102", "a"*40), p.digest(data))]:
            with self.assertRaises(ValueError):
                p.verify(body, reserve, sha)

    def test_stop(self):
        s3 = Mock()
        s3.put_object.side_effect = TimeoutError()
        values = dict(GITHUB_RUN_ID="123", GITHUB_SHA="a"*40, GITHUB_RUN_ATTEMPT="1",
                      GITHUB_REPOSITORY=p.REPO, GITHUB_REF="refs/heads/experiment/aws-custody-probe",
                      TARGET="000000000000 test", VERSION_HASH=p.version_hash("wanted"))
        with patch.dict(os.environ, values), patch.object(p, "client", return_value=s3):
            with self.assertRaises(TimeoutError):
                p.main("Writer")
            s3.put_object.assert_called_once()
            self.assertEqual(s3.put_object.call_args.kwargs["IfNoneMatch"], "*")
            os.environ["TARGET"] = "000000000000 test other"
            with self.assertRaises(ValueError):
                p.main("Reader")
            s3.get_object.assert_not_called()


if __name__ == "__main__":
    unittest.main()
