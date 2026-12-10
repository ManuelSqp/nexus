"""5.29: the first-person view for every agent, from an export laid out like a real one: the agents' arms under
Exports/ShooterGame/Content/Characters/<code>/S0/1P/Models (FP_Breach_New_S0_Skelmesh, Pine's three variants), the
idles in another folder (Characters_with_animation/_Core/1P/Anims/Rifle/FP_Rifle_Idle) next to the game's
FP_Core_<kind>_Idle names, poses and additive layers. Arms on another skeleton are skipped (Jett's are shown), and
`nexus build-game` says whose arms there are and which guns use which idle."""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_first_person import write_arms, write_gun, write_idle  # noqa: E402

from nexus import gamefiles as gf  # noqa: E402
from nexus.stats import fprig as fp  # noqa: E402

ROOT = Path(__file__).parents[2]
CONTENT = ("Exports", "ShooterGame", "Content")
ANIMS = ("Characters_with_animation", "_Core", "1P", "Anims")


def write_export(root: Path, pistol: bool = False) -> None:
    c = root.joinpath(*CONTENT)
    for code, stems in (("Wushu", ["FP_Wushu_S0_Skelmesh"]), ("Breach", ["FP_Breach_New_S0_Skelmesh"]),
                        ("Pine", ["FP_Pine_Mannequin_S0_Skelmesh", "FP_Pine_S0_Skelmesh", "FP_Pine_Sym_S0_Skelmesh"])):
        for stem in stems:
            write_arms(c / "Characters" / code / "S0" / "1P" / "Models" / f"{stem}.usda", stem)
    a = root.joinpath(*ANIMS)
    write_idle(a / "Rifle" / "FP_Rifle_Idle.usda")
    for rel, name in (("Rifle/FP_Core_Rifle_Idle_Pose", "FP_Core_Rifle_Idle_Pose"),
                      ("Rifle/FP_Core_Rifle_Idle_Additive", "FP_Core_Rifle_Idle_Additive"),
                      ("Grenade/FP_Core_Grenade_Idle", "FP_Core_Grenade_Idle"),
                      ("Grenade/FP_Grenade_Idle_Additive", "FP_Grenade_Idle_Additive"),
                      ("FP_Core_Rope_Idle", "FP_Core_Rope_Idle"), ("FP_Core_Rope_Idle_Subtract", "FP_Core_Rope_Idle_Subtract"),
                      ("FP_Core_Ability_IdlePose", "FP_Core_Ability_IdlePose")):
        write_idle(a.joinpath(*f"{rel}.usda".split("/")), name, frames=3)
    write_idle(root / "Characters_with_animation" / "_Core" / "Melee" / "1P" / "Anims" / "FP_Core_Melee_Knife_IdlePose.usda",
               "FP_Core_Melee_Knife_IdlePose", frames=3)
    if pistol:
        write_idle(a / "Pistol" / "FP_Core_Pistol_Idle.usda", "FP_Core_Pistol_Idle")
    g = c / "Equippables" / "Guns"
    write_gun(g / "Rifles" / "Carbine" / "S0" / "1P" / "Models" / "GN_Carbine_S0_Skelmesh.usda", "GN_Carbine_S0_Skelmesh")
    write_gun(g / "Sidearms" / "Revolver" / "S0" / "1P" / "Models" / "GN_Revolver_S0_Skelmesh.usda", "GN_Revolver_S0_Skelmesh")


def test_a_real_exports_layout(tmp_path):
    write_export(tmp_path)
    files = gf.GameFiles(tmp_path)
    arms = files.fp_models()
    assert set(arms) == {"Wushu", "Breach", "Pine"}
    assert arms["Breach"].name == "FP_Breach_New_S0_Skelmesh.usda" and arms["Pine"].name == "FP_Pine_S0_Skelmesh.usda"
    idles = files.fp_idles()
    # FP_Core_<kind>_Idle counts (core_ dropped); poses, additive and subtract layers don't
    assert set(idles) == {"fp_rifle_idle", "fp_grenade_idle", "fp_rope_idle"}
    assert idles["fp_rifle_idle"].name == "FP_Rifle_Idle.usda" and idles["fp_grenade_idle"].name == "FP_Core_Grenade_Idle.usda"
    guns = files.gun_models()
    assert fp.idle_for(guns["Carbine"], idles) == "fp_rifle_idle"
    assert fp.idle_for(guns["Revolver"], idles) is None                     # no pistol idle: the hand-placed gun
    idx = fp.build(files, fp.fp_dir(tmp_path / "out"), log=lambda *_: None)
    assert set(idx["arms"]) == {"Wushu", "Breach", "Pine"} and idx["guns"] == {"Carbine": "fp_rifle_idle"}
    assert idx["no_idle"] == ["Revolver"]
    assert set(idx["idles"]) == {"fp_rifle_idle"}                           # only the idles a gun uses are built
    assert all(v["fit"] == 1.0 for v in idx["arms"].values()) and idx["skipped"] == {}
    assert "R_WeaponPoint" in idx["idles"]["fp_rifle_idle"]["joints"]


def test_a_pistol_idle_is_picked_up_by_any_name(tmp_path):
    write_export(tmp_path, pistol=True)
    files = gf.GameFiles(tmp_path)
    assert files.fp_idles()["fp_pistol_idle"].name == "FP_Core_Pistol_Idle.usda"
    assert fp.idle_for(files.gun_models()["Revolver"], files.fp_idles()) == "fp_pistol_idle"
    # an idle alone in its kind's folder stands for that kind, whatever its name
    shutil.move(str(tmp_path.joinpath(*ANIMS, "Pistol", "FP_Core_Pistol_Idle.usda")),
                str(tmp_path.joinpath(*ANIMS, "Pistol", "FP_Core_Sidearm_Base_Idle.usda")))
    files = gf.GameFiles(tmp_path)
    assert files.fp_idles()["fp_pistol_idle"].name == "FP_Core_Sidearm_Base_Idle.usda"
    idx = fp.build(files, fp.fp_dir(tmp_path / "out"), log=lambda *_: None)
    assert idx["guns"] == {"Carbine": "fp_rifle_idle", "Revolver": "fp_pistol_idle"}
    assert idx["no_idle"] == [] and not any("no idle" in line for line in fp.summary(idx))


def test_arms_on_another_skeleton_are_skipped(tmp_path):
    write_export(tmp_path)
    f = tmp_path.joinpath(*CONTENT, "Characters", "Breach", "S0", "1P", "Models", "FP_Breach_New_S0_Skelmesh.usda")
    f.write_text(f.read_text().replace("R_Hand", "R_Claw").replace("L_Hand", "L_Claw"))
    dest = fp.fp_dir(tmp_path / "out")
    said = []
    idx = fp.build(gf.GameFiles(tmp_path), dest, log=said.append)
    assert set(idx["arms"]) == {"Wushu", "Pine"} and idx["skipped"]["Breach"]["fit"] == 0.0
    assert not (dest / "arms_breach.bin.gz").exists()
    assert any("Breach: first-person arms skipped" in s for s in said)
    assert json.loads((dest / "index.json").read_text())["skipped"]["Breach"]["fit"] == 0.0
    # the next build doesn't read them again while the file stays the same
    again = fp.build(gf.GameFiles(tmp_path), dest, log=lambda s: (_ for _ in ()).throw(AssertionError(s)))
    assert again["skipped"] == idx["skipped"] and again["arms"] == idx["arms"]
    lines = fp.summary(idx)
    assert lines[0] == "first person: arms for 2 agents: Pine, Wushu"
    assert "Breach (0%)" in lines[1] and "Jett's are shown instead" in lines[1]
    assert "first person: fp_rifle_idle: Carbine" in lines
    assert lines[-1] == "first person: no idle in the export for these, so they keep the hand-placed gun: Sheriff"
    assert fp.summary({}) == ["first person: no first-person arms or idles in the export (docs/recordings-and-replays.md › First-person view)"]


def test_build_game_prints_it(tmp_path, capsys):
    from argparse import Namespace

    from nexus.cli import cmd_build_game
    write_export(tmp_path / "game")
    cmd_build_game(None, Namespace(data=str(tmp_path), force=False, map="", no_agents=False))
    out = capsys.readouterr().out
    assert "first person: arms for 3 agents: Breach, Pine, Wushu" in out and "first person: fp_rifle_idle: Carbine" in out


def test_texts_and_version():
    import nexus
    assert tuple(map(int, nexus.__version__.split("."))) >= (5, 29, 0)
    assert "## 5.29.0" in (ROOT / "CHANGELOG.md").read_text()
    assert "FP_Core_Pistol_Idle" in (ROOT / "docs" / "recordings-and-replays.md").read_text()   # the README links to docs/
