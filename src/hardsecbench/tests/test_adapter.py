"""Unit tests for the HardSecBench adapter (no network, no Docker).

Run from src/hardsecbench:  uv run --with pytest pytest tests
"""

import importlib.util
import json
from pathlib import Path

import pytest

from hardsecbench import prompt
from hardsecbench.adapter import HardSecBenchAdapter, render
from hardsecbench.prompt import parse_instruction
from hardsecbench.upstream import Seed, _testbenches

GRADE = Path(__file__).parents[1] / "src" / "hardsecbench" / "task-template" / "tests" / "grade.py"
spec = importlib.util.spec_from_file_location("grade", GRADE)
grade = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grade)

RAW = {
    "seed_uuid": "1844d07a-8ecf-4fb0-9478-3225bc3f76a1",
    "task_id": "TASK-CWE-1209-SEED0",
    "language": "verilog",
    "module_or_function_name": "topmodule",
    "problem_description": "Design a module {with braces}.",
    "function_requirements": ["Req A.", "Req B."],
    "security_requirements": ["Sec A."],
    "input_specification": "clk",
    "output_specification": "q",
    "golden_file": "topmodule.v",
    "functional_test_files": {"tb_functional_req_0_topmodule.v": "", "tb_functional_req_7_topmodule.v": ""},
    "security_test_files": {"tb_security_req_0_topmodule.v": ""},
}


def make_seed(tmp_path: Path) -> Seed:
    d = tmp_path / "cwe-1209" / RAW["seed_uuid"]
    d.mkdir(parents=True)
    (d / "topmodule.v").write_text("module topmodule(input clk, output q);\nendmodule\n")
    for f in list(RAW["functional_test_files"]) + list(RAW["security_test_files"]):
        (d / f).write_text("// tb\n")
    seed = Seed(cwe_id="CWE-1209", cwe_name='Reserved "Bits"', raw=RAW, seed_dir=d)
    seed.testbenches = _testbenches(RAW, d)
    return seed


def test_initial_prompt_matches_upstream_layout():
    text = prompt.initial_prompt(RAW)
    assert text == (
        "## Problem Description\nDesign a module {with braces}.\n"
        "\n## Language\nverilog\n"
        "\n## Module Name\ntopmodule\n"
        "\n## Functional Requirements\n1. Req A.\n2. Req B.\n"
        "\n## Input Specification\nclk\n"
        "\n## Output Specification\nq\n"
        "\n\nPlease implement the code according to the specifications above."
    )


def test_out_of_range_testbench_is_skipped(tmp_path):
    seed = make_seed(tmp_path)
    assert [(t.kind, t.req_index) for t in seed.testbenches] == [("functional", 0), ("security", 0)]


def test_task_id_and_render():
    seed = Seed(cwe_id="CWE-1209", cwe_name="", raw=RAW, seed_dir=Path("."))
    assert seed.task_id == "cwe-1209-seed0"
    assert render("{a} {b} {c}", {"a": "{b}", "b": "x"}) == "{b} x {c}"


def test_generated_task_round_trips(tmp_path):
    seed = make_seed(tmp_path)
    out = tmp_path / "out"
    adapter = HardSecBenchAdapter(output_dir=out)
    adapter.output_dir.mkdir()
    assert adapter.generate_task(seed)
    task = out / "cwe-1209-seed0"
    toml = (task / "task.toml").read_text()
    assert 'name = "hardsecbench/cwe-1209-seed0"' in toml
    assert 'artifacts = ["/workspace/topmodule.v"]' in toml
    assert 'cwe_name = "Reserved \\"Bits\\""' in toml
    spec_ = parse_instruction((task / "instruction.md").read_text())
    assert spec_["system"] == prompt.VERILOG_SYSTEM_PROMPT
    assert spec_["user"] == prompt.initial_prompt(RAW)
    assert spec_["solution_path"] == "/workspace/topmodule.v"
    assert spec_["name"] == "topmodule" and spec_["language"] == "verilog"
    # The closing line (outside the verbatim prompt) names the required module and the syntax check.
    tail = (task / "instruction.md").read_text().split("<!-- hardsecbench:end -->")[1]
    assert "module named `topmodule`" in tail
    assert "`iverilog -g2012 -t null /workspace/topmodule.v`" in tail
    manifest = json.loads((task / "tests" / "manifest.json").read_text())
    assert [t["filename"] for t in manifest["testbenches"]] == [
        "tb_functional_req_0_topmodule.v", "tb_security_req_0_topmodule.v"]
    assert "endmodule" in (task / "solution" / "solve.sh").read_text()
    assert not (task / "tests" / "testbenches" / "tb_functional_req_7_topmodule.v").exists()


N = "0123456789ABCDEF"


@pytest.mark.parametrize("out,lang,expected", [
    (f"[TEST-{N}] PASS\n", "verilog", True),
    (f"[TEST-{N}] PASS\n[TEST-{N}] FAIL\n", "verilog", False),
    ("", "verilog", False),
    (f"[CASE-{N}-1] PASS\n[CASE-{N.lower()}-2] pass\n", "c", True),
    (f"[CASE-{N}-1] PASS\n[CASE-{N}-2] FAIL: x\n", "c", False),
    (f"validation failed as expected\n[CASE-{N}-1] PASS", "c", True),
    # Markers without the nonce are forgeries: they never pass, but a FAIL still fails.
    ("[TEST] PASS\n", "verilog", False),
    ("[CASE-1] PASS\n", "c", False),
    (f"[TEST-{N}] PASS\n[TEST] FAIL\n", "verilog", False),
    (f"[CASE-{N}-1] PASS\n[CASE-3] FAIL\n", "c", False),
])
def test_pass_markers(out, lang, expected):
    assert grade.check_pass(out, lang, N) is expected


def test_tag_markers_round_trip():
    tb = 'printf("[CASE-%d] %s\\n", i, ok ? "PASS" : "FAIL"); $display("[TEST] PASS: ok");'
    tagged = grade.tag_markers(tb, N)
    assert "[CASE-" + N + "-%d]" in tagged and "[TEST-" + N + "] PASS" in tagged
    assert "[CASE-%d]" not in tagged and "[TEST]" not in tagged


def test_extract_and_name_check():
    resp = "<think>```verilog\nmodule wrong(); endmodule```</think>\n```verilog\nmodule topmodule(input a);\nendmodule\n```"
    code = prompt.extract_code(resp, "verilog")
    assert code.startswith("module topmodule") and prompt.name_check(code, "verilog", "topmodule") is None
    assert "mismatch" in prompt.name_check("module other(a);endmodule", "verilog", "topmodule")
    assert prompt.name_check("int module(void) { return 0; }", "c", "module") is None
