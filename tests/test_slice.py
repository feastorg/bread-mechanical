# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""A Slice's case from its slice.yaml and the format check's findings: built, or refused with every reason."""

import json
from pathlib import Path

import pytest
import yaml

from bread_case.__main__ import main
from bread_case.slice import NoCase, plan

DATA = Path(__file__).parent / "data"
FORMATS = yaml.safe_load((DATA / "bread-infra-v1.5.1-formats.yaml").read_text())
TEMPLATE = {
    "hardware": {
        "pcb": {"thickness": "1.6mm"},
        "mounting": {"pattern": "slice-S-v0"},
        "mcu": {"form_factor": "nano"},
        "core": "v1",
    }
}


def test_a_board_that_meets_its_format_gets_the_template():
    p = plan(FORMATS, TEMPLATE, [])
    assert (p.pattern, p.form_factor, p.core, p.board_t) == ("slice-S-v0", "nano", "v1", 1.6)
    assert p.params.usb_ports[0][:2] == ["-A", 36.7]


def test_findings_the_case_does_not_touch_are_ignored():
    findings = [
        {"item": "holes.keepout:R3", "level": "finding", "msg": "x"},
        {"item": "zones.front_io:J4", "level": "advisory", "msg": "x"},
        {"item": "core.buck_u", "level": "excepted", "msg": "x"},
    ]
    assert plan(FORMATS, TEMPLATE, findings).pattern == "slice-S-v0"


def test_every_reason_is_given():
    findings = [
        {"item": "zones.corner_towers:J3", "level": "finding", "msg": "J3 in the tower"},
        {"item": "holes", "level": "excepted", "msg": "moved"},
    ]
    with pytest.raises(NoCase) as e:
        plan(FORMATS, TEMPLATE, findings)
    assert len(e.value.reasons) == 2
    assert e.value.reasons[0].startswith("zones.corner_towers:J3 (J3 in the tower)")
    assert "no response" in e.value.reasons[1]


def test_no_format_no_case():
    with pytest.raises(NoCase, match="meets no format"):
        plan(FORMATS, {"hardware": {"mounting": {"pattern": None}}}, [])


def test_board_thickness_moves_the_lid():
    m = json.loads(json.dumps(TEMPLATE))
    m["hardware"]["pcb"]["thickness"] = 1.8
    assert plan(FORMATS, m, []).params.board_t == 1.8


def test_cli_builds_the_parts(tmp_path):
    (tmp_path / "slice.yaml").write_text(yaml.safe_dump(TEMPLATE))
    (tmp_path / "findings.json").write_text("[]")
    out = tmp_path / "out"
    args = ["build", "--formats", str(DATA / "bread-infra-v1.5.1-formats.yaml"), "--slice-yaml",
            str(tmp_path / "slice.yaml"), "--findings", str(tmp_path / "findings.json"), "--out", str(out)]  # fmt: skip
    assert main(args) == 0
    assert sorted(p.name for p in out.iterdir()) == ["case.json", "lid.stl", "panel.stl", "tray.stl", "usb_plug.stl"]
    assert all((out / f"{n}.stl").stat().st_size > 10_000 for n in ("tray", "lid", "panel", "usb_plug"))
    assert json.loads((out / "case.json").read_text())["case"] == ["lid", "panel", "tray", "usb_plug"]


def test_cli_refuses_with_exit_1(tmp_path):
    (tmp_path / "slice.yaml").write_text(yaml.safe_dump(TEMPLATE))
    (tmp_path / "findings.json").write_text(json.dumps([{"item": "bus", "level": "finding", "msg": "row off"}]))
    out = tmp_path / "out"
    args = ["build", "--formats", str(DATA / "bread-infra-v1.5.1-formats.yaml"), "--slice-yaml",
            str(tmp_path / "slice.yaml"), "--findings", str(tmp_path / "findings.json"), "--out", str(out)]  # fmt: skip
    assert main(args) == 1
    assert json.loads((out / "case.json").read_text())["case"] is None
    assert not list(out.glob("*.stl"))
