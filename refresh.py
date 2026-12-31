"""Update existing entries only. Never run or redistribute the downloaded programs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import tempfile
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, urlopen
from zipfile import ZipFile

FILE = Path(__file__).with_name("apps.json")
MAX_SIZE = 1200 * 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def num(value):
    require(re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", value), "unexpected version")
    parts = value.split(".")
    return tuple(map(int, parts)) + (0,) * max(0, 5 - len(parts))


def validate(feed):
    apps = feed["apps"]
    require(len(apps) == len({a["bundleIdentifier"] for a in apps}) == 21, "wrong app count")
    for a in apps:
        v = a["versions"][0]
        require(a["name"] and a["bundleIdentifier"] and v["minOSVersion"], "missing fields")
        require(0 < v["size"] <= MAX_SIZE, "size out of range")
        require(v["downloadURL"].startswith("https://") and urlsplit(v["downloadURL"]).path.endswith(".ipa"), "invalid link")
        require(all(a[k] == v[k] for k in ("version", "size", "downloadURL")), "inconsistent entry")
        require(a["versionDate"] == v["date"], "inconsistent date")
        num(v["version"])
        if a["name"] == "AnimeFlow":
            require(a["bundleIdentifier"] == "com.ligg.animeflow", "wrong AnimeFlow ID")


def request(url, timeout=25):
    headers = {"User-Agent": "LC-Source/1.0 (duolaxing)"}
    # Only use the Actions token with the GitHub API, never with a file host.
    if url.startswith("https://api.github.com/repos/") and os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    return urlopen(Request(url, headers=headers), timeout=timeout)


def document(url):
    if os.name == "nt" and url in {"https://tv.lanerc.app/", "https://v.lanerc.app/"}:
        # Schannel can retrieve missing intermediate certificates. Keep verification enabled.
        program = str(Path(os.environ["SystemRoot"]) / "System32" / "curl.exe")
        data = subprocess.check_output([program, "--fail", "--silent", "--show-error",
                                        "--location", "--proto", "=https", "--max-time", "35",
                                        "--max-filesize", "4194304", url], timeout=42)
        return data.decode("utf-8")
    with request(url) as r:
        return r.read(4 * 1024**2).decode("utf-8")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        link = dict(attrs).get("href") or ""
        if tag == "a" and urlsplit(link).path.lower().endswith(".ipa"):
            self.urls.add(link)


def candidate(a):
    name = a["name"]
    if name == "轻悦时光":
        entries = json.loads(document("http://down.qread.xyz/api/public/bootstrap"))["releases"]
        # The catalog is HTTP. Pin the HTTPS origin, repository, path and filename.
        rel = max((e for e in entries if e["platform"] == "ios" and re.fullmatch(r"\d+(\.\d+)+", e["version"])
                   and any(x["kind"] == "ipa" for x in e["assets"])), key=lambda r: num(r["version"]))
        asset, = [x for x in rel["assets"] if x["kind"] == "ipa"]
        prefix = "https://gitcode.com/q9uo123/qysg/releases/download/" + rel["version"] + "/"
        require(re.fullmatch(re.escape(prefix) + r"ios[0-9]*\.ipa", asset["url"]), "unexpected GitCode asset")
        return asset["url"], asset["size"], "sha256:" + asset["sha256"], rel["date"]
    if name in ("Guoguo", "Lanerc"):
        pages = [a["website"]]
        if name == "Lanerc":
            pages.append("https://v.lanerc.app/")
        for page in pages:
            try:
                parser = Links()
                parser.feed(document(page))
                url, = parser.urls
                break
            except (OSError, ValueError) as error:
                print(name, page, str(error)[:140])
                if page == pages[-1]:
                    raise
        url = urljoin(a["website"], url)
        old = urlsplit(a["downloadURL"])
        u = urlsplit(url)
        require(u.scheme == "https" and u.netloc == old.netloc and not u.query and not u.fragment, "changed download host")
        require(u.path.rsplit("/", 1)[0] == old.path.rsplit("/", 1)[0], "changed path")
        return url, None, None, None
    repo = a["website"].removeprefix("https://github.com/").removesuffix("/releases")
    require(re.fullmatch(r"[\w.-]+/[\w.-]+", repo), "invalid repository")
    rel = json.loads(document("https://api.github.com/repos/" + repo + "/releases/latest"))
    require(not rel["prerelease"] and not rel["draft"] and
            not re.search(r"alpha|beta|preview|nightly|(?:^|[.\d_-])rc\d*", rel["tag_name"], re.I), "preview release")
    asset, = [x for x in rel["assets"] if x["name"].lower().endswith(".ipa")]
    url = asset["browser_download_url"]
    require(url.lower().startswith("https://github.com/" + repo.lower() + "/releases/download/"), "repository changed")
    return url, asset["size"], asset["digest"], rel["published_at"]


def inspect(url, size, digest, date):
    sha = hashlib.sha256()
    with tempfile.TemporaryFile() as f:
        with request(url, 90) as r:
            require(r.url.startswith("https://"), "insecure redirect")
            if not date:
                date = (parsedate_to_datetime(r.headers["Last-Modified"]) if r.headers.get("Last-Modified")
                        else datetime.now(timezone.utc)).date().isoformat()
            while chunk := r.read(1024**2):
                require(f.tell() + len(chunk) <= (size or MAX_SIZE), "unexpected length")
                sha.update(chunk)
                f.write(chunk)
        count = f.tell()
        actual = "sha256:" + sha.hexdigest()
        require(not size or count == size, "length mismatch")
        require(not digest or digest == actual, "digest mismatch")
        with ZipFile(f) as archive:
            item, = [entry for entry in archive.infolist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", entry.filename)]
            require(item.file_size < 2 * 1024**2, "oversized metadata")
            info = plistlib.loads(archive.read(item))
    return info, count, actual, date


def check(a):
    old = a["versions"][0]
    url, size, digest, date = candidate(a)
    if a["name"] not in {"Guoguo", "Lanerc"}:
        require(digest and re.fullmatch("sha256:[0-9a-f]{64}", digest), "missing file hash")
        require(0 < size <= MAX_SIZE, "asset too large")
        if url == old["downloadURL"] and digest == old.get("assetDigest") and size == old["size"]:
            return a
    meta, count, actual, date = inspect(url, size, digest, date)
    require(meta["CFBundleIdentifier"] == a["bundleIdentifier"], "bundle ID changed")
    version, build = str(meta["CFBundleShortVersionString"]), str(meta["CFBundleVersion"])
    require(num(version) >= num(old["version"]), "downgrade blocked")
    if num(version) == num(old["version"]) and build == old["buildNumber"]:
        require(not old.get("assetDigest") or actual == old["assetDigest"], "same build replaced, review upstream")
        if url == old["downloadURL"] and old.get("assetDigest"):
            return a
    elif num(version) == num(old["version"]):
        require(num(build) > num(old["buildNumber"]), "older build")
    v = dict(version=version, date=date, size=count, downloadURL=url, buildNumber=build,
             buildVersion=build, minOSVersion=str(meta["MinimumOSVersion"]), assetDigest=actual)
    return dict(a, version=version, versionDate=date, size=count, downloadURL=url, versions=[v])


def guarded(a):
    try:
        result = check(a)
        flag = "更新" if a != result else "已检查"
        return result, flag
    except Exception as exc:
        text = str(exc).splitlines()[0][:120] if str(exc) else type(exc).__name__
        print("::warning::" + a["name"] + " / " + type(exc).__name__ + " / " + text, flush=True)
        return a, "保留原记录"


def catalog(feed):
    result = []
    for category in ("阅读", "影音", "工具"):
        result.extend([f"### {category}", "", "| 应用与上游 | 版本 | 最低 iOS | 安装包 |", "|:---|:---|:---|---:|"])
        for a in feed["apps"]:
            if a["lcCategory"] != category:
                continue
            v = a["versions"][0]
            minimum = v["minOSVersion"]
            require(re.fullmatch(r"[0-9.]+", minimum), "bad system version")
            url = v["downloadURL"].replace("(", "%28").replace(")", "%29")
            require(not re.search(r"[\\|<>\s]", url), "bad URL")
            result.append(f"| [{a['name']}]({a['website']}) | {v['version']} | {minimum} | [↓ {v['size']/1e6:.1f} MB]({url}) |")
        result.append("")
    return "\n".join(result)


def update_readme(feed):
    path = FILE.with_name("README.md")
    start, end = "<!-- apps -->", "<!-- /apps -->"
    text = path.read_text(encoding="utf-8")
    require(text.count(start) == text.count(end) == 1, "catalog markers missing")
    path.write_text(text.split(start)[0] + start + "\n" + catalog(feed) + "\n" + end +
                    text.split(end)[1], encoding="utf-8")


def monthly_report(results, now):
    """Keep the first usable catalog check in each Beijing calendar month."""
    now = now.astimezone(timezone(timedelta(hours=8)))
    reports = FILE.parent / "reports"
    path = reports / f"{now:%Y-%m}.md"
    if path.exists():
        return
    failed = sum(flag == "保留原记录" for _, flag in results)
    if failed == len(results):
        return
    updated = sum(flag == "更新" for _, flag in results)
    lines = [f"# {now:%Y-%m} 订阅源检查报告", "",
             f"北京时间 {now:%Y-%m-%d %H:%M} · 当月首次有效检查", "",
             f"共 {len(results)} 款，已核对 {len(results)-failed} 款，其中更新 {updated} 款，另有 {failed} 款沿用旧记录。", "",
             "本报告反映检查时的上游版本，不包含任何设备的安装信息。", ""]
    run = os.environ.get("GITHUB_RUN_ID", "")
    if run.isdecimal():
        lines += [f"[本次运行](https://github.com/duolaxing/LC-Source/actions/runs/{run})", ""]
    lines += ["| 应用 | 版本 | 构建号 | 检查结果 |", "|---|---|---|---|"]
    for app, flag in results:
        build = app["versions"][0].get("buildNumber", "")
        if not re.fullmatch(r"[0-9A-Za-z._-]{1,64}", str(build)):
            build = "—"
        lines.append(f"| {app['name']} | {app['version']} | {build} | {flag} |")
    reports.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    feed = json.loads(FILE.read_text(encoding="utf-8"))
    validate(feed)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(guarded, feed["apps"]))
    feed["apps"] = [a for a, _ in results]
    validate(feed)
    rows = ["|应用|版本|结果|", "|---|---|---|"] + [f"|{a['name']}|{a['version']}|{flag}|" for a, flag in results]
    print("\n".join(rows))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            print("\n".join(rows), file=f)
    require(any(flag != "保留原记录" for _, flag in results), "all upstream checks failed")
    FILE.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    update_readme(feed)
    monthly_report(results, datetime.now(timezone.utc))


if __name__ == "__main__":
    main()
