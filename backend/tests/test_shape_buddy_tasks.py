import json
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

import pytest


ROOT = Path(__file__).resolve().parents[2]
TASKS = tomllib.loads((ROOT / "mise.toml").read_text())["tasks"]


def task_environment(tmp_path):
    project = tmp_path / "open-plotter"
    project.mkdir()
    binaries = tmp_path / "bin"
    binaries.mkdir()
    docker = binaries / "docker"
    docker.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$TASK_TEST_LOG"\n'
        'if [ "$TASK_TEST_FAIL" = "$1 $2" ]; then exit 1; fi\n'
    )
    docker.chmod(0o755)
    git = binaries / "git"
    git.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$TASK_TEST_LOG"\n'
        'mkdir -p "$3"\ntouch "$3/Dockerfile"\n'
    )
    git.chmod(0o755)
    log = tmp_path / "commands"
    env = {
        **os.environ,
        "PATH": f"{binaries}:{os.environ['PATH']}",
        "TASK_TEST_LOG": str(log),
        "TASK_TEST_FAIL": "",
        "SHAPEBUDDY_SOURCE_DIR": "../shape-journey",
        "SHAPEBUDDY_AI_BASE_URL": "http://provider.test/v1",
        "SHAPEBUDDY_AI_API_KEY": "test-key",
        "SHAPEBUDDY_AI_MODEL_IMAGE": "test-image",
        "SHAPEBUDDY_AI_MODEL_REFINE": "test-refinement",
    }
    return project, log, env


def run_task(name, project, env):
    return subprocess.run(
        ["sh", "-c", TASKS[name]["run"]],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
    )


def test_install_clones_only_if_missing_and_builds(tmp_path):
    project, log, env = task_environment(tmp_path)
    assert run_task("shape-buddy-install", project, env).returncode == 0
    assert run_task("shape-buddy-install", project, env).returncode == 0
    commands = log.read_text().splitlines()
    assert sum(line.startswith("clone ") for line in commands) == 1
    assert sum(line.endswith("build shapebuddy") for line in commands) == 2


def test_start_waits_for_service_and_surfaces_errors(tmp_path):
    project, log, env = task_environment(tmp_path)
    assert run_task("shape-buddy-run", project, env).returncode == 0
    commands = log.read_text().splitlines()
    assert commands[-1].endswith("up -d --wait --wait-timeout 90 shapebuddy")
    env["TASK_TEST_FAIL"] = "compose --profile"
    assert run_task("shape-buddy-run", project, env).returncode != 0


def test_start_requires_provider_configuration(tmp_path):
    project, log, env = task_environment(tmp_path)
    env.pop("SHAPEBUDDY_AI_API_KEY")
    result = run_task("shape-buddy-run", project, env)
    assert result.returncode != 0
    assert "SHAPEBUDDY_AI_API_KEY" in result.stderr
    assert not log.exists()


def test_task_dependencies_include_shape_buddy():
    assert "shape-buddy-install" in TASKS["install"]["depends"]
    assert "shape-buddy-run" in TASKS["backend-dev"]["depends"]
    assert "shape-buddy-install" in TASKS["shape-buddy-run"]["depends"]


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker Compose is not installed")
def test_compose_profile_is_optional_and_limits_service_access():
    env = {
        **os.environ,
        "SHAPEBUDDY_SOURCE_DIR": "../shape-journey",
        "SHAPEBUDDY_HOST_PORT": "18001",
        "SHAPEBUDDY_AI_BASE_URL": "http://provider.test/v1",
        "SHAPEBUDDY_AI_API_KEY": "test-key",
        "SHAPEBUDDY_AI_MODEL_IMAGE": "test-image",
        "SHAPEBUDDY_AI_MODEL_REFINE": "test-refinement",
    }

    def config(*args):
        result = subprocess.run(
            ["docker", "compose", "--env-file", "/dev/null", *args,
             "config", "--no-env-resolution", "--format", "json"],
            cwd=ROOT, env=env, capture_output=True, text=True, check=True,
        )
        return json.loads(result.stdout)

    assert "shapebuddy" not in config()["services"]
    services = config("--profile", "shapebuddy")["services"]
    service = services["shapebuddy"]
    assert service["ports"][0]["host_ip"] == "127.0.0.1"
    assert str(service["ports"][0]["published"]) == "18001"
    assert "shapebuddy-private" in service["networks"]
    assert "shapebuddy-private" in services["backend"]["networks"]
    assert "shapebuddy-private" not in services["frontend"].get("networks", {})

    for key in ("LITELLM_BASE_URL", "LITELLM_API_KEY", "LITELLM_IMAGE_MODEL", "LITELLM_REFINEMENT_MODEL"):
        container_env = {**service["environment"], key: ""}
        result = subprocess.run(
            ["/bin/sh", "-ec", service["command"][0].replace("$$", "$")], env=container_env,
            capture_output=True, text=True,
        )
        assert result.returncode != 0
        assert "SHAPEBUDDY_AI_" in result.stderr


@pytest.mark.skipif(shutil.which("mise") is None, reason="mise is not installed")
def test_mise_runs_install_before_start_with_fake_docker(tmp_path):
    _, log, env = task_environment(tmp_path)
    if not (ROOT.parent / "shape-journey" / "Dockerfile").is_file():
        pytest.skip("sibling ShapeBuddy source checkout is not present")
    result = subprocess.run(
        ["mise", "run", "shape-buddy-run"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0
    commands = log.read_text().splitlines()
    assert any(line.endswith("build shapebuddy") for line in commands)
    assert commands[-1].endswith("up -d --wait --wait-timeout 90 shapebuddy")
