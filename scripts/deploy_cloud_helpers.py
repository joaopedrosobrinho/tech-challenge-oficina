import json
import subprocess


def run(*args, data=None):
    return subprocess.run(args, input=data, text=True, capture_output=True, check=True).stdout


def secret(arn):
    return json.loads(json.loads(run("aws", "secretsmanager", "get-secret-value", "--secret-id", arn))["SecretString"])


def apply(value):
    run("kubectl", "apply", "-f", "-", data=json.dumps(value))
