from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.project import Project
from app.models.share import ShareLink
from tests.conftest import login_admin, register_user
from tests.test_projects_results import _wait_for_run_completion
from tests.test_uploads import _upload_file_chunked


def test_share_links_public_access_and_revocation(
    client: TestClient,
    db_session: Session,
) -> None:
    _, owner_headers = register_user(client, email="sharer@lab.org")
    _, other_headers = register_user(client, email="stranger@lab.org")

    proj = client.post("/api/projects", headers=owner_headers, json={"name": "Shared Cohort"}).json()
    project_id = proj["id"]
    _upload_file_chunked(client, owner_headers, project_id, "S1_1.fastq.gz", b"R1" * 16)
    _upload_file_chunked(client, owner_headers, project_id, "S1_2.fastq.gz", b"R2" * 16)
    run_res = client.post(f"/api/projects/{project_id}/run", headers=owner_headers, json={"parameters": {}})
    assert run_res.status_code == 202
    _wait_for_run_completion(client, owner_headers, project_id)

    # Stranger cannot create share link
    forbidden = client.post(f"/api/projects/{project_id}/shares", headers=other_headers, json={})
    assert forbidden.status_code == 403

    # Owner creates share link
    created = client.post(
        f"/api/projects/{project_id}/shares",
        headers=owner_headers,
        json={"expires_in_days": 7},
    )
    assert created.status_code == 201
    share = created.json()
    token = share["token"]
    assert share["is_active"] is True
    assert f"/share/{token}" in share["url"]

    # Public guest can view metadata, results, reports, and exports with NO auth header
    pub = client.get(f"/api/share/{token}")
    assert pub.status_code == 200
    assert pub.json()["read_only"] is True
    assert pub.json()["project"]["name"] == "Shared Cohort"

    pub_summary = client.get(f"/api/share/{token}/results/summary")
    assert pub_summary.status_code == 200
    assert pub_summary.json()["sample_count"] == 1

    pub_variants = client.get(f"/api/share/{token}/results/samples/S1/variants")
    assert pub_variants.status_code == 200
    assert pub_variants.json()["total_count"] > 0

    pub_hg = client.get(f"/api/share/{token}/results/haplogroups")
    assert pub_hg.status_code == 200

    pub_tree = client.get(f"/api/share/{token}/results/tree")
    assert pub_tree.status_code == 200

    pub_reports = client.get(f"/api/share/{token}/results/reports").json()
    multiqc_url = pub_reports["cohort"]["multiqc"]["url"]
    assert multiqc_url.startswith(f"/api/share/{token}/results/reports/file/")
    assert client.get(multiqc_url).status_code == 200

    assert client.get(f"/api/share/{token}/results/export/variants.csv").status_code == 200
    assert client.get(f"/api/share/{token}/results/export/variants.xlsx").status_code == 200
    assert client.get(f"/api/share/{token}/results/export/bundle.zip").status_code == 200

    # List shares
    listed = client.get(f"/api/projects/{project_id}/shares", headers=owner_headers).json()
    assert len(listed["items"]) == 1

    # Revoke share link -> returns 410 Gone
    revoked = client.delete(f"/api/projects/{project_id}/shares/{share['id']}", headers=owner_headers)
    assert revoked.status_code == 200
    assert revoked.json()["is_active"] is False

    gone = client.get(f"/api/share/{token}")
    assert gone.status_code == 410
    gone_res = client.get(f"/api/share/{token}/results/summary")
    assert gone_res.status_code == 410

    # Expired share link also returns 410 Gone
    expired_share = client.post(
        f"/api/projects/{project_id}/shares",
        headers=owner_headers,
        json={"expires_in_days": 1},
    ).json()
    row = db_session.get(ShareLink, expired_share["id"])
    assert row is not None
    row.expires_at = utcnow() - timedelta(hours=2)
    db_session.commit()
    assert client.get(f"/api/share/{expired_share['token']}").status_code == 410


def test_admin_endpoints_and_retention_cleanup(
    client: TestClient,
    db_session: Session,
) -> None:
    user_reg, user_headers = register_user(client, email="regular@lab.org")
    admin_login, admin_headers = login_admin(client)

    # Regular user cannot access admin routes
    assert client.get("/api/admin/stats", headers=user_headers).status_code == 403
    assert client.get("/api/admin/users", headers=user_headers).status_code == 403
    assert client.post("/api/admin/cleanup", headers=user_headers).status_code == 403

    # Admin stats & users
    stats = client.get("/api/admin/stats", headers=admin_headers).json()
    assert stats["total_users"] >= 2
    assert stats["total_projects"] >= 1
    assert stats["pipeline_mode"] == "mock"

    users = client.get("/api/admin/users", headers=admin_headers).json()["items"]
    assert any(u["email"] == "regular@lab.org" for u in users)

    # Admin cannot demote self
    self_demote = client.patch(
        f"/api/admin/users/{admin_login['user']['id']}",
        headers=admin_headers,
        json={"role": "user"},
    )
    assert self_demote.status_code == 400

    # Admin updates regular user quota and max_concurrent_jobs
    updated = client.patch(
        f"/api/admin/users/{user_reg['user']['id']}",
        headers=admin_headers,
        json={"quota_bytes": 50_000_000_000, "max_concurrent_jobs": 4},
    )
    assert updated.status_code == 200
    assert updated.json()["quota_bytes"] == 50_000_000_000
    assert updated.json()["max_concurrent_jobs"] == 4

    # Create an expired project and an active project, then run cleanup
    p_exp = client.post("/api/projects", headers=user_headers, json={"name": "Expired Project"}).json()
    p_live = client.post("/api/projects", headers=user_headers, json={"name": "Fresh Project"}).json()
    _upload_file_chunked(client, user_headers, p_exp["id"], "EXP.bam", b"EXPIRED_BAM" * 50)

    exp_row = db_session.get(Project, p_exp["id"])
    assert exp_row is not None
    exp_row.expires_at = utcnow() - timedelta(days=1)
    db_session.commit()

    cleanup = client.post("/api/admin/cleanup", headers=admin_headers)
    assert cleanup.status_code == 200
    c_body = cleanup.json()
    assert c_body["deleted_projects"] == 1
    assert p_exp["id"] in c_body["deleted_project_ids"]
    assert c_body["reclaimed_bytes"] > 0

    # Fresh project and Demo Cohort remain intact
    assert client.get(f"/api/projects/{p_live['id']}", headers=user_headers).status_code == 200
    assert client.get("/api/projects/demo").status_code == 200

    # Jobs listing works
    jobs = client.get("/api/admin/jobs", headers=admin_headers)
    assert jobs.status_code == 200
    assert "items" in jobs.json()

    # Deactivating regular user blocks subsequent requests
    deact = client.patch(
        f"/api/admin/users/{user_reg['user']['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert client.get("/api/auth/me", headers=user_headers).status_code == 403


def test_compute_capabilities_and_admin_compute_endpoints(client: TestClient) -> None:
    # Public / authenticated compute capabilities endpoint
    cap_res = client.get("/api/compute/capabilities")
    assert cap_res.status_code == 200
    cap = cap_res.json()
    assert cap["pipeline_mode"] == "mock"
    assert cap["parabricks"]["available"] is True
    assert cap["parabricks"]["simulated"] is True
    assert any(b["id"] == "slurm" and b["available"] is True for b in cap["backends"])

    # Admin compute config & unconfigured workstation connection probe
    _, admin_headers = login_admin(client)
    cfg_res = client.get("/api/admin/compute", headers=admin_headers)
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    assert cfg["slurm_configured"] is False
    assert cfg["parabricks_runtime"] == "apptainer"

    test_res = client.post("/api/admin/compute/test", headers=admin_headers)
    assert test_res.status_code == 200
    probe = test_res.json()
    assert probe["reachable"] is False
    assert "not configured" in probe["message"].lower()

    # Non-admin blocked from admin compute routes
    _, user_headers = register_user(client, email="compute-user@lab.org")
    assert client.get("/api/admin/compute", headers=user_headers).status_code == 403
    assert client.post("/api/admin/compute/test", headers=user_headers).status_code == 403

    # User launches a GPU + Slurm job in mock mode and verifies metadata persisted
    proj = client.post("/api/projects", headers=user_headers, json={"name": "GPU Study"}).json()
    _upload_file_chunked(client, user_headers, proj["id"], "S1_1.fastq.gz", b"FASTQ_R1" * 20)
    _upload_file_chunked(client, user_headers, proj["id"], "S1_2.fastq.gz", b"FASTQ_R2" * 20)
    run_res = client.post(
        f"/api/projects/{proj['id']}/run",
        headers=user_headers,
        json={
            "parameters": {
                "mode": "quick",
                "compute_backend": "slurm",
                "accelerator": "parabricks",
                "slurm_num_gpus": 2,
            }
        },
    )
    assert run_res.status_code == 202
    run_body = run_res.json()
    assert run_body["compute_backend"] == "slurm"
    assert run_body["accelerator"] == "parabricks"
