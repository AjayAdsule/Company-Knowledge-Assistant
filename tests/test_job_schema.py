import json
from uuid import UUID

import pytest
from pydantic import ValidationError

from company_rag.schemas.job import IngestionJobPayload

DOCUMENT_ID = "9e2a6fe3-4331-4a7c-a86f-e364cf514480"


def test_payload_round_trip_through_queue_json():
    payload = IngestionJobPayload(document_id=DOCUMENT_ID)
    assert payload.document_id == UUID(DOCUMENT_ID)
    data = payload.model_dump(mode="json")
    assert data == {"document_id": DOCUMENT_ID}
    received = json.loads(json.dumps(data))
    assert IngestionJobPayload.model_validate(received) == payload


@pytest.mark.parametrize("value", [None, "", "leave-policy.pdf", "../private.pdf", 123])
def test_payload_rejects_invalid_document_id(value):
    with pytest.raises(ValidationError):
        IngestionJobPayload(document_id=value)


def test_payload_requires_document_id():
    with pytest.raises(ValidationError):
        IngestionJobPayload.model_validate({})


@pytest.mark.parametrize("extra", ["path", "pdf_bytes", "owner_id", "role"])
def test_payload_rejects_fields_outside_contract(extra):
    with pytest.raises(ValidationError):
        IngestionJobPayload.model_validate({"document_id": DOCUMENT_ID, extra: "unexpected"})
