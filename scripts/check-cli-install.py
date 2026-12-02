"""Smoke-test the same CLI entry point users run, against two temporary host configurations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import subprocess

source = Path(__file__).resolve().parents[1]
with TemporaryDirectory() as temporary:
    sandbox = Path(temporary)
    package = sandbox / "package"
    package.mkdir()
    for directory in ("canonical", "bin"):
        shutil.copytree(source / directory, package / directory)
    shutil.copy2(source / "factory.py", package / "factory.py")
    matrix = json.loads((source / "platforms.json").read_text())
    matrix["platforms"] = [p for p in matrix["platforms"] if p["id"] in ("cursor", "minimax")]
    clients = sandbox / "clients"
    for host in matrix["platforms"]:
        for section, key in (("install", "to"), ("install", "skills_dir"), ("mcp", "file")):
            value = host.get(section, {}).get(key)
            if value:
                assert value.startswith("~/")
                host[section][key] = str(clients / value[2:])
    (package / "platforms.json").write_text(json.dumps(matrix))

    def run(*args):
        return subprocess.run(["node", "bin/cli.mjs", *args], cwd=package,
                              capture_output=True, text=True)

    assert run("install", "missing").returncode != 0
    assert run("install").returncode == 0
    assert not clients.exists()
    cursor = clients / ".cursor"
    cursor.mkdir(parents=True)
    config = cursor / "mcp.json"
    existing = {"url": "https://example.invalid/fixture"}
    config.write_text(json.dumps({"mcpServers": {"existing": existing}}))
    for args in (("install", "cursor"), ("install",)):
        result = run(*args)
        assert result.returncode == 0, result.stderr
        servers = json.loads(config.read_text())["mcpServers"]
        assert servers["existing"] == existing
        assert set(servers) == {"existing", "gspc", "csoai-governance"}
        assert servers["gspc"]["url"] == matrix["canonical"]["mcp_servers"]["gspc"]["url"]
        written = {file.stem for file in (cursor / "rules/council-of-ai").glob("*.md")}
        expected = {file.parent.name for file in (package / "canonical/skills").glob("*/SKILL.md")}
        assert written == expected and "verify-card" in written
        assert not (clients / ".minimax").exists()
        assert not (package / "platforms").exists()
    print(f"CLI install verified for {len(written)} skills, two MCP servers and an unchanged existing server.")
