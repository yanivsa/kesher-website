#!/usr/bin/env python3
"""Read-only private Drive canary check; no publish or upload authority."""
import argparse
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from io import BytesIO

API = "https://www.googleapis.com/drive/v3/files/"
ID = re.compile(r"[A-Za-z0-9_-]{10,200}")
SHA = re.compile(r"[a-f0-9]{64}")
MAX_BYTES = 256 * 1024 * 1024
FIELDS = "id,mimeType,parents,shared,permissions(type,role),size,sha256Checksum,trashed"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def get(token, file_id, query):
    if not ID.fullmatch(file_id):
        raise ValueError("invalid_file_id")
    url = API + file_id + "?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    return urllib.request.build_opener(NoRedirect()).open(req, timeout=60)

def private(row):
    permissions = row.get("permissions")
    return (row.get("shared") is False and row.get("trashed") is False
            and isinstance(permissions, list) and len(permissions) == 1
            and permissions[0].get("type") == "user"
            and permissions[0].get("role") == "owner")

def check(fetch, folder_id, file_id, expected_sha, expected_bytes):
    if not ID.fullmatch(folder_id) or not ID.fullmatch(file_id) or folder_id == file_id:
        raise ValueError("invalid_identity")
    if not SHA.fullmatch(expected_sha) or not 0 < expected_bytes <= MAX_BYTES:
        raise ValueError("invalid_expected_integrity")
    def metadata(identity):
        with closing(fetch(identity, {"fields": FIELDS})) as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("metadata_too_large")
        row = json.loads(raw)
        if row.get("id") != identity or not private(row):
            raise ValueError("privacy_or_identity_unverified")
        return row
    folder = metadata(folder_id)
    if folder.get("mimeType") != "application/vnd.google-apps.folder":
        raise ValueError("not_folder")
    media = metadata(file_id)
    if (media.get("parents") != [folder_id] or media.get("mimeType") != "video/mp4"
            or media.get("sha256Checksum") != expected_sha
            or str(media.get("size")) != str(expected_bytes)):
        raise ValueError("metadata_integrity_mismatch")
    digest, count = hashlib.sha256(), 0
    with closing(fetch(file_id, {"alt": "media"})) as stream:
        while chunk := stream.read(1024 * 1024):
            count += len(chunk)
            if count > expected_bytes:
                raise ValueError("unexpected_media_size")
            digest.update(chunk)
    if count != expected_bytes or digest.hexdigest() != expected_sha:
        raise ValueError("download_integrity_mismatch")
    # Re-check access and metadata after the download; no IDs in the report.
    if metadata(folder_id) != folder or metadata(file_id) != media:
        raise ValueError("metadata_changed_during_check")
    return {"status": "private_read_verified", "bytes": count,
            "write_access_verified": False, "release_authorized": False}

def self_test():
    folder_id, file_id = "folder-test-123", "media-test-123"
    data = b"test-canary-not-media"
    sha = hashlib.sha256(data).hexdigest()
    base = {"shared": False, "trashed": False,
            "permissions": [{"type": "user", "role": "owner"}]}
    rows = {folder_id: {**base, "id": folder_id,
                        "mimeType": "application/vnd.google-apps.folder"},
            file_id: {**base, "id": file_id, "mimeType": "video/mp4",
                      "parents": [folder_id], "size": str(len(data)), "sha256Checksum": sha}}
    def fetch(identity, query):
        return BytesIO(data if query.get("alt") == "media" else json.dumps(rows[identity]).encode())
    assert check(fetch, folder_id, file_id, sha, len(data))["status"] == "private_read_verified"
    for key, value, error in [("shared", True, "privacy_or_identity_unverified"),
                              ("parents", ["wrong-folder"], "metadata_integrity_mismatch"),
                              ("sha256Checksum", "0"*64, "metadata_integrity_mismatch")]:
        original = rows[file_id][key]
        rows[file_id][key] = value
        try:
            check(fetch, folder_id, file_id, sha, len(data))
        except ValueError as exc:
            assert str(exc) == error
        else:
            raise AssertionError("unsafe metadata accepted")
        rows[file_id][key] = original
    def corrupt(identity, query):
        return BytesIO(b"x"*len(data)) if query.get("alt") == "media" else fetch(identity, query)
    try:
        check(corrupt, folder_id, file_id, sha, len(data))
    except ValueError as exc:
        assert str(exc) == "download_integrity_mismatch"
    else:
        raise AssertionError("corrupt download accepted")
    print("private storage preflight self-test passed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    try:
        token = os.environ["KESHER_DRIVE_READ_TOKEN"]
        if not token.strip():
            raise ValueError("missing_token")
        result = check(lambda identity, query: get(token, identity, query),
                       os.environ["KESHER_DRIVE_FOLDER_ID"], os.environ["KESHER_DRIVE_CANARY_FILE_ID"],
                       os.environ["KESHER_DRIVE_CANARY_SHA256"], int(os.environ["KESHER_DRIVE_CANARY_BYTES"]))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"storage_preflight_hold: HTTP {exc.code}") from None
    except (KeyError, ValueError, OSError, TypeError, AttributeError):
        raise SystemExit("storage_preflight_hold: configuration, privacy or integrity unverified") from None
    print(json.dumps(result, sort_keys=True))

if __name__ == "__main__":
    main()
