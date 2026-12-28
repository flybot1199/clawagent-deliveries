import json
from pathlib import Path

from delivery.compliance_scan import scan_paths, scan_text

ROOT = Path(__file__).resolve().parent.parent
DELIVERY = ROOT / "delivery" / "16753"


def test_compliance_scan_clean():
    result = scan_paths()
    assert result["files_scanned"] > 0
    assert result["findings"] == []
    assert result["ok"] is True


def test_compliance_scanner_detects_secrets_and_pii():
    sample = (
        "AKIA" + "ABCDEFGHIJKLMNOP"
        + "\ncontact: tester@example.com"
        + "\nphone 13800138000"
        + "\n" + "ghp_" + "A" * 24
        + "\n-----BEGIN " + "PRIVATE KEY-----"
    )
    rules = {f["rule"] for f in scan_text(sample, "sample.txt")}
    assert {"aws_access_key", "email", "cn_phone", "github_token", "private_key"} <= rules
    hex_line = "hash " + "a1b2c3d4" * 8
    assert scan_text(hex_line, "hash.txt") == []


def test_provenance_and_license_doc_complete():
    doc = (ROOT / "docs" / "provenance_and_license.md").read_text(encoding="utf-8")
    for token in [
        "MIT",
        "CC-BY-4.0",
        "来源",
        "授权",
        "AI 模型训练",
        "真实生产数据",
        "个人隐私",
        "凭证",
        "第三方",
        "原创",
        "合成",
    ]:
        assert token in doc, token
    manifest = json.loads((DELIVERY / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["code_license"] == "MIT"
    assert manifest["content_license"] == "CC-BY-4.0"
    assert manifest["synthetic"] is True
    assert manifest["source_hashes"]
    assert manifest["docs"]["provenance_and_license"] == "docs/provenance_and_license.md"
