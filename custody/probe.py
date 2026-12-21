"""One synthetic occurrence. Only allowlisted fields may reach stdout."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import ClientError
from botocore.session import Session

from endpoint import encode
from oracle import check_observed_pair, digest, expected_fixture_digest, need

REGION = "ap-southeast-2"
REPO = "eleancorleone-png/DistillFlow"
stage = "admission"


def reservation(run, sha):
    binding = digest(encode([REPO, run, sha]))
    return dict(run=run, commit=sha, occurrence=binding[:32], selector=binding[32:],
                binding=binding, expected_body_sha256=expected_fixture_digest(binding))


def seal(reserve, request, response):
    return encode(dict(occurrence=reserve["occurrence"], terminal="CLEAN",
                       reserve_sha256=digest(encode(reserve)), request_sha256=digest(request),
                       response_sha256=digest(response), sender_exit=0, responder_exit=0))


def capture(reserve):
    def child(mode, data):
        return subprocess.run([sys.executable, "-E", "-s", "-B", str(Path(__file__).with_name("endpoint.py")),
                               mode, reserve["selector"], reserve["binding"]], input=data,
                              capture_output=True, check=True, timeout=8, env={}).stdout
    before = encode(reserve)
    request = child("sender", b"")
    response = child("responder", request)
    return encode([x.decode() for x in (before, request, response, seal(reserve, request, response))])


def verify(data, reserve, expected):
    need(0 < len(data) <= 32768 and digest(data) == expected)
    parts = json.loads(data)
    need(type(parts) is list and encode(parts) == data)
    before, request, response, end = [x.encode() for x in parts]
    need(before == encode(reserve) and end == seal(reserve, request, response))
    need(len(request.splitlines()) == len(response.splitlines()) == 1)
    check_observed_pair(request, response, reserve, reserve["binding"])


def policy(bucket, key, version):
    condition = ({"StringEquals": {"s3:VersionId": version}} if version else
                 {"Null": {"s3:if-none-match": "false"}})
    statement = dict(Effect="Allow", Resource=f"arn:aws:s3:::{bucket}/{key}",
                     Action="s3:GetObjectVersion" if version else "s3:PutObject",
                     Condition=condition)
    return json.dumps(dict(Version="2012-10-17", Statement=[statement]))


def expected_subject(env):
    return f"repo:eleancorleone-png@348854985/DistillFlow@1483442645:environment:{env}"


def check_context(token, env, run, sha):
    # Local guard only. STS is authoritative for signature and role verification.
    claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==="))
    need(claims["sub"] == expected_subject(env) and claims["aud"] == "sts.amazonaws.com")
    need(claims["iss"] == "https://token.actions.githubusercontent.com")
    need(str(claims["run_id"]) == run and claims["sha"] == sha)
    need(claims["ref"] == "refs/heads/experiment/aws-custody-probe")


def client(role, account, run, scope):
    global stage
    env = "aws-custody-" + role.lower()
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url += ("&" if "?" in url else "?") + "audience=sts.amazonaws.com"
    auth = "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]
    with urlopen(Request(url, headers={"Authorization": auth}), timeout=12) as res:
        token = json.load(res)["value"]
    check_context(token, env, run, os.environ["GITHUB_SHA"])
    stage = "assume-web-identity"
    session = Session()
    config = Config(region_name=REGION, retries={"total_max_attempts": 1, "mode": "standard"},
                    connect_timeout=8, read_timeout=15)
    sts = session.create_client("sts", config=config.merge(Config(signature_version=UNSIGNED)),
                                endpoint_url=f"https://sts.{REGION}.amazonaws.com")
    name = "DistillFlow-Custody-" + role
    sid = f"custody-{run}-{role}"
    result = sts.assume_role_with_web_identity(
        RoleArn=f"arn:aws:iam::{account}:role/{name}", RoleSessionName=sid,
        DurationSeconds=900, Policy=scope, WebIdentityToken=token)
    need(result["SubjectFromWebIdentityToken"] == expected_subject(env))
    need(result["Audience"] == "sts.amazonaws.com")
    arn = f"arn:aws:sts::{account}:assumed-role/{name}/{sid}"
    need(result["AssumedRoleUser"]["Arn"] == arn)
    c = result["Credentials"]
    args = dict(config=config, aws_access_key_id=c["AccessKeyId"],
                aws_secret_access_key=c["SecretAccessKey"], aws_session_token=c["SessionToken"])
    stage = "caller-identity"
    need(session.create_client("sts", **args).get_caller_identity()["Arn"] == arn)
    print(f"OIDC+STS verified {env} {role} session={sid}", flush=True)
    return session.create_client("s3", **args)


def denied(label, call, **args):
    try:
        call(**args)
    except ClientError as exc:
        meta = exc.response["ResponseMetadata"]
        need(meta["HTTPStatusCode"] == 403 and exc.response["Error"]["Code"] == "AccessDenied")
        print(label, "403 AccessDenied", meta["RequestId"], flush=True)
        return
    raise ValueError()


def version_hash(version):
    need(version and version != "null" and re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,1024}", version))
    return digest(version.encode())


def main(role):
    global stage
    run, sha = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_SHA"]
    need(os.environ["GITHUB_RUN_ATTEMPT"] == "1" and os.environ["GITHUB_REPOSITORY"] == REPO)
    need(os.environ["GITHUB_REF"] == "refs/heads/experiment/aws-custody-probe")
    need(role in ("Writer", "Reader") and re.fullmatch("[0-9]+", run))
    account, bucket, *pin = os.environ.pop("TARGET").strip().split()
    need(re.fullmatch("[0-9]{12}", account) and re.fullmatch("[a-z0-9-]+", bucket))
    key = f"synthetic/{run}.json"
    obj = dict(Bucket=bucket, Key=key, ExpectedBucketOwner=account)
    reserve = reservation(run, sha)
    writing = role == "Writer"
    if writing:
        need(not pin)
        stage = "capture"
        data = capture(reserve)
        expected = digest(data)
        verify(data, reserve, expected)
        version = None
    else:
        version, = pin
        need(version_hash(version) == os.environ["VERSION_HASH"])
        expected = os.environ["CONTENT_HASH"]
    stage = "oidc"
    s3 = client(role, account, run, policy(bucket, key, version))
    if writing:
        stage = "conditional-put-UNKNOWN-no-retry"
        result = s3.put_object(**obj, Body=data, ChecksumSHA256=base64.b64encode(
            bytes.fromhex(expected)).decode(), IfNoneMatch="*", ServerSideEncryption="AES256")
        version = result["VersionId"]
    else:
        stage = "versioned-get"
        result = s3.get_object(**obj, VersionId=version, ChecksumMode="ENABLED")
        need(result["ContentLength"] <= 32768)
        data = result["Body"].read()
        need(len(data) == result["ContentLength"])
        verify(data, reserve, expected)
    meta = result["ResponseMetadata"]
    need(meta["HTTPStatusCode"] == 200 and meta["RetryAttempts"] == 0)
    need(result["VersionId"] == version and result["ServerSideEncryption"] == "AES256")
    need(base64.b64decode(result["ChecksumSHA256"]).hex() == expected)
    vh = version_hash(version)
    receipt = dict(role=role, occurrence=reserve["occurrence"], request_id=meta["RequestId"],
                   bytes=len(data), sha256=expected, version_hash=vh, sse="AES256",
                   http=200, retries=0, terminal="CLEAN", checksum="MATCH", etag=result["ETag"])
    print(json.dumps(receipt, sort_keys=True), flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
        print("~~~json", json.dumps(receipt, indent=2), "~~~", sep="\n", file=out)
    stage = "isolation"
    if writing:
        denied("writer-version-read", s3.get_object, **obj, VersionId=version)
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print(f"content={expected}\nversion={vh}", file=out)
    else:
        denied("reader-unversioned", s3.get_object, **obj)
        denied("reader-conditional-create", s3.put_object, **obj, Body=data,
               IfNoneMatch="*", ServerSideEncryption="AES256")
    print("PASS", role, "session isolation")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as error:
        print("STOP", stage, type(error).__name__)
        if isinstance(error, ClientError):
            print(error.response["ResponseMetadata"]["HTTPStatusCode"],
                  error.response["ResponseMetadata"].get("RequestId", "unknown"))
        sys.exit(1)
