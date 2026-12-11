from app.agent.tools import build_registry
from app.agent.contracts import AgentRunRequest


def test_registry_exposes_only_expected_read_tools():
    registry = build_registry()
    descriptions = registry.describe()
    assert {item["name"] for item in descriptions} == {
        "search_party_knowledge",
        "get_my_party_profile",
        "list_my_tasks",
        "get_workflow_status",
        "generate_party_quiz",
        "read_uploaded_files",
    }
    assert all(item["risk"] == "read" for item in descriptions)


def test_tool_schemas_are_openai_compatible():
    schemas = build_registry().schemas()
    assert schemas
    assert all(item["type"] == "function" for item in schemas)
    assert all(item["function"]["parameters"]["type"] == "object" for item in schemas)


def test_agent_run_request_bounds_steps():
    request = AgentRunRequest(message="查询我的党建待办")
    assert request.max_steps == 6
    assert request.model == "deepseek-chat"
