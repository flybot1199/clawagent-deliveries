"""《岛建日志》——**验收测试**（逐条对应平台的 4 条验收标准）。

# 怎么跑

```bash
python3 tests/run_tests.py            # 全部 9 条
python3 tests/run_tests.py test_ac3   # 只跑名字里带 test_ac3 的
```

# 逐条对应（标准 ↔ 测试函数）

| 验收标准 | 测试函数 |
| --- | --- |
| 1. 交付一套「独立中型项目·试玩评审」材料并附结构/格式说明 | `test_ac1_bundle_complete_and_format_documented`、`test_ac1_order_doc_acceptance_mapping_and_reproducible` |
| 2. 工程能运行 / 轨迹三要素可对齐 / 评审可定位到版本场景 | `test_ac2_engine_runs_deterministically_across_scenes`、`test_ac2_trajectory_three_elements_aligned`、`test_ac2_reviews_locate_version_and_scene`、`test_ac2_config_driven_and_no_hardcoded_tunables`、`test_ac2_web_export_serves_on_documented_port_and_matches_python` |
| 3. 写明可供量 | `test_ac3_supply_capacity_quantified` |
| 4. 附来源与授权说明 | `test_ac4_sources_and_licensing_traceable` |

# 规矩

- **只用标准库**（评审的机器上不一定装了 pytest）
- 断言的是**交付物本身**（文件、轨迹、评审表、授权登记），不是「跑得通就算」
- 每条测试的失败信息都要能指出**差在哪**（哪个文件、哪一行、差多少）
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "island-builder"))

import engine  # noqa: E402
import recorder as recorder_mod  # noqa: E402


# ---- 小工具 -------------------------------------------------------------

def _read(rel: str) -> str:
    with open(os.path.join(ROOT, rel), "r", encoding="utf-8") as fh:
        return fh.read()


def _path(rel: str) -> str:
    return os.path.join(ROOT, rel)


def _run(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable] + list(args), cwd=ROOT,
                          capture_output=True, text=True, timeout=timeout)


def _config() -> dict:
    return engine.load_config()


def _wait_port_free(host: str, port: int, timeout: float = 15.0) -> None:
    """等端口空出来（能绑上才算空）⇒ ⇒ 免得「刚跑完一次」时端口占用假失败。"""
    import socket
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((host, port))
            return
        except OSError:
            time.sleep(0.3)
    raise AssertionError("端口 %s:%d 一直被占着 ⇒ 兜底构建起不来" % (host, port))


def _summary(scene: str) -> dict:
    """跑一个场景，拿到汇总（不落盘）。"""
    cfg = _config()
    scenes = engine.load_scenes()
    session = engine.RunSession(None, scene, cfg, scenes)
    rec = recorder_mod.Recorder(cfg, scene)
    recorder_mod.run_and_record(session, rec)
    out = session.summary()
    out["records"] = len(rec.records)
    return out


# ---- 标准 1：材料齐备 + 结构/格式说明 ------------------------------------

BUNDLE = [
    "island-builder/engine.py",
    "island-builder/recorder.py",
    "island-builder/render.py",
    "island-builder/run_session.py",
    "island-builder/config.json",
    "island-builder/scenes.json",
    "island-builder/README.md",
    "island-builder/CHANGELOG.md",
    "island-builder/assets",
    "SOURCES.md",
    "design-draft.md",
    "review-log.md",
    "supply-capacity.md",
    "trajectory/events.jsonl",
    "trajectory/run-001.mpc",
    "trajectory/frames",
    "web-export/index.html",
    "web-export/engine.js",
    "web-export/config.js",
    "web-export/run_headless.js",
    "web-export/serve.py",
    "scripts/verify_delivery.py",
    "scripts/verify_trajectory.py",
    "scripts/verify_sources.py",
    "scripts/verify_config.py",
    "scripts/gen_assets.py",
    "scripts/build_web_config.py",
    "tests/test_acceptance.py",
    "tests/run_tests.py",
    "docs/orders/16744.md",
    "README.md",
]


def test_ac1_bundle_complete_and_format_documented():
    """标准 1：交付物齐备，且**结构/格式说明**逐文件解释得清。"""
    missing = [p for p in BUNDLE if not os.path.exists(_path(p))]
    assert not missing, "交付物缺失: %s" % "、".join(missing)

    readme = _read("README.md")
    for marker in ("目录树", "字段", "回放"):
        assert marker in readme, "README.md 里没有「%s」这一节（结构/格式说明不全）" % marker

    eng_readme = _read("island-builder/README.md")
    for marker in ("字段", "场景", "轨迹"):
        assert marker in eng_readme, "island-builder/README.md 里没有「%s」" % marker

    # 目录树里出现的每个顶层目录都要真的在
    for folder in ("island-builder", "web-export", "trajectory", "scripts", "tests", "docs"):
        assert os.path.isdir(_path(folder)), "目录树里写的 %s/ 不存在" % folder

    # 素材：6 PNG + 3 WAV
    assets = sorted(f for f in os.listdir(_path("island-builder/assets"))
                    if not f.startswith("."))
    pngs = [a for a in assets if a.endswith(".png")]
    wavs = [a for a in assets if a.endswith(".wav")]
    assert len(pngs) == 6, "PNG 纹理应有 6 张，实际 %d 张" % len(pngs)
    assert len(wavs) == 3, "WAV 音效应有 3 段，实际 %d 段" % len(wavs)


def test_ac1_order_doc_acceptance_mapping_and_reproducible():
    """标准 1（另一半）：交付说明里的**验收↔测试映射**自洽且可复现。"""
    doc = _read("docs/orders/16744.md")

    # ① 映射表里的每个测试函数名都要**真的存在**（防「写了个名字但没这测试」）
    refs = re.findall(r"test_ac\d_[a-z0-9_]+", doc)
    assert refs, "docs/orders/16744.md 里没有验收↔测试映射"
    here = _read("tests/test_acceptance.py")
    for ref in sorted(set(refs)):
        assert ("def %s(" % ref) in here, "交付说明引用了不存在的测试: %s" % ref

    # ② 四条标准都要在映射表里出现
    for idx in range(1, 5):
        assert ("标准 %d" % idx) in doc, "交付说明里没有「标准 %d」" % idx

    # ③ 复现命令要写全（评审照着敲就能复现）
    for cmd in ("scripts/verify_delivery.py", "scripts/verify_trajectory.py",
                "scripts/verify_sources.py", "scripts/verify_config.py",
                "tests/run_tests.py"):
        assert cmd in doc, "交付说明里没有复现命令 %s" % cmd

    # ④ 交付说明里引用的路径都要存在
    for rel in re.findall(r"`([a-zA-Z0-9_./-]+\.(?:md|py|json|js|html|jsonl|mpc))`", doc):
        if rel.startswith("http"):
            continue
        assert os.path.exists(_path(rel)), "交付说明引用了不存在的文件: %s" % rel


# ---- 标准 2：工程能跑 / 三要素对齐 / 评审可定位 ----------------------------

def test_ac2_engine_runs_deterministically_across_scenes():
    """标准 2（工程能运行）：同场景**两次跑结果一致**，不同场景结果不同。"""
    scenes = [s["name"] for s in engine.load_scenes()["scenes"]]
    assert len(scenes) >= 2, "场景少于 2 个，跨场景比对无从谈起"

    digests = {}
    for name in scenes:
        first = _summary(name)
        second = _summary(name)
        assert first["digest"] == second["digest"], \
            "场景 %s 两次跑的摘要不一致（不可复现）: %s vs %s" % (name, first["digest"], second["digest"])
        for key in ("placed", "energy", "errors", "status", "goal"):
            assert first[key] == second[key], "场景 %s 的 %s 两次跑不一致" % (name, key)
        assert first["records"] == _config()["engine"]["frames_per_run"], \
            "场景 %s 的帧数不是 %d" % (name, _config()["engine"]["frames_per_run"])
        assert first["status"] == "won", "场景 %s 没达成目标（status=%s）" % (name, first["status"])
        digests[name] = first["digest"]

    assert len(set(digests.values())) == len(digests), \
        "不同场景算出了同一个摘要（场景定义没起作用）: %s" % digests

    # 越界建造必须被拒（且要记账）
    cfg = _config()
    session = engine.RunSession(None, scenes[0], cfg, engine.load_scenes())
    res = session.place_block(cfg["engine"]["grid_size"], 0, "wood")
    assert not res["ok"] and res["reason"] == "out_of_bounds", \
        "越界建造没有被拒: %s" % res
    assert session.errors == 1, "越界建造没有记进错误计数"


def test_ac2_trajectory_three_elements_aligned():
    """标准 2（三要素对齐）：逐帧三要素齐备，且 MPC 时间码与事件时间戳对齐。"""
    cfg = _config()
    want = int(cfg["engine"]["frames_per_run"])
    tol = float(cfg["engine"]["alignment_tolerance_ms"])

    proc = _run("scripts/verify_trajectory.py")
    assert proc.returncode == 0, "verify_trajectory 没过:\n%s%s" % (proc.stdout, proc.stderr)

    records = [json.loads(ln) for ln in _read("trajectory/events.jsonl").splitlines() if ln.strip()]
    assert len(records) == want, "events.jsonl 有 %d 行，应为 %d" % (len(records), want)

    missing = 0
    for rec in records:
        for field in ("frame", "input", "visible_action", "result_state"):
            if rec.get(field) in (None, ""):
                missing += 1
                break
    assert missing <= int(cfg["engine"]["max_missing_frames"]), \
        "缺三要素的帧有 %d 帧（上限 %d）" % (missing, cfg["engine"]["max_missing_frames"])

    fps = int(cfg["recorder"]["timecode_fps"])
    for rec in records:
        tc = recorder_mod.timecode_from_frame(int(rec["frame"]), fps)
        delta = abs(recorder_mod.timecode_to_ms(tc, fps) - float(rec["t_ms"]))
        assert delta <= tol, "帧 %s 的时间码偏差 %.1fms > %.1fms" % (rec["frame"], delta, tol)

    # 帧号必须连续（0..N-1），否则播放清单对不上
    frames = [int(r["frame"]) for r in records]
    assert frames == list(range(want)), "帧号不连续（轨迹对不上画面）"

    mpc_entries = [ln for ln in _read("trajectory/run-001.mpc").splitlines()
                    if ln.startswith("FILE:")]
    assert len(mpc_entries) == want, "MPC 条目 %d 条，应为 %d" % (len(mpc_entries), want)


def test_ac2_reviews_locate_version_and_scene():
    """标准 2（评审可定位）：每条评审都绑**版本 SHA** 与**场景名**。"""
    text = _read("review-log.md")
    entries = re.split(r"^###\s", text, flags=re.M)[1:]
    assert len(entries) >= 4, "评审只有 %d 条（要求 ≥ 4）" % len(entries)

    scene_names = [s["name"] for s in engine.load_scenes()["scenes"]]
    changelog = _read("island-builder/CHANGELOG.md")
    changelog_nums = [int(n) for n in re.findall(r"^##\s+(\d+)\.", changelog, flags=re.M)]
    assert changelog_nums, "island-builder/CHANGELOG.md 里没有版本记录条目"

    for entry in entries:
        shas = re.findall(r"\b[0-9a-f]{40}\b", entry)
        assert shas, "评审条目里没有版本 SHA:\n%s" % entry.strip()[:120]
        hit = [n for n in scene_names if n in entry]
        assert hit, "评审条目里没有场景名（场景必须在 scenes.json 里）:\n%s" % entry.strip()[:120]
        for field in ("问题类型", "复现步骤"):
            assert field in entry, "评审条目缺「%s」:\n%s" % (field, entry.strip()[:120])
        # 评审指向的版本要能在**版本历史**里找到（浅克隆也能查）
        refs = re.findall(r"版本记录\*\*：#(\d+)", entry)
        assert refs, "评审条目没有指向版本历史条目:\n%s" % entry.strip()[:120]
        for num in refs:
            assert int(num) in changelog_nums, \
                "评审指向的版本记录 #%s 不在 island-builder/CHANGELOG.md 里" % num

    # 版本 SHA 必须是**真的 commit**（完整克隆时逐个查；浅克隆里对象不在 ⇒ 查不了）
    shallow = os.path.exists(_path(".git/shallow"))
    if os.path.isdir(_path(".git")) and not shallow:
        for sha in sorted(set(re.findall(r"\b[0-9a-f]{40}\b", text))):
            proc = subprocess.run(["git", "cat-file", "-e", sha + "^{commit}"],
                                  cwd=ROOT, capture_output=True, text=True)
            assert proc.returncode == 0, "评审里写的版本 SHA %s 在仓库里找不到" % sha
    elif shallow:
        # ⚠️ **浅克隆拿不到历史对象** ⇒ ⇒ 这一步**查不了**（不是「查了通过」）
        # ⇒ ⇒ 明确说出来（上面已用版本记录编号做了克隆无关的核对）。
        print("（浅克隆：历史对象不在本地，版本 SHA 的 commit 对象核对跳过；"
              "版本记录编号的核对照常）")


def test_ac2_config_driven_and_no_hardcoded_tunables():
    """标准 2（可调）：参数只写在 `config.json`，代码里不写死。"""
    proc = _run("scripts/verify_config.py")
    assert proc.returncode == 0, "verify_config 没过:\n%s%s" % (proc.stdout, proc.stderr)
    assert "literal_violations=0" in proc.stdout, "verify_config 的结论里没有 literal_violations=0"

    # 浏览器侧的配置必须与工程配置一致（兜底构建读的是同一份参数）
    check = _run("scripts/build_web_config.py", "--check")
    assert check.returncode == 0, "web-export/config.js 与 config.json 不同步"

    # 改一个参数 ⇒ 行为跟着变（证明参数真的驱动行为）
    cfg = _config()
    tweaked = json.loads(json.dumps(cfg))
    tweaked["engine"]["grid_size"] = int(cfg["engine"]["grid_size"]) + 1
    session = engine.RunSession(None, "scene-harbor-build", tweaked, engine.load_scenes())
    assert session.size == tweaked["engine"]["grid_size"], "改了 grid_size 但行为没跟着变"
    assert session.size != int(cfg["engine"]["grid_size"]), "改了 grid_size 却没生效"


def test_ac2_web_export_serves_on_documented_port_and_matches_python():
    """标准 2（兜底构建）：浏览器侧**能起**（README 写的端口），且与核心**同构**。"""
    cfg = _config()
    host = cfg["web"]["host"]
    port = int(cfg["web"]["port"])

    # ① 端口必须是 README/交付说明里写的那个（口径一致）
    readme = _read("README.md")
    assert str(port) in readme, "README.md 里没写兜底构建的端口 %d" % port

    # ② 起服务器 ⇒ 能取到页面
    # ⚠️ **先等端口空出来**（上一次刚退出时端口可能还在 TIME_WAIT）⇒ ⇒
    #    否则「连着跑两遍」会因为端口占用而**假失败**。
    _wait_port_free(host, port)
    proc = subprocess.Popen([sys.executable, "web-export/serve.py"],
                            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        page = None
        for _ in range(50):
            time.sleep(0.2)
            try:
                with urllib.request.urlopen("http://%s:%d/web-export/index.html" % (host, port),
                                            timeout=5) as resp:
                    page = resp.read().decode("utf-8")
                break
            except Exception:  # noqa: BLE001 —— 还没起来就再等
                continue
        assert page is not None, "兜底构建在 %s:%d 起不来（README 的启动命令不管用）" % (host, port)
        assert "config.js" in page, "兜底页面没有加载 config.js"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    # ③ 与 Python 核心**同构**：有 node 就逐字段比；没有就做结构核对
    fixture_path = _path("tests/fixtures/expected_summary.json")
    expected = json.loads(open(fixture_path, encoding="utf-8").read())
    actual = _summary(expected["scene"])
    for key in ("placed", "energy", "errors", "goal", "status", "digest"):
        assert actual[key] == expected[key], \
            "核心跑出来的 %s 与基准不一致: %s vs %s" % (key, actual[key], expected[key])

    node = shutil.which("node")
    if node:
        out = subprocess.run([node, "web-export/run_headless.js", "--scene", expected["scene"]],
                             cwd=ROOT, capture_output=True, text=True, timeout=300)
        assert out.returncode == 0, "兜底构建跑不起来:\n%s%s" % (out.stdout, out.stderr)
        js = json.loads(out.stdout.strip().splitlines()[-1])
        for key in ("placed", "energy", "errors", "goal", "status", "digest"):
            assert js[key] == actual[key], \
                "兜底构建与核心不一致（%s: %s vs %s）" % (key, js[key], actual[key])
    else:
        # 没有 node ⇒ 不能跑同构比对 ⇒ **必须**做结构核对（不许悄悄放过）
        py = _read("island-builder/engine.py")
        js = _read("web-export/engine.js")
        for reason in ("out_of_bounds", "occupied", "no_energy"):
            assert reason in py and reason in js, \
                "兜底构建与核心的拒绝规则不一致（缺 %s）" % reason
        assert "sha256" in js and "sha256" in py, "两端的摘要算法不一致"


# ---- 标准 3：可供量 -----------------------------------------------------

def test_ac3_supply_capacity_quantified():
    """标准 3：可供量**量化到月**，且与 `config.json` 一致。"""
    cfg = _config()
    monthly = int(cfg["supply"]["monthly_sets"])
    days = float(cfg["supply"]["per_set_days"])
    text = _read("supply-capacity.md")

    assert ("每月 %d 套" % monthly) in text, "supply-capacity.md 没写「每月 %d 套」" % monthly
    assert ("%s 天" % days) in text or ("%.1f 天" % days) in text, \
        "supply-capacity.md 没写单套交付时间（%s 天）" % days
    assert "修订" in text, "supply-capacity.md 没写修订轮次"
    assert str(int(cfg["supply"]["revision_rounds"])) in text, \
        "supply-capacity.md 没写修订轮次（%d 轮）" % int(cfg["supply"]["revision_rounds"])
    # 本单交付 1 套
    assert "本单" in text, "supply-capacity.md 没写本单交付量"


# ---- 标准 4：来源与授权 -------------------------------------------------

def test_ac4_sources_and_licensing_traceable():
    """标准 4：每个素材都有来源 / 版权 / 许可证 / 覆盖范围，且哈希对得上。"""
    proc = _run("scripts/verify_sources.py")
    assert proc.returncode == 0, "verify_sources 没过:\n%s%s" % (proc.stdout, proc.stderr)

    text = _read("SOURCES.md")
    assets = sorted(f for f in os.listdir(_path("island-builder/assets"))
                    if not f.startswith("."))
    for name in assets:
        assert name in text, "SOURCES.md 没登记素材 %s" % name

    # 授权覆盖范围必须写明 AI 训练 / 评测 / 改写加工
    for keyword in ("训练", "评测", "改写"):
        assert keyword in text, "SOURCES.md 里没有「%s」（授权覆盖范围没写全）" % keyword

    # 硬红线：不得出现真实生产数据 / 个人隐私 / 有效凭证的痕迹
    for forbidden in ("password", "api_key", "身份证", "手机号"):
        assert forbidden.lower() not in text.lower(), \
            "SOURCES.md 里出现了不该出现的东西: %s" % forbidden
