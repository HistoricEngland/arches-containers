import pytest
import os
import shutil
import json
import platform
import re
from types import SimpleNamespace
from unittest.mock import patch
from arches_containers.utils.supported_versions import (
    SUPPORTED_ARCHES_VERSIONS,
    is_version_supported,
)
from arches_containers.utils.workspace import (
    AcWorkspace, 
    AcSettings, 
    AcProject, 
    AcProjectAttributes,
    AC_DIRECTORY_NAME,
    REPLACE_TOKEN_HASH,
    _generate_project_hash,
    _version_supports_project_hash,
    validate_project_name,
)


def make_create_args(version="7.6", organization=None, branch=None, repo_name=None):
    return SimpleNamespace(
        version=version,
        organization=organization,
        branch=branch,
        repo_name=repo_name,
    )

@pytest.fixture
def temp_workspace(tmp_path):
    """Creates a temporary workspace directory"""
    os.chdir(tmp_path)
    workspace = AcWorkspace()
    yield workspace
    os.chdir("/")

@pytest.fixture
def workspace_with_project(temp_workspace):
    """Creates a workspace with a test project"""
    project_name = "test_project"
    temp_workspace.create_project(project_name, make_create_args())
    return temp_workspace, project_name

def assert_dependency_platforms(project_path, version, *, arm64_enabled):
    for filename in ("docker-compose-dependencies.yml", "docker-compose-persist-dependencies.yml"):
        with open(os.path.join(project_path, filename)) as f:
            services = re.split(r"^    [\w-]+:[ \t]*$", f.read(), flags=re.MULTILINE)

        def platform_lines(name):
            service, = [
                block for block in services
                if f"      container_name: {name}-" in block
            ]
            return re.findall(r"^      (#?platform: [^\n]+)$", service, flags=re.MULTILINE)

        assert platform_lines("db") == ["platform: linux/amd64"], filename
        expected = []
        if version.startswith("8.") or version == "7.6":
            expected = ["platform: linux/arm64" if arm64_enabled else "#platform: linux/arm64"]
        assert platform_lines("elasticsearch") == expected, filename

class TestAcWorkspace:
    def test_workspace_creation(self, temp_workspace):
        assert os.path.exists(os.path.join(temp_workspace.path, AC_DIRECTORY_NAME))

    def test_available_versions_exclude_removed_template(self, temp_workspace):
        versions = {
            entry["version"]: entry["display_name"]
            for entry in temp_workspace.list_available_versions()
        }
        assert "8.0" not in versions
        assert set(SUPPORTED_ARCHES_VERSIONS) <= versions.keys()
        assert all(versions[version] == version for version in SUPPORTED_ARCHES_VERSIONS)
        assert versions["7.5"] == "7.5 (unsupported)"

    def test_cli_create_rejects_removed_template(self, temp_workspace, monkeypatch, capsys):
        from arches_containers.main import main

        monkeypatch.setattr("sys.argv", ["act", "create", "-p", "removed_template", "-v", "8.0"])

        with pytest.raises(SystemExit) as error:
            main()

        assert error.value.code == 1
        assert "Arches version 8.0 not supported." in capsys.readouterr().out
        assert not os.path.exists(
            os.path.join(temp_workspace.path, AC_DIRECTORY_NAME, "removed_template")
        )

    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_create_project(self, temp_workspace, monkeypatch, version):
        args = make_create_args(version=version, organization="archesproject", branch="main")
        # Simulate arm64
        monkeypatch.setattr(platform, "machine", lambda: "arm64")
        project = temp_workspace.create_project("test_project", args)
        assert os.path.exists(os.path.join(temp_workspace._get_ac_directory_path(), "test_project"))
        assert project["arches_repo_organization"] == "archesproject"
        assert project["arches_repo_branch"] == "main"
        assert project[AcProjectAttributes.PROJECT_REPO_DIRECTORY.value] == "test-project"
        project_path = os.path.join(temp_workspace._get_ac_directory_path(), "test_project")
        assert_dependency_platforms(project_path, version, arm64_enabled=True)
        # Simulate amd64
        monkeypatch.setattr(platform, "machine", lambda: "x86_64")
        project2 = temp_workspace.create_project("test_project2", args)
        assert project2[AcProjectAttributes.PROJECT_REPO_DIRECTORY.value] == "test-project2"
        project_path2 = os.path.join(temp_workspace._get_ac_directory_path(), "test_project2")
        assert_dependency_platforms(project_path2, version, arm64_enabled=False)

    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_create_project_with_custom_repo_name(self, temp_workspace, version):
        project = temp_workspace.create_project(
            "test_project",
            make_create_args(version=version, repo_name="custom-repo"),
        )

        assert project[AcProjectAttributes.PROJECT_REPO_DIRECTORY.value] == "custom-repo"

    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_export_project(self, temp_workspace, tmp_path, monkeypatch, version):
        project_name = "test_project"
        repo_path = tmp_path / "test_repo"
        repo_path.mkdir()
        monkeypatch.setattr(platform, "machine", lambda: "arm64")
        temp_workspace.create_project(project_name, make_create_args(version=version))
        temp_workspace.export_project(project_name, str(repo_path))
        assert_dependency_platforms(repo_path / f".ac_{project_name}", version, arm64_enabled=False)

    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_import_project(self, temp_workspace, tmp_path, monkeypatch, version):
        project_name = "test_project"
        repo_path = tmp_path / "test_repo"
        repo_path.mkdir()
        monkeypatch.setattr(platform, "machine", lambda: "x86_64")
        temp_workspace.create_project(project_name, make_create_args(version=version))
        temp_workspace.export_project(project_name, str(repo_path))
        temp_workspace.delete_project(project_name)
        monkeypatch.setattr(platform, "machine", lambda: "arm64")
        temp_workspace.import_project(project_name, str(repo_path), new_hash=False)
        assert project_name in temp_workspace.list_projects()
        project_path = os.path.join(temp_workspace._get_ac_directory_path(), project_name)
        assert_dependency_platforms(project_path, version, arm64_enabled=True)

    def test_import_project_rewrites_paths_when_repo_dir_differs_from_project_name(self, workspace_with_project, tmp_path):
        """Importing from a directory whose name differs from project_name (e.g. act-configs structure)
        should correctly rewrite YAML paths to /.arches_containers/<project_name>."""
        workspace, project_name = workspace_with_project
        # Use a directory name that does NOT match project_name, simulating act-configs layout
        repo_path = tmp_path / "arches-her"
        repo_path.mkdir()

        workspace.export_project(project_name, str(repo_path))
        workspace.delete_project(project_name)
        workspace.import_project(project_name, str(repo_path), new_hash=False)

        compose_path = os.path.join(workspace._get_ac_directory_path(), project_name, "docker-compose.yml")
        if os.path.exists(compose_path):
            with open(compose_path) as f:
                content = f.read()
            assert f"/.arches_containers/{project_name}" in content
            assert f"/arches-her/.ac_{project_name}" not in content

    def test_import_project_rewrites_paths_when_repo_dir_differs_from_project_name(self, workspace_with_project, tmp_path):
        """Importing from a directory whose name differs from project_name (e.g. act-configs structure)
        should correctly rewrite YAML paths to /.arches_containers/<project_name>."""
        workspace, project_name = workspace_with_project
        # Use a directory name that does NOT match project_name, simulating act-configs layout
        repo_path = tmp_path / "arches-her"
        repo_path.mkdir()

        workspace.export_project(project_name, str(repo_path))
        workspace.delete_project(project_name)
        workspace.import_project(project_name, str(repo_path), new_hash=False)

        compose_path = os.path.join(workspace._get_ac_directory_path(), project_name, "docker-compose.yml")
        if os.path.exists(compose_path):
            with open(compose_path) as f:
                content = f.read()
            assert f"/.arches_containers/{project_name}" in content
            assert f"/arches-her/.ac_{project_name}" not in content

    def test_import_project_with_explicit_hash(self, workspace_with_project, tmp_path):
        workspace, project_name = workspace_with_project
        repo_path = tmp_path / "test_repo_explicit_hash"
        repo_path.mkdir()

        workspace.export_project(project_name, str(repo_path))
        workspace.delete_project(project_name)

        workspace.import_project(project_name, str(repo_path), target_hash="abcde")
        imported_project = workspace.get_project(project_name)
        assert imported_project.get_project_hash() == "abcde"

        compose_path = os.path.join(workspace._get_ac_directory_path(), project_name, "docker-compose-dependencies.yml")
        with open(compose_path) as f:
            content = f.read()
        assert "abcde" in content

    def test_import_project_prompts_for_new_hash_when_flag_omitted(self, workspace_with_project, tmp_path, monkeypatch):
        workspace, project_name = workspace_with_project
        repo_path = tmp_path / "test_repo_prompt_hash"
        repo_path.mkdir()

        original_hash = workspace.get_project(project_name).get_project_hash()
        workspace.export_project(project_name, str(repo_path))
        workspace.delete_project(project_name)

        monkeypatch.setattr("builtins.input", lambda _: "y")
        workspace.import_project(project_name, str(repo_path))

        imported_hash = workspace.get_project(project_name).get_project_hash()
        assert imported_hash != original_hash

    def test_import_project_does_not_prompt_when_config_has_no_hash_key(self, temp_workspace, tmp_path, monkeypatch):
        """Importing a config without a project_hash key should not prompt for a new hash."""
        project_name = "test_project"
        temp_workspace.create_project(project_name, make_create_args())
        repo_path = tmp_path / "test_repo_no_hash_key"
        repo_path.mkdir()

        temp_workspace.export_project(project_name, str(repo_path))
        temp_workspace.delete_project(project_name)

        # Remove the project_hash key from the exported config to simulate a legacy config
        ac_repo_path = os.path.join(repo_path, f".ac_{project_name}")
        config_path = os.path.join(ac_repo_path, "config.json")
        with open(config_path, "r") as f:
            config = json.load(f)
        config.pop(AcProjectAttributes.PROJECT_HASH.value, None)
        with open(config_path, "w") as f:
            json.dump(config, f, indent=4)

        monkeypatch.setattr("builtins.input", lambda _: (_ for _ in ()).throw(AssertionError("input() should not be called for configs without a project_hash key")))
        temp_workspace.import_project(project_name, str(repo_path))

    def test_export_project_keeps_existing_repo_hash(self, workspace_with_project, tmp_path, monkeypatch):
        workspace, project_name = workspace_with_project
        repo_path = tmp_path / "test_repo_keep_hash"
        repo_path.mkdir()

        workspace.export_project(project_name, str(repo_path))

        ac_repo_path = os.path.join(repo_path, f".ac_{project_name}")
        config_path = os.path.join(ac_repo_path, "config.json")
        with open(config_path, "r") as config_file:
            config = json.load(config_file)

        config[AcProjectAttributes.PROJECT_HASH.value] = "abcde"
        with open(config_path, "w") as config_file:
            json.dump(config, config_file, indent=4)

        monkeypatch.setattr("builtins.input", lambda _: "y")
        workspace.export_project(project_name, str(repo_path), keep_repo_hash=True)

        with open(config_path, "r") as config_file:
            exported_config = json.load(config_file)
        assert exported_config[AcProjectAttributes.PROJECT_HASH.value] == "abcde"

        compose_path = os.path.join(ac_repo_path, "docker-compose-dependencies.yml")
        with open(compose_path) as f:
            content = f.read()
        assert "abcde" in content

    def test_rehash_project_with_explicit_hash(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        workspace.rehash_project(project_name, target_hash="abcde")

        reloaded = workspace.get_project(project_name)
        assert reloaded.get_project_hash() == "abcde"

    def test_rehash_project_fails_when_containers_running(self, workspace_with_project, monkeypatch):
        workspace, project_name = workspace_with_project

        monkeypatch.setattr(
            "arches_containers.utils.workspace.has_running_project_containers",
            lambda project_name, project_name_urlsafe: True,
        )

        with pytest.raises(SystemExit):
            workspace.rehash_project(project_name)

    def test_import_project_rejects_invalid_hash(self, workspace_with_project, tmp_path):
        workspace, project_name = workspace_with_project
        repo_path = tmp_path / "test_repo_invalid_hash"
        repo_path.mkdir()

        workspace.export_project(project_name, str(repo_path))
        workspace.delete_project(project_name)

        with pytest.raises(ValueError):
            workspace.import_project(project_name, str(repo_path), target_hash="invalid")

    def test_import_project_prompt_default_yes_is_non_interactive(self, workspace_with_project, tmp_path, monkeypatch):
        workspace, project_name = workspace_with_project
        repo_path = tmp_path / "test_repo_prompt_default_yes"
        repo_path.mkdir()

        original_hash = workspace.get_project(project_name).get_project_hash()
        workspace.export_project(project_name, str(repo_path))
        workspace.delete_project(project_name)

        monkeypatch.setattr("builtins.input", lambda _: (_ for _ in ()).throw(AssertionError("input should not be called")))
        workspace.import_project(project_name, str(repo_path), prompt_default=True)

        imported_hash = workspace.get_project(project_name).get_project_hash()
        assert imported_hash != original_hash

    def test_export_project_prompt_default_no_is_non_interactive(self, workspace_with_project, tmp_path, monkeypatch):
        workspace, project_name = workspace_with_project
        repo_path = tmp_path / "test_repo_prompt_default_no"
        repo_path.mkdir()

        workspace.export_project(project_name, str(repo_path))

        monkeypatch.setattr("builtins.input", lambda _: (_ for _ in ()).throw(AssertionError("input should not be called")))
        workspace.export_project(project_name, str(repo_path), prompt_default=False)

        backup_candidates = [
            name for name in os.listdir(repo_path)
            if name.startswith(f".ac_{project_name}_")
        ]
        # Export should be cancelled without prompting, so no timestamp backup should be created.
        assert backup_candidates == []

class TestAcWorkspaceIsActiveProjectRunning:
    def test_returns_true_when_containers_running(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        workspace.get_settings().set_active_project(project_name)
        with patch("arches_containers.utils.workspace.has_running_project_containers", return_value=True):
            assert workspace.is_active_project_running() is True

    def test_returns_false_when_no_containers_running(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        workspace.get_settings().set_active_project(project_name)
        with patch("arches_containers.utils.workspace.has_running_project_containers", return_value=False):
            assert workspace.is_active_project_running() is False

    def test_returns_false_when_no_active_project(self, temp_workspace):
        temp_workspace.get_settings().clear_active_project()
        with patch("arches_containers.utils.workspace.has_running_project_containers") as mock_check:
            result = temp_workspace.is_active_project_running()
        assert result is False
        mock_check.assert_not_called()


class TestAcSettings:
    def test_settings_creation(self, temp_workspace):
        settings = temp_workspace.get_settings()
        settings.clear_active_project()
        assert settings.settings["active_project"] == ""
        assert settings.settings["host"] == "localhost"
        assert settings.settings["port"] == 8002

    def test_set_active_project(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        settings = workspace.get_settings()
        settings.set_active_project(project_name)
        assert settings.get_active_project_name() == project_name

    def test_clear_active_project(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        settings = workspace.get_settings()
        settings.set_active_project(project_name)
        settings.clear_active_project()
        assert settings.settings["active_project"] == ""

class TestAcProject:
    def test_project_creation(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        project = workspace.get_project(project_name)
        assert project.project_name == project_name

    def test_project_config_modification(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        project = workspace.get_project(project_name)
        project[AcProjectAttributes.PROJECT_ARCHES_REPO_ORGANIZATION.value] = "test_org"
        project.save()

        # Reload project to verify save
        project = workspace.get_project(project_name)
        assert project[AcProjectAttributes.PROJECT_ARCHES_REPO_ORGANIZATION.value] == "test_org"

    def test_get_project_path(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        project = workspace.get_project(project_name)
        expected_path = os.path.join(workspace._get_ac_directory_path(), project_name)
        assert project.get_project_path() == expected_path

    def test_get_project_hash_returns_hash(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        project = workspace.get_project(project_name)
        project_hash = project.get_project_hash()
        assert isinstance(project_hash, str)
        assert len(project_hash) == 5

    def test_get_project_hash_fallback_for_legacy_config(self, temp_workspace):
        # Simulate a legacy config without project_hash
        project_name = "legacy_project"
        temp_workspace.create_project(project_name, make_create_args())
        project = temp_workspace.get_project(project_name)
        # Remove the project_hash key to simulate legacy config
        del project._config[AcProjectAttributes.PROJECT_HASH.value]
        assert project.get_project_hash() == ""

    def test_get_project_hash_ignored_for_pre_7_6_even_if_present(self, temp_workspace):
        project_name = "legacy_old_version"
        temp_workspace.create_project(project_name, make_create_args(version="7.5"))
        project = temp_workspace.get_project(project_name)
        project[AcProjectAttributes.PROJECT_HASH.value] = "abcde"
        project.save()

        reloaded = temp_workspace.get_project(project_name)
        assert reloaded.get_project_hash() == ""

    def test_is_initialised_returns_false_when_repo_dir_missing(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        project = workspace.get_project(project_name)
        # repo_dir does not exist in workspace root, so is_initialised() should return False
        assert project.is_initialised() is False

    def test_is_initialised_returns_true_when_repo_dir_exists(self, workspace_with_project):
        workspace, project_name = workspace_with_project
        project = workspace.get_project(project_name)
        repo_dir = os.path.join(workspace.path, project[AcProjectAttributes.PROJECT_REPO_DIRECTORY.value])
        os.makedirs(repo_dir, exist_ok=True)
        assert project.is_initialised() is True

class TestGenerateProjectHash:
    def test_hash_is_five_chars(self):
        h = _generate_project_hash("/some/path/to/project")
        assert len(h) == 5

    def test_hash_is_hex(self):
        h = _generate_project_hash("/some/path/to/project")
        assert all(c in "0123456789abcdef" for c in h)

    def test_hash_is_deterministic(self):
        path = "/some/path/to/project"
        assert _generate_project_hash(path) == _generate_project_hash(path)

    def test_different_paths_produce_different_hashes(self):
        h1 = _generate_project_hash("/path/one")
        h2 = _generate_project_hash("/path/two")
        assert h1 != h2

class TestProjectHashInTemplates:
    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_project_hash_in_config(self, temp_workspace, version):
        project = temp_workspace.create_project("hash_test", make_create_args(version=version))
        project_hash = project.get_project_hash()
        assert len(project_hash) == 5

    @pytest.mark.parametrize("version", ["7.5", "7.4"])
    def test_pre_7_6_project_hash_is_ignored(self, temp_workspace, version):
        project = temp_workspace.create_project("legacy_hash_test", make_create_args(version=version))
        assert _version_supports_project_hash(version) is False
        assert project.get_project_hash() == ""

    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_no_hash_token_remains_in_files(self, temp_workspace, version):
        temp_workspace.create_project("myhashproj", make_create_args(version=version))
        project_path = os.path.join(temp_workspace._get_ac_directory_path(), "myhashproj")
        for root, dirs, files in os.walk(project_path):
            for fname in files:
                with open(os.path.join(root, fname)) as f:
                    content = f.read()
                assert REPLACE_TOKEN_HASH not in content, f"Token {REPLACE_TOKEN_HASH} still present in {fname}"

    @pytest.mark.parametrize("version", SUPPORTED_ARCHES_VERSIONS)
    def test_hash_present_in_compose_files(self, temp_workspace, version):
        project = temp_workspace.create_project("hashcomp", make_create_args(version=version))
        project_hash = project.get_project_hash()
        project_path = os.path.join(temp_workspace._get_ac_directory_path(), "hashcomp")
        deps_path = os.path.join(project_path, "docker-compose-dependencies.yml")
        with open(deps_path) as f:
            content = f.read()
        assert project_hash in content

    @pytest.mark.parametrize("version", ["7.5", "7.4"])
    def test_older_templates_unaffected(self, temp_workspace, version):
        # Older templates do not have {{project_hash}} tokens and should ignore hash usage.
        project = temp_workspace.create_project("oldproj", make_create_args(version=version))
        project_hash = project.get_project_hash()
        assert project_hash == ""
        # Verify config remains backward compatible for old templates.
        reloaded = temp_workspace.get_project("oldproj")
        assert reloaded.get_project_hash() == ""
        assert AcProjectAttributes.PROJECT_HASH.value not in reloaded._config
        # Verify compose files do NOT contain the hash (old templates don't use it)
        project_path = os.path.join(temp_workspace._get_ac_directory_path(), "oldproj")
        deps_path = os.path.join(project_path, "docker-compose-dependencies.yml")
        if os.path.exists(deps_path):
            with open(deps_path) as f:
                content = f.read()
            assert REPLACE_TOKEN_HASH not in content

class TestAcProjectAttributes:
    def test_project_settings_enum(self):
        assert str(AcProjectAttributes.PROJECT_NAME) == "project_name"
        assert str(AcProjectAttributes.PROJECT_NAME_URLSAFE) == "project_name_url_safe"
        assert str(AcProjectAttributes.PROJECT_ARCHES_VERSION) == "arches_version"


class TestIsVersionSupported:
    @pytest.mark.parametrize("version", ["7.6", "7.6.28", "8.1", "8.1.3"])
    def test_supported_versions(self, version):
        assert is_version_supported(version) is True

    @pytest.mark.parametrize("version", ["6.1", "6.2", "7.0", "7.1", "7.2", "7.3", "7.4", "7.5", "8.0", "8.0.10", "9.0"])
    def test_unsupported_versions(self, version):
        assert is_version_supported(version) is False

    def test_invalid_version_returns_false(self):
        assert is_version_supported("invalid") is False
        assert is_version_supported("") is False


class TestValidateProjectName:
    @pytest.mark.parametrize(
        "raw_name,expected",
        [
            ("my_project", "my_project"),
            ("My Arches Project", "my_arches_project"),
            ("v81-143-test", "v81_143_test"),
            ("a1", "a1"),
        ],
    )
    def test_valid_project_names(self, raw_name, expected):
        slugified, error = validate_project_name(raw_name)
        assert slugified == expected
        assert error is None

    @pytest.mark.parametrize("raw_name", ["81_143_test", "76-143-node", "123", "1project"])
    def test_leading_digit_rejected(self, raw_name):
        _, error = validate_project_name(raw_name)
        assert error is not None
        assert "starting with a letter" in error

    @pytest.mark.parametrize("raw_name", [None, "", "   ", "!!!", "___"])
    def test_empty_or_symbol_only_rejected(self, raw_name):
        _, error = validate_project_name(raw_name)
        assert error is not None

    @pytest.mark.parametrize("raw_name", ["class", "import", "def", "Return"])
    def test_python_keyword_rejected(self, raw_name):
        _, error = validate_project_name(raw_name)
        assert error is not None
        assert "reserved Python keyword" in error

    @pytest.mark.parametrize("invalid_name", ["81_143_test", "class", "", "!!!"])
    def test_create_project_rejects_invalid_name_without_creating_directory(self, temp_workspace, invalid_name):
        with patch("arches_containers.utils.workspace.AcOutputManager.fail", side_effect=SystemExit(1)) as mock_fail:
            with pytest.raises(SystemExit):
                temp_workspace.create_project(invalid_name, make_create_args(version="8.1"))

        mock_fail.assert_called_once()
        assert temp_workspace.list_projects() == []

    def test_cli_create_rejects_invalid_flag_name_before_version_prompt(self, monkeypatch):
        from arches_containers.main import main

        monkeypatch.setattr("sys.argv", ["arches-containers", "create", "-p", "81_143_test"])
        with patch("arches_containers.main.AcWorkspace") as mock_workspace, \
             patch("arches_containers.main.AcOutputManager") as mock_output, \
             patch("arches_containers.main._interactive_project_select") as mock_select:
            mock_output.fail.side_effect = SystemExit(1)

            with pytest.raises(SystemExit):
                main()

            mock_output.fail.assert_called_once()
            assert "81_143_test" in mock_output.fail.call_args[0][0]
            mock_select.assert_not_called()
            mock_workspace.return_value.create_project.assert_not_called()

    def test_cli_create_interactive_reprompts_on_invalid_name(self, monkeypatch):
        from arches_containers.main import main

        monkeypatch.setattr("sys.argv", ["arches-containers", "create", "-v", "8.1"])
        with patch("arches_containers.main.AcWorkspace") as mock_workspace, \
             patch("arches_containers.main.AcOutputManager") as mock_output, \
             patch("arches_containers.main._prompt_for_text", side_effect=["81_143_test", "v81_143_test"]):
            mock_workspace.return_value.create_project.return_value.project_name = "v81_143_test"

            main()

            mock_output.failed_step.assert_called_once()
            assert "81_143_test" in mock_output.failed_step.call_args[0][0]
            mock_workspace.return_value.create_project.assert_called_once()
            assert mock_workspace.return_value.create_project.call_args[0][0] == "v81-143-test"
