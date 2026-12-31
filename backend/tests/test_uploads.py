from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from tests.conftest import register_user


def _upload_file_chunked(
    client: TestClient,
    headers: dict[str, str],
    project_id: str,
    filename: str,
    content: bytes,
    chunk_size: int = 1024,
    include_sha256: bool = True,
):
    sha = hashlib.sha256(content).hexdigest() if include_sha256 else None
    init_res = client.post(
        f"/api/projects/{project_id}/uploads/init",
        headers=headers,
        json={
            "filename": filename,
            "total_size": len(content),
            "chunk_size": chunk_size,
            "sha256": sha,
        },
    )
    assert init_res.status_code == 201, init_res.text
    upload_id = init_res.json()["upload_id"]

    offset = 0
    while offset < len(content):
        chunk = content[offset : offset + chunk_size]
        put_res = client.put(
            f"/api/projects/{project_id}/uploads/{upload_id}/chunk?offset={offset}",
            headers={**headers, "Content-Type": "application/octet-stream"},
            content=chunk,
        )
        assert put_res.status_code == 200, put_res.text
        offset += len(chunk)

    complete_res = client.post(
        f"/api/projects/{project_id}/uploads/{upload_id}/complete",
        headers=headers,
    )
    return upload_id, complete_res


def test_chunked_upload_resume_pairing_and_delete(client: TestClient) -> None:
    _, headers = register_user(client, email="uploader@lab.org")
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "Cohort Upload Test", "description": "Testing chunked upload"},
    ).json()
    project_id = proj["id"]

    r1_bytes = b"@READ1\nACGTACGTACGT\n+\nFFFFFFFFFFFF\n" * 100
    r2_bytes = b"@READ2\nTGCATGCATGCA\n+\nFFFFFFFFFFFF\n" * 100

    # Upload R1 with chunked resume (including re-uploading a chunk at offset 0)
    sha_r1 = hashlib.sha256(r1_bytes).hexdigest()
    init_res = client.post(
        f"/api/projects/{project_id}/uploads/init",
        headers=headers,
        json={"filename": "SAMPLEA_1.fastq.gz", "total_size": len(r1_bytes), "chunk_size": 1024, "sha256": sha_r1},
    )
    assert init_res.status_code == 201
    uid = init_res.json()["upload_id"]

    mid = len(r1_bytes) // 2
    p1 = client.put(
        f"/api/projects/{project_id}/uploads/{uid}/chunk?offset=0",
        headers=headers,
        content=r1_bytes[:mid],
    )
    assert p1.status_code == 200
    assert p1.json()["uploaded_bytes"] == mid

    # Simulate resume by re-sending overlapping byte range and finishing
    p2 = client.put(
        f"/api/projects/{project_id}/uploads/{uid}/chunk?offset={mid - 16}",
        headers=headers,
        content=r1_bytes[mid - 16 :],
    )
    assert p2.status_code == 200
    assert p2.json()["uploaded_bytes"] == len(r1_bytes)
    assert p2.json()["progress"] == 100.0

    comp1 = client.post(f"/api/projects/{project_id}/uploads/{uid}/complete", headers=headers)
    assert comp1.status_code == 200, comp1.text
    c1 = comp1.json()
    assert c1["file"]["sample_name"] == "SAMPLEA"
    assert c1["file"]["read_pair"] == "R1"
    assert c1["pairing"]["detected_input_type"] == "fastq"
    assert any("missing its R2" in w for w in c1["pairing"]["warnings"])

    # Now upload matching R2 mate
    _, comp2 = _upload_file_chunked(client, headers, project_id, "SAMPLEA_2.fastq.gz", r2_bytes)
    assert comp2.status_code == 200, comp2.text
    c2 = comp2.json()
    assert c2["file"]["read_pair"] == "R2"
    assert len(c2["pairing"]["samples"]) == 1
    assert c2["pairing"]["samples"][0]["complete"] is True
    assert not any("missing its R2" in w for w in c2["pairing"]["warnings"])

    # Verify user quota usage updated
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["quota"]["used_bytes"] == len(r1_bytes) + len(r2_bytes)

    # Delete R2 file and verify quota reclaimed
    file_id = c2["file"]["id"]
    del_res = client.delete(f"/api/projects/{project_id}/files/{file_id}", headers=headers)
    assert del_res.status_code == 200
    assert len(del_res.json()["files"]) == 1
    me_after = client.get("/api/auth/me", headers=headers).json()
    assert me_after["quota"]["used_bytes"] == len(r1_bytes)


def test_upload_validation_sha256_and_quota_enforcement(
    client: TestClient,
    db_session: Session,
) -> None:
    reg, headers = register_user(client, email="quota@lab.org")
    proj = client.post("/api/projects", headers=headers, json={"name": "Quota Test"}).json()
    project_id = proj["id"]

    # Reject disallowed extension & traversal
    for bad_name in ("../escape.fastq.gz", "dir/sample_1.fastq.gz", "malware.exe", "notes.txt"):
        r = client.post(
            f"/api/projects/{project_id}/uploads/init",
            headers=headers,
            json={"filename": bad_name, "total_size": 100},
        )
        assert r.status_code == 400

    # Reject SHA-256 mismatch
    bad_sha = "0" * 64
    init_res = client.post(
        f"/api/projects/{project_id}/uploads/init",
        headers=headers,
        json={"filename": "S1.bam", "total_size": 16, "sha256": bad_sha},
    )
    uid = init_res.json()["upload_id"]
    client.put(
        f"/api/projects/{project_id}/uploads/{uid}/chunk?offset=0",
        headers=headers,
        content=b"0123456789abcdef",
    )
    comp = client.post(f"/api/projects/{project_id}/uploads/{uid}/complete", headers=headers)
    assert comp.status_code == 400
    assert "checksum" in comp.json()["detail"].lower()

    # Cancel session frees reserved quota
    cancel = client.delete(f"/api/projects/{project_id}/uploads/{uid}", headers=headers)
    assert cancel.status_code == 200

    # Set tiny quota on user and verify 413 rejection
    user = db_session.get(User, reg["user"]["id"])
    assert user is not None
    user.quota_bytes = 500
    db_session.commit()

    too_big = client.post(
        f"/api/projects/{project_id}/uploads/init",
        headers=headers,
        json={"filename": "BIG_1.fastq.gz", "total_size": 1000},
    )
    assert too_big.status_code == 413


def test_upload_ownership_enforced(client: TestClient) -> None:
    _, headers_a = register_user(client, email="owner_a@lab.org")
    _, headers_b = register_user(client, email="other_b@lab.org")
    proj = client.post("/api/projects", headers=headers_a, json={"name": "Private Project"}).json()

    forbidden = client.post(
        f"/api/projects/{proj['id']}/uploads/init",
        headers=headers_b,
        json={"filename": "S1.bam", "total_size": 100},
    )
    assert forbidden.status_code == 403


def test_multipart_chunk_upload_and_mixed_input_rejection(client: TestClient) -> None:
    _, headers = register_user(client, email="mixed@lab.org")
    proj = client.post("/api/projects", headers=headers, json={"name": "Mixed Input Test"}).json()
    project_id = proj["id"]

    # Upload FASTQ via multipart/form-data chunk
    payload = b"@R1\nACGT\n+\nFFFF\n"
    init_res = client.post(
        f"/api/projects/{project_id}/uploads/init",
        headers=headers,
        json={"filename": "M1_R1.fastq.gz", "total_size": len(payload)},
    )
    assert init_res.status_code == 201
    uid = init_res.json()["upload_id"]
    put_res = client.put(
        f"/api/projects/{project_id}/uploads/{uid}/chunk?offset=0",
        headers=headers,
        files={"chunk": ("chunk.bin", payload, "application/octet-stream")},
    )
    assert put_res.status_code == 200
    comp1 = client.post(f"/api/projects/{project_id}/uploads/{uid}/complete", headers=headers)
    assert comp1.status_code == 200

    # Also upload a BAM file -> triggers mixed input warning and blocks run
    _, comp2 = _upload_file_chunked(client, headers, project_id, "M2.bam", b"BAMDATA" * 4)
    assert comp2.status_code == 200
    assert comp2.json()["pairing"]["detected_input_type"] == "mixed"
    assert any("Both FASTQ and BAM" in w for w in comp2.json()["pairing"]["warnings"])

    run_res = client.post(f"/api/projects/{project_id}/run", headers=headers, json={"parameters": {}})
    assert run_res.status_code == 400
    assert "mixed" in run_res.json()["detail"].lower()
