import json

import pytest
import roles


def test_complete_roles():
    loaded = roles.load_roles()
    assert set(loaded) == {"teacher", "auditor", "planner", "researcher", "reviewer"}
    assert all(r.objective and r.tone and r.constraints for r in loaded.values())


def test_broken_config_fails(tmp_path):
    path = tmp_path / "roles.json"
    path.write_text(json.dumps({"a": {"tone": "x"}}))
    with pytest.raises(roles.RoleError):
        roles.load_roles(path)
