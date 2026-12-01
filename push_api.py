"""从 git credential manager 读取 token，用 GitHub REST API 同步本地提交（绕过 git push 的 SSL/代理故障）"""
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
    raise RuntimeError("no token in git credential")

TOKEN = get_token()

def api(method, path, payload=None, timeout=180):
    req = urllib.request.Request(
        f"{API}{path}", method=method,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={"Authorization": "Bearer " + TOKEN,
                 "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json", "User-Agent": "push-script"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print(f"API {method} {path} 失败: {e.code} {e.read().decode()[:400]}", flush=True)
        sys.exit(1)

def git(*args):
    return subprocess.check_output(["git", *args], text=True)

remote = api("GET", "/commits/main")
remote_sha, base_tree = remote["sha"], remote["commit"]["tree"]["sha"]
print(f"远端 HEAD: {remote_sha[:7]}, 基树: {base_tree[:7]}", flush=True)

local_head = git("rev-parse", "HEAD").strip()
diff = subprocess.run(["git", "diff", "--name-status", remote_sha, local_head],
                      capture_output=True, text=True).stdout
# 加上未跟踪文件
untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"],
                           capture_output=True, text=True).stdout.strip().splitlines()
if not diff.strip() and not untracked:
    print("本地与远端无差异，无需推送", flush=True)
    sys.exit(0)

entries = []
seen = set()
for line in diff.strip().splitlines():
    if not line.strip():
        continue
    parts = line.split("\t")
    status, path = parts[0], parts[-1]
    seen.add(path)
    if status.startswith("D"):
        entries.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
        print(f"删除: {path}", flush=True)
        continue
    with open(path, "rb") as f:
        content = f.read()
    blob = api("POST", "/git/blobs", {"content": base64.b64encode(content).decode(), "encoding": "base64"})
    entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print(f"上传: {path} ({len(content)} bytes)", flush=True)
for path in untracked:
    if path in seen or not os.path.isfile(path):
        continue
    with open(path, "rb") as f:
        content = f.read()
    blob = api("POST", "/git/blobs", {"content": base64.b64encode(content).decode(), "encoding": "base64"})
    entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
    print(f"上传(新): {path} ({len(content)} bytes)", flush=True)

tree = api("POST", "/git/trees", {"base_tree": base_tree, "tree": entries})
commit = api("POST", "/git/commits", {"message": COMMIT_MSG, "tree": tree["sha"], "parents": [remote_sha]})
api("PATCH", "/git/refs/heads/main", {"sha": commit["sha"], "force": False})
print(f"推送成功！远端 main -> {commit['sha'][:7]}", flush=True)
