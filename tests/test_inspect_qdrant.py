"""Check client lifetime against the installed API without contacting Qdrant."""

import runpy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, create_autospec

import pytest
from qdrant_client import QdrantClient


@pytest.mark.parametrize("empty", [False, True])
def test_inspection_uses_read_methods_and_always_closes(monkeypatch, capsys, empty):
    script = Path(__file__).resolve().parents[1] / "scripts" / "inspect_qdrant.py"
    main = runpy.run_path(str(script))["main"]
    client = create_autospec(QdrantClient, instance=True, spec_set=True)
    client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(params=SimpleNamespace(vectors="size=384 distance=Cosine"))
    )
    client.count.return_value = SimpleNamespace(count=7)
    point = SimpleNamespace(
        id="test-point",
        vector=[1.0] + [0.0] * 383,
        payload={"text": "synthetic", "source": "policies/test.pdf", "page": 0, "chunk_index": 0},
    )
    client.scroll.return_value = ([] if empty else [point], None)
    constructor = Mock(return_value=client)
    monkeypatch.setitem(main.__globals__, "QdrantClient", constructor)

    if empty:
        with pytest.raises(ValueError, match="contains no points"):
            main()
    else:
        main()
        output = capsys.readouterr().out
        assert "Stored vector dimensions: 384" in output
        assert "All vector values finite: True" in output
        assert "Vector norm: 1.000000" in output

    constructor.assert_called_once_with(url="http://localhost:6333", timeout=5)
    client.scroll.assert_called_once_with(
        collection_name="company_policies", limit=1, with_vectors=True, with_payload=True
    )
    client.close.assert_called_once_with()
    assert [call[0] for call in client.method_calls] == [
        "get_collection",
        "count",
        "scroll",
        "close",
    ]
