from gitscout.agent.runner import AgentRunner


def test_injects_profile_and_rebuilds():
    state = {"t": "old"}
    cap = {}

    runner = AgentRunner(
        profile_provider=lambda: state["t"],
        agent_builder=lambda *, system_prompt, skills: cap.update(sp=system_prompt) or object(),
        skills_paths=[],
    )
    runner.build()
    assert "old" in cap["sp"]
    state["t"] = "new"
    runner.rebuild()
    assert "new" in cap["sp"]


def test_thread_config():
    runner = AgentRunner(
        profile_provider=lambda: "x",
        agent_builder=lambda **k: object(),
        skills_paths=[],
    )
    assert runner.thread_config("oc42")["configurable"]["thread_id"] == "oc42"
