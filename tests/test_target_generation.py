from pathlib import Path

from tester_config import TesterConfig as ConfigUnderTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def make_tester(base, hypervisors=("none",)):
    tester = ConfigUnderTest.__new__(ConfigUnderTest)

    tester.config = {
        "source": {"base": base},
        "tools": {
            "vmm": ["system"],
            "compiler": ["system"],
        },
    }

    tester.variants = [
        {
            "build": {
                "platform": "qemu",
                "arch": "x86_64",
                "build_tool": "make",
            },
            "runs": [{"run_tool": "vmm", "hypervisor": hypervisor} for hypervisor in hypervisors],
        }
    ]

    tester.target_configs = []
    return tester


def test_multiple_vmms_have_independent_configs(tmp_path):
    base = str(tmp_path)
    tester = make_tester(base)

    vmms = [
        {"type": "qemu", "path": "/usr/bin/qemu-system-x86_64"},
        {"type": "qemu", "path": "/usr/bin/qemu-system-x86_64-microvm"},
    ]

    compilers = [{"type": "gcc", "path": "/usr/bin/gcc"}]

    tester.generate_target_configs(
        plat="qemu",
        arch="x86_64",
        sys_arch="x86_64",
        sys_vmms=vmms,
        sys_compilers=compilers,
        build_tools=["make"],
        run_tools=["vmm"],
    )

    configs = tester.get_target_configs()

    assert len(configs) == 2
    assert all(config["base"] == base for config in configs)

    assert configs[0]["run"]["vmm"]["path"] == "/usr/bin/qemu-system-x86_64"
    assert configs[1]["run"]["vmm"]["path"] == "/usr/bin/qemu-system-x86_64-microvm"

    assert configs[0] is not configs[1]
    assert configs[0]["build"] is not configs[1]["build"]

    configs[0]["build"]["platform"] = "modified"

    assert configs[1]["build"]["platform"] == "qemu"

    first_runs = configs[0]["run"]["runs"]
    second_runs = configs[1]["run"]["runs"]
    expected_runs = [{"run_tool": "vmm", "hypervisor": "none"}]
    assert first_runs == second_runs == expected_runs
    assert first_runs is not second_runs

    first_runs.clear()

    assert second_runs == expected_runs


def test_single_vmm(tmp_path):
    tester = make_tester(str(tmp_path))

    tester.generate_target_configs(
        plat="qemu",
        arch="x86_64",
        sys_arch="x86_64",
        sys_vmms=[{"type": "qemu", "path": "/usr/bin/qemu-system-x86_64"}],
        sys_compilers=[{"type": "gcc", "path": "/usr/bin/gcc"}],
        build_tools=["make"],
        run_tools=["vmm"],
    )

    configs = tester.get_target_configs()

    assert len(configs) == 1
    assert configs[0]["run"]["vmm"]["path"] == "/usr/bin/qemu-system-x86_64"


def test_no_vmm(tmp_path):
    tester = make_tester(str(tmp_path))

    tester.generate_target_configs(
        plat="qemu",
        arch="x86_64",
        sys_arch="x86_64",
        sys_vmms=[],
        sys_compilers=[{"type": "gcc", "path": "/usr/bin/gcc"}],
        build_tools=["make"],
        run_tools=["vmm"],
    )

    configs = tester.get_target_configs()

    assert len(configs) == 1
    assert configs[0]["run"]["vmm"] is None
    assert configs[0]["run"]["runs"] == []


def test_run_filtering_for_different_architecture(tmp_path):
    tester = make_tester(str(tmp_path), hypervisors=("kvm", "none"))

    tester.generate_target_configs(
        plat="qemu",
        arch="x86_64",
        sys_arch="aarch64",
        sys_vmms=[{"type": "qemu", "path": "/opt/qemu-A"}],
        sys_compilers=[{"type": "gcc", "path": "/usr/bin/gcc"}],
        build_tools=["make"],
        run_tools=["vmm"],
    )

    configs = tester.get_target_configs()

    assert len(configs) == 1
    assert configs[0]["run"]["runs"] == [{"run_tool": "vmm", "hypervisor": "none"}]


def test_multiple_vmms_with_real_constructor(tmp_path):
    config_file = tmp_path / "config.yaml"
    base = tmp_path / "source"
    config_file.write_text(f"source:\n  base: {base}\n", encoding="utf-8")

    tester = ConfigUnderTest(
        variants_file=str(PROJECT_ROOT / "src/variants.yaml"),
        config_file=str(config_file),
    )

    vmms = [
        {"type": "qemu", "path": "/opt/qemu-A"},
        {"type": "qemu", "path": "/opt/qemu-B"},
    ]

    compilers = [
        {"type": "gcc", "path": "/usr/bin/gcc"},
        {"type": "clang", "path": "/usr/bin/clang"},
    ]

    tester.generate_target_configs(
        plat="qemu",
        arch="x86_64",
        sys_arch="x86_64",
        sys_vmms=vmms,
        sys_compilers=compilers,
        build_tools=["make"],
        run_tools=["vmm"],
    )

    configs = tester.get_target_configs()

    assert len(configs) == 8
    assert all(config["base"] == str(base) for config in configs)

    combinations = {(c["build"]["compiler"]["type"], c["run"]["vmm"]["path"]) for c in configs}

    assert combinations == {
        ("gcc", "/opt/qemu-A"),
        ("gcc", "/opt/qemu-B"),
        ("clang", "/opt/qemu-A"),
        ("clang", "/opt/qemu-B"),
    }

    assert len({id(c["run"]) for c in configs}) == len(configs)
    assert len({id(c["run"]["runs"]) for c in configs}) == len(configs)
