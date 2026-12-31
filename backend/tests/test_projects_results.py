from __future__ import annotations

import io
import time
import zipfile

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from tests.conftest import register_user
from tests.test_uploads import _upload_file_chunked


def _wait_for_run_completion(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    timeout: float = 15.0,
) -> dict:
    deadline = time.monotonic() + timeout
    last_body: dict = {}
    while time.monotonic() < deadline:
        res = client.get(f"/api/projects/{project_id}/steps", headers=headers)
        assert res.status_code == 200
        last_body = res.json()
        if last_body["project_status"] in ("completed", "failed", "cancelled"):
            return last_body
        time.sleep(0.15)
    raise AssertionError(f"Pipeline run did not finish within {timeout}s: {last_body}")


def test_public_demo_cohort_and_results_without_auth(client: TestClient) -> None:
    demo_res = client.get("/api/projects/demo")
    assert demo_res.status_code == 200, demo_res.text
    demo = demo_res.json()
    assert demo["is_demo"] is True
    assert demo["status"] == "completed"
    assert demo["sample_count"] == 6
    assert len(demo["steps"]) == 9
    demo_id = demo["id"]

    # Summary endpoint
    summary = client.get(f"/api/projects/{demo_id}/results/summary").json()
    assert summary["reference"] == "GRCh38 (rCRS)"
    assert summary["sample_count"] == 6
    assert summary["total_variants"] > 0
    assert summary["disease_associated_count"] > 0
    first_sample = summary["samples"][0]["name"]

    # Variants endpoint + filtering + sorting
    all_v = client.get(f"/api/projects/{demo_id}/results/samples/{first_sample}/variants").json()
    assert all_v["genome_length"] == 16569
    assert all_v["total_count"] > 0
    assert all_v["filtered_count"] == all_v["total_count"]

    disease_v = client.get(
        f"/api/projects/{demo_id}/results/samples/{first_sample}/variants",
        params={"disease_only": "true", "filter_pass": "true", "sort_by": "position", "sort_dir": "desc"},
    ).json()
    assert disease_v["filtered_count"] <= all_v["total_count"]
    for v in disease_v["variants"]:
        assert v["has_disease_record"] is True
        assert v["vcf_filter"].upper() == "PASS"
    positions = [v["position"] for v in disease_v["variants"]]
    assert positions == sorted(positions, reverse=True)

    # Haplogroups
    hg = client.get(f"/api/projects/{demo_id}/results/haplogroups").json()
    assert hg["total_samples"] == 6
    assert len(hg["clusters"]) > 0
    assert len(hg["samples"]) == 6

    # Phylogenetic tree
    tree = client.get(f"/api/projects/{demo_id}/results/tree").json()
    assert tree["available"] is True
    assert tree["newick"] and "(" in tree["newick"]

    # Reports listing & iframe static serving + path traversal defense
    reports = client.get(f"/api/projects/{demo_id}/results/reports").json()
    assert reports["cohort"]["multiqc"]["available"] is True
    multiqc_url = reports["cohort"]["multiqc"]["url"]
    assert multiqc_url.startswith(f"/api/projects/{demo_id}/results/reports/file/")

    html_res = client.get(multiqc_url)
    assert html_res.status_code == 200
    assert "text/html" in html_res.headers["content-type"]
    assert "frame-ancestors 'self'" in html_res.headers["content-security-policy"]
    assert html_res.headers["x-frame-options"] == "SAMEORIGIN"

    traversal = client.get(
        f"/api/projects/{demo_id}/results/reports/file/..%2F..%2Fsecret.txt"
    )
    assert traversal.status_code in (400, 403, 404)

    # Exports: CSV, XLSX, ZIP
    csv_res = client.get(f"/api/projects/{demo_id}/results/export/variants.csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Position,End,Ref,Alt" in csv_res.text

    xlsx_res = client.get(
        f"/api/projects/{demo_id}/results/export/variants.xlsx",
        params={"sample": first_sample},
    )
    assert xlsx_res.status_code == 200
    wb = load_workbook(io.BytesIO(xlsx_res.content))
    assert "Variants" in wb.sheetnames
    assert "Cohort Summary" in wb.sheetnames
    assert wb["Variants"].max_row > 1

    zip_res = client.get(f"/api/projects/{demo_id}/results/export/bundle.zip")
    assert zip_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_res.content)) as zf:
        names = zf.namelist()
        assert any(name.startswith("Results/") for name in names)
        assert any(name.endswith("multiqc_report.html") for name in names)


def test_full_fastq_project_run_sse_and_delete(client: TestClient) -> None:
    _, headers = register_user(client, email="pipeline_runner@lab.org")
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Custom Cohort Run", "description": "3-sample mock FASTQ run"},
    ).json()
    project_id = proj["id"]

    # Running before uploading fails cleanly
    empty_run = client.post(f"/api/projects/{project_id}/run", headers=headers, json={"parameters": {}})
    assert empty_run.status_code == 400

    # Upload 3 paired-end FASTQ samples
    for sample in ("PAT01", "PAT02", "PAT03"):
        _, c1 = _upload_file_chunked(client, headers, project_id, f"{sample}_1.fastq.gz", b"FASTQ_R1_DATA" * 4)
        _, c2 = _upload_file_chunked(client, headers, project_id, f"{sample}_2.fastq.gz", b"FASTQ_R2_DATA" * 4)
        assert c1.status_code == 200
        assert c2.status_code == 200

    # Launch pipeline run
    run_res = client.post(
        f"/api/projects/{project_id}/run",
        headers=headers,
        json={"parameters": {"mode": "quick", "qc_tool": "fastp", "threads": 4}},
    )
    assert run_res.status_code == 202, run_res.text
    run_body = run_res.json()
    assert len(run_body["steps"]) == 9

    final_steps = _wait_for_run_completion(client, headers, project_id)
    assert final_steps["project_status"] == "completed"
    assert all(s["status"] == "completed" for s in final_steps["steps"])

    # Logs endpoint & SSE stream
    logs = client.get(f"/api/projects/{project_id}/logs", headers=headers).json()
    assert logs["total_lines"] > 0

    sse_res = client.get(f"/api/projects/{project_id}/logs/stream", headers=headers)
    assert sse_res.status_code == 200
    assert "text/event-stream" in sse_res.headers["content-type"]
    assert "event: step" in sse_res.text
    assert "event: done" in sse_res.text

    # Results reflect the custom 3 samples
    summary = client.get(f"/api/projects/{project_id}/results/summary", headers=headers).json()
    assert summary["sample_count"] == 3
    assert sorted(s["name"] for s in summary["samples"]) == ["PAT01", "PAT02", "PAT03"]

    tree = client.get(f"/api/projects/{project_id}/results/tree", headers=headers).json()
    assert tree["available"] is True

    # Project listing includes our project and demo_project_id
    listing = client.get("/api/projects", headers=headers).json()
    assert any(item["id"] == project_id for item in listing["items"])
    assert listing["demo_project_id"] is not None

    # Delete project reclaims quota
    del_res = client.delete(f"/api/projects/{project_id}", headers=headers)
    assert del_res.status_code == 200
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["quota"]["used_bytes"] == 0


def test_bam_single_sample_skips_qc_alignment_and_tree(client: TestClient) -> None:
    _, headers = register_user(client, email="bam_user@lab.org")
    proj = client.post("/api/projects", headers=headers, json={"name": "Single BAM"}).json()
    project_id = proj["id"]

    _, comp = _upload_file_chunked(client, headers, project_id, "SOLO01.bam", b"BAM_BINARY_DATA" * 10)
    assert comp.status_code == 200

    run_res = client.post(
        f"/api/projects/{project_id}/run",
        headers=headers,
        json={"parameters": {"mode": "quick"}},
    )
    assert run_res.status_code == 202
    steps_by_key = {s["key"]: s for s in run_res.json()["steps"]}
    assert steps_by_key["qc"]["status"] == "skipped"
    assert steps_by_key["alignment"]["status"] == "skipped"
    assert steps_by_key["phylogenetic_tree"]["status"] == "skipped"

    final = _wait_for_run_completion(client, headers, project_id)
    assert final["project_status"] == "completed"
    tree = client.get(f"/api/projects/{project_id}/results/tree", headers=headers).json()
    assert tree["available"] is False


def test_pubmed_proxy_validation_and_fallback(client: TestClient) -> None:
    bad = client.get("/api/pubmed/not-a-pmid")
    assert bad.status_code == 400

    res = client.get("/api/pubmed/2102678")
    assert res.status_code == 200
    body = res.json()
    assert body["pmid"] == "2102678"
    assert "MELAS" in body["title"] or "2102678" in body["title"]
    assert body["url"] == "https://pubmed.ncbi.nlm.nih.gov/2102678/"


def test_concurrent_job_limit_and_cancel_endpoint(
    client: TestClient,
    db_session,
) -> None:
    from app.models.job import PipelineRun
    from app.models.user import User

    reg, headers = register_user(client, email="concurrency@lab.org")
    user = db_session.get(User, reg["user"]["id"])
    assert user is not None
    user.max_concurrent_jobs = 1
    db_session.commit()

    p1 = client.post("/api/projects", headers=headers, json={"name": "Job 1"}).json()
    p2 = client.post("/api/projects", headers=headers, json={"name": "Job 2"}).json()
    _upload_file_chunked(client, headers, p1["id"], "A.bam", b"BAM1" * 10)
    _upload_file_chunked(client, headers, p2["id"], "B.bam", b"BAM2" * 10)

    # Seed an active queued run on p1 to deterministically test limit + cancel
    active_run = PipelineRun(project_id=p1["id"], triggered_by=user.id, status="queued", mode="quick")
    db_session.add(active_run)
    db_session.commit()

    # Launching p2 exceeds max_concurrent_jobs=1 -> 429
    blocked = client.post(f"/api/projects/{p2['id']}/run", headers=headers, json={"parameters": {}})
    assert blocked.status_code == 429

    # Cancelling p1 frees the slot
    cancelled = client.post(f"/api/projects/{p1['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Now p2 can launch cleanly
    ok = client.post(f"/api/projects/{p2['id']}/run", headers=headers, json={"parameters": {}})
    assert ok.status_code == 202
    _wait_for_run_completion(client, headers, p2["id"])


def test_alembic_initial_migration_upgrade_and_downgrade(tmp_path) -> None:
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_db = tmp_path / "alembic_check.db"
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{alembic_db.as_posix()}")

    # Override settings env for env.py
    import os
    from app.core.config import get_settings

    old_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{alembic_db.as_posix()}"
    get_settings.cache_clear()
    try:
        command.upgrade(cfg, "head")
        engine = create_engine(f"sqlite:///{alembic_db.as_posix()}")
        tables = set(inspect(engine).get_table_names())
        assert {
            "users",
            "projects",
            "upload_sessions",
            "project_files",
            "pipeline_runs",
            "pipeline_steps",
            "share_links",
        }.issubset(tables)
        command.downgrade(cfg, "base")
        tables_after = set(inspect(engine).get_table_names())
        assert "users" not in tables_after
    finally:
        if old_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_url
        get_settings.cache_clear()
