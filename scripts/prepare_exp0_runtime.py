"""Prepare hash-pinned portable Windows Python; no global installs or model execution."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.request
import zipfile
from verify_exp0_loading import ROOT, verify_bundle

RUNTIME = ROOT / ".runtime/exp0"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def retrieve(item):
    filename=item["filename"]
    if Path(filename).name != filename:
        raise ValueError("Invalid download filename")
    target=RUNTIME/"downloads"/filename
    if target.exists() and digest(target)==item["sha256"]:
        return filename
    temporary=target.with_suffix(target.suffix+".part")
    with urllib.request.urlopen(item["url"],timeout=90) as response,temporary.open("wb") as stream:
        while True:
            chunk=response.read(1024*1024)
            if not chunk:break
            stream.write(chunk)
    if temporary.stat().st_size != item["size_bytes"] or digest(temporary)!=item["sha256"]:
        raise ValueError("Download integrity failure: "+filename)
    temporary.replace(target)
    return filename

def extract_checked(archive,target):
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if not (target/name).resolve().is_relative_to(target.resolve()):
                raise ValueError("Archive path escapes runtime")
        bundle.extractall(target)

def main():
    verify_bundle()  # Stop before any download if a selected artifact/source mismatches.
    lock=json.loads((ROOT/"configs/exp0/downloads.lock.json").read_text(encoding="utf-8"))
    (RUNTIME/"downloads").mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for name in pool.map(retrieve,lock["files"]):print("Verified download:",name)
    env=RUNTIME/"python"
    archive=RUNTIME/"downloads/python-3.7.4-embed-amd64.zip"
    if not (env/"python.exe").exists():
        env.mkdir(parents=True,exist_ok=True)
        extract_checked(archive,env)
    else:
        with zipfile.ZipFile(archive) as bundle:
            for name in ["python.exe","python37.dll","python37.zip"]:
                if hashlib.sha256(bundle.read(name)).hexdigest()!=digest(env/name):
                    raise ValueError("Existing interpreter differs from pinned distribution: "+name)
    site=env/"Lib/site-packages";site.mkdir(parents=True,exist_ok=True)
    (env/"python37._pth").write_text("python37.zip\n.\nLib/site-packages\nimport site\n",encoding="utf-8")
    if not (site/"pip/__init__.py").exists():
        extract_checked(RUNTIME/"downloads/pip-24.0-py3-none-any.whl",site)
    print("Portable exp0 interpreter ready:",env/"python.exe")

if __name__=="__main__":main()
