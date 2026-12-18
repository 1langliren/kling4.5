from __future__ import annotations

from pathlib import Path

from materialhub.errors import AdapterError
from materialhub.models import Material, Variant
from materialhub.pipeline import MaterialPipeline

from conftest import make_mock, wire


def make_material(
    source: str,
    sid: str,
    *,
    page: str,
    download: str | None = None,
    media_type: str = "video",
    variants: list[Variant] | None = None,
    **kwargs,
) -> Material:
    return Material(
        source=source,
        source_id=sid,
        media_type=media_type,
        title=f"{source}-{sid}",
        page_url=page,
        download_url=download,
        variants=variants or [],
        **kwargs,
    )


def test_search_dedupes_across_sources(runtime, file_server):
    alpha = make_mock(
        "alpha",
        ctx=runtime.ctx,
        results=[
            make_material("alpha", "1", page="https://example.com/v/1", download=file_server.url("a.mp4")),
            make_material("alpha", "2", page="https://example.com/v/2", download=file_server.url("b.mp4")),
        ],
    )
    beta = make_mock(
        "beta",
        ctx=runtime.ctx,
        results=[
            make_material("beta", "1", page="https://example.com/v/1?utm_source=share"),
            make_material("beta", "2", page="https://example.com/v/3"),
        ],
    )
    wire(runtime, alpha, beta)
    report, materials = MaterialPipeline(runtime).search(
        "城市夜景 航拍", sources=["alpha", "beta"], media_types=["video"], limit=3
    )
    assert report.found == 4
    assert report.new == 3
    assert report.duplicates == 1
    assert len(materials) == 3
    assert {m.source for m in materials} == {"alpha", "beta"}
    assert runtime.store.stats()["materials"] == 3
    assert report.per_source["alpha"]["found"] == 2
    assert alpha.queries and beta.queries


def test_search_records_failure_and_continues(runtime):
    good = make_mock(
        "good", ctx=runtime.ctx, results=[make_material("good", "1", page="https://example.com/g/1")]
    )
    bad = make_mock(
        "broken",
        ctx=runtime.ctx,
        error=AdapterError("上游 500", source="broken", stage="search"),
    )
    wire(runtime, good, bad)
    report, materials = MaterialPipeline(runtime).search(
        "城市夜景", sources=["good", "broken"], media_types=["video"], limit=2
    )
    assert len(materials) == 1
    assert report.failed >= 1
    failure = next(item for item in report.failures if item["source"] == "broken")
    assert failure["stage"] == "search"
    assert "上游 500" in failure["error"]
    stored = runtime.store.list_failures(source="broken")
    assert stored and stored[0]["stage"] == "search"
    assert runtime.store.stats()["materials"] == 1


def test_search_skips_unavailable_adapter_with_note(runtime):
    adapter = make_mock("noauth", ctx=runtime.ctx, available=False, reason="缺少 API Key")
    wire(runtime, adapter)
    report, materials = MaterialPipeline(runtime).search(
        "城市夜景", sources=["noauth"], media_types=["video"]
    )
    assert materials == []
    assert report.found == 0
    assert any("缺少 API Key" in note for note in report.notes)
    assert report.failures[0]["stage"] == "availability"
    assert runtime.store.list_failures(source="noauth")


def test_dry_run_does_not_download(runtime, file_server):
    adapter = make_mock(
        "dry",
        ctx=runtime.ctx,
        results=[make_material("dry", "1", page="https://example.com/d/1", download=file_server.url("a.mp4"))],
    )
    wire(runtime, adapter)
    report = MaterialPipeline(runtime).run(
        "城市夜景", sources=["dry"], media_types=["video"], max_downloads=2, dry_run=True
    )
    assert report.downloaded == 0
    assert report.downloads == []
    assert "dry-run" in " ".join(report.notes)
    record = runtime.store.get("dry:1")
    assert record is not None and record.status == "new"
    assert not list((Path(runtime.settings.library_dir) / "dry").rglob("*.mp4"))


def test_download_and_hash_dedupe(runtime, file_server):
    first = make_material(
        "src_a", "1", page="https://example.com/a/1", download=file_server.url("a.mp4")
    )
    second = make_material(
        "src_b", "1", page="https://example.com/b/1", download=file_server.url("a.mp4")
    )
    wire(
        runtime,
        make_mock("src_a", ctx=runtime.ctx, results=[first]),
        make_mock("src_b", ctx=runtime.ctx, results=[second]),
    )
    report = MaterialPipeline(runtime).run(
        "城市夜景",
        sources=["src_a", "src_b"],
        media_types=["video"],
        max_downloads=2,
        max_workers=1,
    )
    assert report.downloaded == 1
    assert report.duplicates == 1
    downloaded = [d for d in report.downloads if d["status"] == "downloaded"]
    duplicated = [d for d in report.downloads if d["status"] == "duplicate"]
    assert len(downloaded) == 1 and len(duplicated) == 1
    assert duplicated[0]["duplicate_of"] == downloaded[0]["material_id"]

    record = runtime.store.get(downloaded[0]["material_id"])
    assert record is not None
    assert record.status == "downloaded"
    assert record.sha256 == downloaded[0]["sha256"]
    assert Path(record.local_path or "").exists()
    assert Path(record.local_path or "").read_bytes() == (file_server.directory / "a.mp4").read_bytes()

    sidecar = Path(record.local_path or "").with_suffix(".json")
    assert sidecar.is_file()
    assert downloaded[0]["sha256"] in sidecar.read_text(encoding="utf-8")

    duplicate_record = runtime.store.get(duplicated[0]["material_id"])
    assert duplicate_record is not None
    assert duplicate_record.status == "duplicate"
    assert duplicate_record.local_path is None
    assert not list((Path(runtime.settings.library_dir) / "src_b").rglob("*.mp4"))


def test_download_failure_is_recorded(runtime, file_server):
    adapter = make_mock(
        "broken_dl",
        ctx=runtime.ctx,
        results=[
            make_material("broken_dl", "1", page="https://example.com/x/1",
                          download=file_server.base_url + "/missing.mp4")
        ],
    )
    wire(runtime, adapter)
    report = MaterialPipeline(runtime).run(
        "城市夜景", sources=["broken_dl"], media_types=["video"], max_downloads=1
    )
    assert report.downloaded == 0
    assert report.failures
    failure = report.failures[0]
    assert failure["stage"] == "download"
    assert failure["source"] == "broken_dl"
    record = runtime.store.get("broken_dl:1")
    assert record is not None
    assert record.status == "failed"
    assert record.error
    stored = runtime.store.list_failures(source="broken_dl")
    assert stored[0]["stage"] == "download"


def test_second_run_skips_duplicates(runtime, file_server):
    material = make_material(
        "rescan", "1", page="https://example.com/r/1", download=file_server.url("a.mp4")
    )
    wire(runtime, make_mock("rescan", ctx=runtime.ctx, results=[material], repeat=True))
    pipeline = MaterialPipeline(runtime)
    first = pipeline.run("城市夜景", sources=["rescan"], max_downloads=1)
    assert first.downloaded == 1
    second = pipeline.run("城市夜景", sources=["rescan"], max_downloads=1)
    assert second.downloaded == 0
    assert second.new == 0
    assert second.duplicates >= 1
    assert second.downloads == []


def test_quality_and_format_selection(runtime, file_server):
    variants = [
        Variant(url=file_server.url("a.mp4"), height=720, width=1280, format="mp4", label="720p"),
        Variant(url=file_server.url("b.mp4"), height=2160, width=3840, format="mp4", label="2160p"),
    ]
    material = make_material(
        "quality", "1", page="https://example.com/q/1", variants=variants
    )
    wire(runtime, make_mock("quality", ctx=runtime.ctx, results=[material]))
    report = MaterialPipeline(runtime).run(
        "城市夜景", sources=["quality"], max_downloads=1, quality="1080"
    )
    assert report.downloaded == 1
    variant = report.downloads[0]["variant"]
    assert variant["height"] == 720
    record = runtime.store.get("quality:1")
    assert record is not None and Path(record.local_path or "").exists()


def test_max_downloads_limit(runtime, file_server):
    materials = [
        make_material("limit", str(index), page=f"https://example.com/l/{index}",
                      download=file_server.url("a.mp4" if index % 2 else "b.mp4"))
        for index in range(3)
    ]
    wire(runtime, make_mock("limit", ctx=runtime.ctx, results=materials))
    report = MaterialPipeline(runtime).run(
        "城市夜景", sources=["limit"], max_downloads=1, max_workers=1
    )
    assert len(report.downloads) == 1
    assert report.downloaded + report.duplicates == 1