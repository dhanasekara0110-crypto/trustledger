"""Optionally load secrets from AWS Secrets Manager into the environment.

Set AWS_SECRETS_NAME to a secret holding a JSON object of KEY=VALUE pairs
(DB_PASSWORD, DJANGO_SECRET_KEY, MSG91_AUTH_KEY, ...). Nothing secret is
ever shipped to the frontend.
"""
import json
import os


def load_aws_secrets():
    name = os.environ.get('AWS_SECRETS_NAME')
    if not name:
        return
    import boto3

    client = boto3.client('secretsmanager', region_name=os.environ.get('AWS_REGION', 'ap-south-1'))
    payload = json.loads(client.get_secret_value(SecretId=name)['SecretString'])
    for key, value in payload.items():
        os.environ.setdefault(key, str(value))
