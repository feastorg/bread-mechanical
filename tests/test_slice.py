# SPDX-License-Identifier: GPL-3.0-or-later OR CERN-OHL-S-2.0
"""A Slice's case from its slice.yaml and the format check's findings: built, or refused with every reason."""

import copy
import json
from pathlib import Path

import pytest
import yaml

from bread_case.__main__ import main
from bread_case.slice import BadInput, NoCase, plan

DATA = Path(__file__).parent / "data"
FORMATS = yaml.safe_load((DATA / "bread-infra-v1.6.0-formats.yaml").read_text())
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
    args = ["build", "--formats", str(DATA / "bread-infra-v1.6.0-formats.yaml"), "--slice-yaml",
            str(tmp_path / "slice.yaml"), "--findings", str(tmp_path / "findings.json"), "--out", str(out)]  # fmt: skip
    assert main(args) == 0
    assert sorted(p.name for p in out.iterdir()) == ["case.json", "lid.stl", "panel.stl", "tray.stl", "usb_plug.stl"]
    assert all((out / f"{n}.stl").stat().st_size > 10_000 for n in ("tray", "lid", "panel", "usb_plug"))
    report = json.loads((out / "case.json").read_text())
    assert report["case"] == ["lid", "panel", "tray", "usb_plug"]
    assert report["height_checked"] is False and report["board_probed"] is False


def test_cli_refuses_with_exit_1(tmp_path):
    (tmp_path / "slice.yaml").write_text(yaml.safe_dump(TEMPLATE))
    (tmp_path / "findings.json").write_text(json.dumps([{"item": "bus", "level": "finding", "msg": "row off"}]))
    out = tmp_path / "out"
    args = ["build", "--formats", str(DATA / "bread-infra-v1.6.0-formats.yaml"), "--slice-yaml",
            str(tmp_path / "slice.yaml"), "--findings", str(tmp_path / "findings.json"), "--out", str(out)]  # fmt: skip
    assert main(args) == 1
    assert json.loads((out / "case.json").read_text())["case"] is None
    assert not list(out.glob("*.stl"))


def _with(**hw):
    m = copy.deepcopy(TEMPLATE)
    m["hardware"].update(hw)
    return m


def _reasons(manifest, findings=(), formats=FORMATS):
    with pytest.raises(NoCase) as e:
        plan(formats, manifest, list(findings))
    return e.value.reasons


def test_a_moved_mcu_blocks_a_case_with_a_usb_port():
    moved = [{"item": "core.mcu", "level": "finding", "msg": "A1 offset (-7.61, -2.56)"}]
    assert _reasons(TEMPLATE, moved)[0].startswith("core.mcu (A1 offset")
    pico = _with(mcu={"form_factor": "pico"})  # no USB port: the MCU's place does not matter to the case
    assert plan(FORMATS, pico, moved).form_factor == "pico"


def test_an_advisory_on_a_case_item_does_not_block():
    adv = [{"item": "zones.corner_towers:J3", "level": "advisory", "msg": "x"}]
    assert plan(FORMATS, TEMPLATE, adv).pattern == "slice-S-v0"


def test_one_line_per_distinct_reason():
    two = [{"item": "holes", "level": "excepted", "msg": "a"}, {"item": "holes", "level": "excepted", "msg": "b"}]
    assert len(_reasons(TEMPLATE, two)) == 1


def test_core_defaults_to_v0():
    m = copy.deepcopy(TEMPLATE)
    del m["hardware"]["core"]
    assert plan(FORMATS, m, []).core == "v0"


def test_a_template_the_case_cannot_make_is_refused():
    f = copy.deepcopy(FORMATS)
    f["formats"]["slice-S-v0"]["cores"]["nano"]["parts"]["mcu"]["at"][2] = 90
    assert "neither long wall" in _reasons(TEMPLATE, formats=f)[0]


def test_an_unchecked_format_is_refused(monkeypatch):
    monkeypatch.setattr("bread_case.slice.CHECKED_FORMATS", frozenset({"slice-S-v0"}))
    assert "not checked yet" in _reasons(_with(mounting={"pattern": "slice-L-v0"}))[0]


def test_an_l_board_gets_the_l_template():
    p = plan(FORMATS, _with(mounting={"pattern": "slice-L-v0"}), [])
    assert (p.params.board_E, p.params.board_A, p.params.ret_A) == ([9.1, 109.1], [-50.0, 95.0], [-56.4, 101.4])


def test_a_board_thickness_outside_the_interface_is_refused():
    assert "outside the slot interface" in _reasons(_with(pcb={"thickness": "0"}))[0]
    assert "outside the slot interface" in _reasons(_with(pcb={"thickness": 1.85}))[0]


def test_modifiers_are_refused_not_dropped():
    m = _with(enclosure={"modifiers": {"floor_reliefs": [{"x": [1, 2], "y": [1, 2], "depth": "through"}]}})
    assert "modifiers" in _reasons(m)[0]


@pytest.mark.parametrize(
    "manifest, findings",
    [
        (TEMPLATE, {}),
        (TEMPLATE, [{"item": "bus"}]),
        (TEMPLATE, ["bus"]),
        (None, []),
        ({"hardware": [1]}, []),
        (_with(pcb={"thickness": "1.6.2mm"}), []),
        (_with(mounting={"pattern": ["slice-S-v0"]}), []),
        (_with(mcu={"form_factor": ["nano"]}), []),
        (_with(core=["v1"]), []),
        (TEMPLATE, [{"item": "outline", "level": "error", "msg": "x"}]),
    ],
)
def test_bad_input(manifest, findings):
    with pytest.raises(BadInput):
        plan(FORMATS, manifest, findings)


def test_a_format_table_without_formats_is_bad_input():
    with pytest.raises(BadInput):
        plan({"formats": None}, TEMPLATE, [])


@pytest.mark.parametrize("entry", ["x", {}, None])
def test_a_malformed_format_entry_is_bad_input(entry):
    f = copy.deepcopy(FORMATS)
    f["formats"]["slice-S-v0"] = entry
    with pytest.raises(BadInput):
        plan(f, TEMPLATE, [])


@pytest.mark.parametrize("ff", ["Nano", "", "esp32"])
def test_a_form_factor_the_format_lacks_is_refused(ff):
    assert any("has no such core" in r for r in _reasons(_with(mcu={"form_factor": ff})))


def _cli(tmp_path, manifest_text, findings_text, out):
    (tmp_path / "slice.yaml").write_text(manifest_text)
    (tmp_path / "findings.json").write_text(findings_text)
    return main(["build", "--formats", str(DATA / "bread-infra-v1.6.0-formats.yaml"), "--slice-yaml",
                 str(tmp_path / "slice.yaml"), "--findings", str(tmp_path / "findings.json"), "--out", str(out)])  # fmt: skip


def test_cli_bad_input_exits_2(tmp_path):
    assert _cli(tmp_path, yaml.safe_dump(TEMPLATE), "{}", tmp_path / "a") == 2
    assert _cli(tmp_path, "", "[]", tmp_path / "b") == 2
    assert not (tmp_path / "a").exists() and not (tmp_path / "b").exists()


def test_cli_wants_an_empty_out_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "tray.stl").write_text("old")
    assert _cli(tmp_path, yaml.safe_dump(TEMPLATE), "[]", out) == 2
    assert (out / "tray.stl").read_text() == "old"


def test_cli_accepts_an_empty_out_dir(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    assert (
        _cli(tmp_path, yaml.safe_dump(TEMPLATE), json.dumps([{"item": "bus", "level": "finding", "msg": "x"}]), out)
        == 1
    )
    assert json.loads((out / "case.json").read_text())["case"] is None


def test_cli_a_failed_write_exits_2(tmp_path, monkeypatch):
    import bread_case.__main__ as cli

    calls = []

    def second_fails(shape, path, **kw):  # the first part writes, the second does not
        calls.append(path)
        Path(path).write_text("stl")
        return len(calls) < 2

    monkeypatch.setattr(cli, "export_stl", second_fails)
    out = tmp_path / "out"
    assert _cli(tmp_path, yaml.safe_dump(TEMPLATE), "[]", out) == 2
    assert list(out.iterdir()) == []
