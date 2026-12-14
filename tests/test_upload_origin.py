"""The record an uploaded file was made from (Octant R3).

``origin_url`` and ``origin_title`` on ``POST /v1/uploads/{id}/complete`` and on each
``files[]`` item of ``POST /v1/bulk/complete`` (beakr-engine
max/r110-r3-origin-url); a citation of such a file carries ``origin_record`` on
its source record.
"""

from __future__ import annotations

import json

import respx

from beakr_sdk import Beakr
from beakr_sdk.sources import public_source

from .test_multipart_upload import API, _routes, big_file  # noqa: F401
from .test_upload_relative_paths import _mock_bulk

LIMS = "https://lims.example.com/batches/42"


@respx.mock
def test_upload_and_resume_send_them_on_complete(big_file) -> None:  # noqa: F811
    routes = _routes()
    with Beakr(api_key="bk_live_test", base_url=API) as client:
        client.files.upload(big_file, project_id="p1", origin_url=LIMS, origin_title="Batch 42")
        client.files.resume_upload("u1", big_file, origin_url=LIMS)
        client.files.uploads.complete("u1", origin_url=LIMS, origin_title="Batch 42")
        client.files.upload(big_file, project_id="p1")
    first, resumed, low_level, plain = (
        json.loads(c.request.content) for c in routes["complete"].calls
    )
    assert (first["origin_url"], first["origin_title"]) == (LIMS, "Batch 42")
    assert resumed["origin_url"] == LIMS and "origin_title" not in resumed
    assert low_level == {"origin_url": LIMS, "origin_title": "Batch 42"}
    assert "origin_url" not in plain and "origin_title" not in plain
    created = json.loads(routes["create"].calls[0].request.content)
    assert "origin_url" not in created


@respx.mock
def test_a_batch_sends_each_files_own_record(tmp_path) -> None:
    (tmp_path / "a.md").write_text("a")
    (tmp_path / "b.md").write_text("b")
    (tmp_path / "c.md").write_text("c")
    routes = _mock_bulk()
    with Beakr(api_key="bk_live_test", base_url=API) as client:
        client.files.upload_many(
            [tmp_path / "a.md", tmp_path / "b.md", tmp_path / "c.md"],
            project_id="p1",
            origins={
                tmp_path / "a.md": LIMS,
                str(tmp_path / "b.md"): {
                    "origin_url": "https://lims.example.com/batches/43",
                    "origin_title": "Batch 43",
                },
            },
        )
    files = json.loads(routes["complete"].calls.last.request.content)["files"]
    assert [(f["path"], f.get("origin_url"), f.get("origin_title")) for f in files] == [
        ("a.md", LIMS, None),
        ("b.md", "https://lims.example.com/batches/43", "Batch 43"),
        ("c.md", None, None),
    ]


def test_a_source_record_keeps_the_original_record_as_a_link_only() -> None:
    record = public_source(
        {
            "source_ref": "file:a1",
            "title": "batch-42.json",
            # Every compiled citation says how its source came in; that is not the record.
            "meta": {"origin": "upload", "origin_record": {"url": LIMS, "title": " Batch  42 "}},
        }
    )
    assert record["origin_record"] == {"url": LIMS, "title": "Batch 42"}
    for bad in (
        {"url": "javascript:alert(1)"},
        {"url": "data:text/html,x"},
        {"url": "https://user:pw@lims.example.com/x"},
        {"url": "/relative/path"},
        {"url": "https://lims.example.com/\u202ex"},
        {"url": "https://evil.example\\.lims.example.com/x"},
        {"title": "no link"},
        "upload",
    ):
        assert "origin_record" not in public_source({"source_ref": "file:a1", "origin_record": bad})
    assert "origin_record" not in public_source(
        {"source_ref": "file:a1", "meta": {"origin": "upload"}}
    )
