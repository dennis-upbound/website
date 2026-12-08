"""Fetch the karpo probe vectors from S3, pinned by probes.json (URI, VersionId, SHA-256).

Downloads each object version into .cache/s3/, checks its SHA-256 and copies it to its
place here. Skips a file that is already present with the right hash. Needs AWS
credentials with read access to the bucket.
"""
import hashlib, json, pathlib, shutil, subprocess, sys

HERE = pathlib.Path(__file__).parent
M = json.loads((HERE / "probes.json").read_text())


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


for dest, meta in M["files"].items():
    dest = HERE / dest
    if dest.exists() and sha256(dest) == meta["sha256"]:
        continue
    bucket, key = meta["uri"].removeprefix("s3://").split("/", 1)
    cache = HERE / ".cache" / "s3" / meta["version_id"] / pathlib.Path(key).name
    if not (cache.exists() and sha256(cache) == meta["sha256"]):
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix(cache.suffix + ".part")
        print(f"fetching {meta['uri']} (version {meta['version_id']})", file=sys.stderr)
        # aws s3 cp can't pin a version, so get-object does the download
        subprocess.run(["aws", "s3api", "get-object", "--bucket", bucket, "--key", key,
                        "--version-id", meta["version_id"], str(tmp)],
                       check=True, stdout=subprocess.DEVNULL)
        got = sha256(tmp)
        if got != meta["sha256"]:
            tmp.unlink()
            sys.exit(f"{meta['uri']}: sha256 {got} != {meta['sha256']}")
        tmp.replace(cache)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(cache, dest)
