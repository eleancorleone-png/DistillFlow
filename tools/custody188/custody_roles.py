"""Narrow 188 role factory based on fixed 278803 OIDC admission.
No imported fixture sender, no S3 call at import, no listing or retry entry point.
"""
import base64
import json
import os
import re
from urllib.request import Request, urlopen

from botocore import UNSIGNED
from botocore.config import Config
from botocore.session import Session

REGION = "ap-southeast-2"
stage = "admission"


def need(ok):
    if not ok:
        raise ValueError("HOLD_ROLE")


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
    return session.create_client("s3", **args)


def _scope(role, bucket, account, key, version=None):
    run, sha = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_SHA"]
    need(os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
         and os.environ.get("GITHUB_REF") == "refs/heads/experiment/aws-custody-probe"
         and os.environ.get("GITHUB_EVENT_NAME") == "push"
         and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
         and re.fullmatch("[1-9][0-9]{0,19}", run)
         and re.fullmatch("[0-9a-f]{40}", sha)
         and re.fullmatch("[0-9]{12}", account)
         and re.fullmatch("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket)
         and key == f"synthetic/{run}.json")
    if role == "Writer":
        need(version is None)
        action = "s3:PutObject"
        constraint = {"StringEquals": {"s3:if-none-match": "*"}}
    else:
        need(role == "Reader" and isinstance(version,str) and version != "null"
             and re.fullmatch("[A-Za-z0-9._~+/=-]{1,1024}", version))
        action = "s3:GetObjectVersion"
        constraint = {"StringEquals": {"s3:VersionId": version}}
    grant = dict(Effect="Allow", Action=action, Resource=f"arn:aws:s3:::{bucket}/{key}",
                 Condition=constraint)
    policy = json.dumps(dict(Version="2012-10-17", Statement=[grant]))
    return client(role, account, run, policy)


def writer(bucket, account, key):
    return _scope("Writer",bucket,account,key)


def reader(bucket, account, key, version):
    return _scope("Reader",bucket,account,key,version)
