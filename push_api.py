"""从 git credential 读 token，用 GitHub API 同步本地 HEAD 的全部文件到远端 main（不依赖 commit 历史）"""
import base64, json, os, subprocess, sys, urllib.request, urllib.error

REPO = "1558154330/zhongyi-baicaolin"
API = f"https://api.github.com/repos/{REPO}"
COMMIT_MSG = sys.argv[1] if len(sys.argv) > 1 else "update"

def get_token():
    out = subprocess.run(["git", "credential", "fill"],
                         input="protocol=https\nhost=github.com\n\n",
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("no token")

TOKEN = get_token()

def api(method, path, payload=None, timeout=180):
    req = urllib.request.Request(
        f"{API}{path}", method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "push-script"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print(f"API {method} {path} 失败: {e.code} {e.read().decode()[:400]}", flush=True)
        sys.exit(1)

def git(*args):
    return subprocess.check_output(["git", *args], text=True)

# 远端 main 的 tree（递归）
remote = api("GET", "/commits/main")
remote_sha = remote["sha"]
remote_tree_sha = remote["commit"]["tree"]["sha"]
rtree = api("GET", f"/git/trees/{remote_tree_sha}?recursive=1")
remote_files = {x["path"]: x["sha"] for x in rtree["tree"] if x["type"] == "blob"}
print(f"远端 HEAD {remote_sha[:7]}，文件 {len(remote_files)} 个", flush=True)

# 本地 HEAD 的文件列表（含 blob sha）
local_ls = git("ls-tree", "-r", "HEAD")
local_files = {}
for line in local_ls.splitlines():
    meta, path = line.split("\t", 1)
    mode, typ, sha = meta.split()
    local_files[path] = (mode, sha)

# 计算差异：本地有而远端无 / sha 不同 / 远端有而本地无
to_add = []   # (path, mode, content_bytes or sha)
to_del = []
for path, (mode, sha) in local_files.items():
    if remote_files.get(path) != sha:
        to_add.append((path, mode, sha))
for path in remote_files:
    if path not in local_files:
        to_del.append(path)
print(f"需新增/更新 {len(to_add)} 个，删除 {len(to_del)} 个", flush=True)

entries = []
for path, mode, sha in to_add:
    with open(path, "rb") as f:
        content = f.read()
    blob = api("POST", "/git/blobs", {"content": base64.b64encode(content).decode(), "encoding": "base64"})
    entries.append({"path": path, "mode": mode, "type": "blob", "sha": blob["sha"]})
    print(f"  上传: {path} ({len(content)} bytes)", flush=True)
for path in to_del:
    entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
    print(f"  删除: {path}", flush=True)

if not entries:
    print("无差异，无需推送", flush=True)
    sys.exit(0)

tree = api("POST", "/git/trees", {"base_tree": remote_tree_sha, "tree": entries})
commit = api("POST", "/git/commits", {"message": COMMIT_MSG, "tree": tree["sha"], "parents": [remote_sha]})
api("PATCH", "/git/refs/heads/main", {"sha": commit["sha"], "force": False})
print(f"推送成功！远端 main -> {commit['sha'][:7]}", flush=True)
