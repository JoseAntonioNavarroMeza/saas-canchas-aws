"""La bitácora real contra DynamoDB simulado (moto): misma clave y consulta que en AWS."""
import boto3
from moto import mock_aws

from app.bitacora import DynamoBitacora, make_sk, org_pk


@mock_aws
def test_put_y_query_por_org_y_espacio():
    ddb = boto3.client("dynamodb", region_name="us-east-2")
    ddb.create_table(
        TableName="BitacoraReservas",
        KeySchema=[{"AttributeName": "org_id", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": "org_id", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    b = DynamoBitacora("BitacoraReservas", "us-east-2")
    b.put({"org_id": org_pk(1), "sk": make_sk(1), "accion": "CREADA"})
    b.put({"org_id": org_pk(1), "sk": make_sk(2), "accion": "CREADA"})
    b.put({"org_id": org_pk(2), "sk": make_sk(3), "accion": "CREADA"})
    rows = b.query(org_pk(1), "1#")
    assert len(rows) == 1 and rows[0]["org_id"] == "org#1"
    assert b.query(org_pk(2), "1#") == []
