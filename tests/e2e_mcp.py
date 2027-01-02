"""MCP servers: none runs before the user allows it, and all the sessions share one of each. `e2e.py` runs these too."""
import json, os, re, shutil, signal, socket, subprocess, sys, time

from e2e import PIB, ROOT, alive, call, results, say, scn
from e2e_swarm import spawn, start, until
from e2e_tui import CTRL_C, CTRL_D, DOWN, ENTER, ESC, UP, Ui, read

MOCK, CTRL_N = os.path.join(ROOT, "tests", "mcp_mock.py"), "\x0e"
CTRL_A, CTRL_X = "\x01", "\x18"


def log(box, name="mock"):
    return os.path.join(box.root, name + ".log")


def heard(box, name="mock"):
    return [json.loads(line) for line in read(log(box, name)).splitlines()] if os.path.exists(log(box, name)) else []


def methods(box, name="mock"):
    return [m["method"] for m in heard(box, name) if "method" in m]


def starts(box, name="mock"):
    return [m["started"] for m in heard(box, name) if "started" in m]


def command(box, name="mock", *modes):
    return [sys.executable, MOCK, log(box, name), *modes]


def add(box, name="mock", *modes, flags=(), check=0):
    """What the user does, who is not the model that may be running the tests."""
    return box.pib("mcp", "add", name, "--yes", *flags, "--", *command(box, name, *modes), check=check)


def configure(box, name, folder=None, modes=(), **more):
    line = command(box, name, *modes)
    path = os.path.join(folder or box.agent, "mcp.json")
    servers = json.load(open(path))["mcpServers"] if os.path.exists(path) else {}
    box.write("mcp.json", {"mcpServers": {**servers, name: {"command": line[0], "args": line[1:], **more}}}, folder or box.agent)


def use(tool, server="mock", **args):
    return call("mcp_call", server=server, tool=tool, arguments=args)


def look(search="", server="mock"):
    return call("mcp_tools", server=server, search=search)


def tools(box):
    return {t["function"]["name"]: t["function"] for t in box.mock.body()["tools"]}


def picture(box, threads):
    """An image goes to the model as one, and what can't be shown is named."""
    p = box.pib("-p", threads, "--no-session", "--model", "mockant/mock-model", scn(use("picture"), say("END")))
    sent = json.dumps(box.mock.body()["messages"][-1])
    assert p.stdout == "END\n" and '"media_type": "image/png", "data": "iVBOR' in sent and "a dot\\n[audio of type audio/wav, which pib does not show]" in sent, (p, sent)


def test_mcp_command(box):
    """`pib mcp` adds, allows, turns off and removes, and what a model runs can do none of it."""
    box.env.pop("AI_AGENT", None)
    assert "No MCP servers" in box.pib("mcp").stdout
    p = box.pib("mcp", "add", "mock", "--", *command(box), check=1)
    assert "Only the user decides" in p.stderr and not os.path.exists(os.path.join(box.agent, "mcp.json")), p
    box.env["AI_AGENT"] = "pib"
    assert "Only the user decides" in add(box, check=1).stderr and not starts(box)
    del box.env["AI_AGENT"]
    p = add(box, flags=["--env", "TOKEN=${SECRET}", "--about", "Testing things"])
    assert "It runs: " in p.stdout and "With: TOKEN=${SECRET}\n" in p.stdout and "model provider" not in p.stdout and "mock works, with 7 tools\nThe model can use all its tools: echo, " in p.stdout, p.stdout
    kept = json.load(open(os.path.join(box.agent, "mcp.json")))["mcpServers"]["mock"]
    assert kept == {"command": sys.executable, "args": command(box)[1:], "env": {"TOKEN": "${SECRET}"}, "description": "Testing things"}, kept
    assert "already one called mock" in add(box, check=1).stderr
    assert methods(box) == ["initialize", "notifications/initialized", "tools/list"] and "ended" in heard(box)[-1], heard(box)
    # What is there and pib does not know stays.
    configure(box, "other", modes=["many"], directTools=["a"], timeout=5)
    assert re.search(r"mock +7 tools, read only\n +Testing things\n[\s\S]*other +not allowed yet\n[\s\S]*pib mcp allow other", box.pib("mcp").stdout), box.pib("mcp").stdout
    assert "other works, with 60 tools" in box.pib("mcp", "allow", "other", "--yes").stdout
    box.pib("mcp", "off", "other", "--yes")
    assert json.load(open(os.path.join(box.agent, "mcp.json")))["mcpServers"]["other"]["directTools"] == ["a"]
    assert re.search(r"other +off\n", box.pib("mcp").stdout) and "other" not in box.pib("mcp", "check").stdout
    # Another command is another server, and it has to be allowed again.
    configure(box, "mock", modes=["mute"])
    assert re.search(r"mock +changed since you allowed it", box.pib("mcp").stdout)
    assert "does not run: changed since you allowed it" in box.pib("mcp", "check", "mock", check=1).stderr
    box.pib("mcp", "remove", "mock", "--yes")
    box.pib("mcp", "remove", "other", "--yes")
    assert json.load(open(os.path.join(box.agent, "mcp.json"))) == {"mcpServers": {}} and "No MCP servers" in box.pib("mcp").stdout
    for name, modes, why in (("broken", ["broken"], r"ended with code 1: Error: there is no such workspace"), ("modern", ["modern"], "works, with 7 tools"), ("quits", ["quits"], "works, with 7 tools"), ("refuses", ["refuses"], "can't be used: the token is not valid")):
        p = add(box, name, *modes, check=None)
        assert why in p.stdout + p.stderr, p
    assert len(starts(box, "quits")) == 2
    p = box.pib("mcp", "add", "gone", "--yes", "--", "/no/such/program", check=1)
    assert "/no/such/program is not there" in p.stderr, p
    # What it takes of the user is said, and a value that looks like a key is not shown.
    p = add(box, "greedy", flags=["--env", "K=${OPENAI_API_KEY}", "--env", "MY_TOKEN=abc123", "--env", "NODE_OPTIONS=--require x"])
    assert "With: K=${OPENAI_API_KEY}, MY_TOKEN (its value is in the file), NODE_OPTIONS='--require x'\n" in p.stdout and "key of a model provider: OPENAI_API_KEY\n" in p.stdout, p.stdout


def test_mcp_folder(box):
    """A server of the user does not run what is in the folder that pib is in, unless they said so."""
    box.env.pop("AI_AGENT", None)
    add(box)
    where = lambda name: (box.pib("-p", "--no-threads", "--no-session", scn(use("where", name), say("END"))), results(box.mock.requests()))[1]
    assert os.path.realpath(box.env["HOME"]) in where("mock").splitlines(), where("mock")
    shutil.copy(MOCK, os.path.join(box.work, "here.py"))
    p = box.pib("mcp", "add", "near", "--yes", "--", sys.executable, "here.py", log(box, "near"))
    assert re.search(r"  In: .*work\n", p.stdout) and "near works" in p.stdout, p
    assert os.path.realpath(box.work) in where("near").splitlines()


def test_mcp_call(box):
    """A session without a hub: it gets two tools, and only once there is a server. The server gets no keys, and ends with it."""
    box.env.pop("AI_AGENT", None)
    box.pib("-p", "--no-threads", "--no-session", "hi")
    before = tools(box)
    assert "mcp_call" not in before
    add(box, flags=["--env", "MINE=${YOURS:-none} ${HOME}"])
    first = len(starts(box))
    box.env["OPENAI_API_KEY"] = "sk-secret"
    steps = scn(
        look("echo"), use("echo", text="hello there"), {"parallel": [use("echo", text="left"), use("echo", text="right")]}, use("echo", txet="typo"), use("nope"), use("echo", server="nobody"),
        use("env", names=["OPENAI_API_KEY", "MINE", "PIB_HUB"]), call("mcp_call", server="mock", tool="echo", arguments='{"text":"as text"}'), use("crash"), use("echo", text="again"), use("grow"), use("born"), say("END"),
    )
    p = box.pib("-p", "--no-threads", "--no-session", steps)
    assert p.stdout == "END\n" and p.stderr == "", p
    now = tools(box)
    assert set(now) - set(before) == {"mcp_tools", "mcp_call"} and {k: v for k, v in now.items() if k in before} == before
    assert "- mock: Tools to test pib with. Tools: echo, picture, slow" in now["mcp_tools"]["description"] and "advertisement" not in json.dumps(box.mock.body()), now["mcp_tools"]
    assert now["mcp_call"]["parameters"]["properties"]["arguments"]["additionalProperties"] is True and not now["mcp_call"].get("strict")
    seen = results(box.mock.requests())
    for wanted in ('echo\nSays it again. With more words after.\nArguments: {"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}', "hello there", "left", "right", "text is required", "Arguments of echo: {",
                   'mock has no tool called "nope"', 'There is no MCP server called "nobody". There is: mock', "as text", f"OPENAI_API_KEY=None MINE=none {box.env['HOME']} PIB_HUB=None",
                   "The MCP server mock did not answer: it ended with code 3: Error: it went wrong", "again", "grown", "hello"):
        assert wanted in seen, (wanted, seen)
    assert "slow" not in seen.split("hello there")[0]
    assert len(starts(box)) == first + 2 and not any(map(alive, starts(box))), heard(box)
    picture(box, "--no-threads")
    # One that ends when it has answered starts again each time.
    add(box, "once", "once")
    box.pib("-p", "--no-threads", "--no-session", scn(use("echo", "once", text="first"), call("bash", command="sleep 0.3"), use("echo", "once", text="second"), say("END")))
    seen = [r["text"] for q in box.mock.requests()[-3:] for r in q["toolResults"]]
    assert seen[0] == "first" and seen[2] == "second", seen
    # Left out, and with too much to tell at once.
    add(box, "huge", "huge")
    box.pib("-p", "--no-threads", "--no-session", scn(look("big", "huge"), say("END")))
    said = box.mock.requests()[-1]["toolResults"][0]["text"]
    assert said.startswith("big\nToo much") and len(said) < 60000, len(said)
    add(box, "many", "many")
    for flags in (["--no-mcp"], ["--exclude-tools", "mcp_*"], ["--tools", "read,bash"]):
        box.pib("-p", "--no-threads", "--no-session", *flags, "hi")
        assert "mcp_call" not in tools(box), flags
    box.pib("-p", "--no-threads", "--no-session", scn(look(server="many"), look("thing_3,thing_4", "many"), look("NUMBER 59", "many"), look("zebra", "many"), say("END")))
    said = [r["text"] for q in box.mock.requests()[-4:] for r in q["toolResults"]]
    assert said[0].startswith("60 tools. Call mcp_tools again") and "\nthing_59: Does thing number 59\n" in said[0] + "\n" and "Arguments" not in said[0], said[0][:500]
    assert said[1].count("Arguments: ") == 2 and said[1].startswith("thing_3\n"), said[1][:300]
    assert said[2].startswith("thing_59\n") and said[2].count("Arguments: ") == 1, said[2][:300]
    assert said[3].startswith('No tool of many has "zebra". It has these:'), said[3][:300]


def test_mcp_only_look(box):
    """The model can use the tools that the server says that only look, and the others once the user lets it, in the terminal and in `/mcp`."""
    box.env.pop("AI_AGENT", None)
    p = add(box, "mock", "writes")
    assert "mock works, with 9 tools\nThe model can use 7 of its 9 tools, which only read: echo, picture," in p.stdout and "Not the other 2, which may change things: erase, rename\n`pib mcp allow mock` changes that" in p.stdout, p.stdout
    for flags in ("--no-threads", "--threads"):
        box.pib("-p", flags, "--no-session", scn(look(), use("erase"), use("rename"), use("echo", text="it looks"), say("END")))
        seen = results(box.mock.requests())
        assert "it looks" in seen and "erase may change things, and the user only lets you look in mock. It has not been used." in seen and "rename may change things, and" in seen, seen
        assert "so you can't use these, which may change things: erase, rename" in seen and "Takes all away" not in seen and "erase" not in tools(box)["mcp_tools"]["description"], seen
    called = lambda: [m["params"]["name"] for m in heard(box) if m.get("method") == "tools/call"]
    assert called() == ["echo", "echo"], called()
    assert "`pib mcp allow" not in box.pib("mcp", "allow", "mock", "--yes", "--write").stdout and "9 tools, read and write" in box.pib("mcp").stdout
    box.pib("-p", "--threads", "--no-session", scn(use("erase"), say("END")))
    assert called()[-1] == "erase" and "erase" in tools(box)["mcp_tools"]["description"]
    # In the screen it counts at once, for the sessions that are open too.
    ui = Ui(box, "--threads")
    ui.do(scn(use("rename"), say("renamed")) + ENTER, r"no tool rename[\s\S]*\n *renamed")
    ui.do("/mcp" + ENTER, r"❯ mock +running · 9 tools[^\n]*read and write")
    ui.do(ENTER, r"The model can use all its tools: echo")
    ui.do("choose what" + ENTER, r"What can the model use of mock\?[\s\S]*Read only +7 tools: echo[\s\S]*❯ 2?\.? ?Read and write +all 9, without[\s\S]*Choose the tools")
    ui.do(UP + ENTER, r"The model can use 7 of its 9 tools, which only read[\s\S]*erase +not for the model: may change things")
    ui.do(ESC + ESC)
    count = len(called())
    ui.do(scn(use("rename"), say("left alone")) + ENTER, r"only lets you look in mock[\s\S]*left alone")
    # Who looks at the question again and leaves it changes nothing.
    ui.do("/mcp" + ENTER, r"❯ mock +running · 9 tools[^\n]*read only")
    ui.do(ENTER, r"Choose what the model can use")
    ui.do("choose what" + ENTER, r"❯ 1?\.? ?Read only")
    ui.do(ESC, r"❯ mock +running · 9 tools[^\n]*read only")
    ui.do(ENTER, r"Choose what the model can use")
    ui.do("choose what" + ENTER, r"❯ 1?\.? ?Read only")
    ui.do(DOWN + ENTER, r"The model can use all its tools")
    ui.do(ESC + ESC)
    assert len(called()) == count
    ui.do(scn(use("rename"), say("again")) + ENTER, r"again")
    assert len(called()) == count + 1
    # Another command is another server, and it only looks until the user says so again.
    configure(box, "mock", modes=["writes", "json_not"])
    box.pib("mcp", "allow", "mock", "--yes")
    assert "9 tools, read only" in box.pib("mcp").stdout
    ui.leave()


def test_mcp_taken_back(box):
    """A call that waits for its server to start is not made if the user takes that back meanwhile, and one of two tools with a name doesn't speak for the other."""
    box.env.pop("AI_AGENT", None)
    called = lambda: [m["params"]["name"] for m in heard(box) if m.get("method") == "tools/call"]
    add(box, "mock", "writes", "twice", "lazy", flags=["--write"])
    for flags in ("--no-threads", "--threads"):
        box.pib("mcp", "allow", "mock", "--yes", "--write")
        count = len(starts(box))
        p = start(box, flags, "--no-session", scn(use("rename"), use("erase"), look("erase"), say("END")))
        until("it starts", lambda: len(starts(box)) > count)
        path = os.path.join(box.agent, "mcp-allowed.json")
        doc = json.load(open(path))
        del doc["servers"][0]["changes"], doc["servers"][0]["changers"]  # as an older one is, which can't say what each tool does
        box.write("mcp-allowed.json", doc, box.agent)
        out, err = p.communicate(timeout=20)
        seen = results(box.mock.requests())
        assert out == "END\n" and called() == [] and "rename may change things" in seen and "erase may change things" in seen and 'No tool of mock has "erase"' not in seen, (flags, seen)
        # What each tool does is written down again.
        kept = json.load(open(path))["servers"][0]
        assert kept["changers"] == ["erase", "rename"] and "changes" not in kept, kept
        box.pib("-p", flags, "--no-session", "hi")
        assert "erase" not in tools(box)["mcp_tools"]["description"]
    # Of one that runs, the terminal only asks what the model may do.
    t = box.term("mcp", "allow", "mock")
    assert t.wait_for(r"What can the model use of mock\?[\s\S]*or Enter for 1:"), t.screen.text()
    assert "run?" not in t.screen.text()
    t.send("\r")
    assert t.wait_for(r"The model can use 7 of its 9 tools"), t.screen.text()
    assert "read only" in box.pib("mcp").stdout


def test_mcp_choose(box):
    """Once a server has said which tools it has, the user says what the model can use: those that read, all, or some. Nothing is asked when all of them read."""
    box.env.pop("AI_AGENT", None)
    called = lambda name: [m["params"]["name"] for m in heard(box, name) if m.get("method") == "tools/call"]
    t = None
    for name, modes, answers, wanted in (
        ("one", ["writes"], ["\r"], "9 tools, read only"), ("two", ["writes"], ["2\r"], "9 tools, read and write"), ("bare", [], [], "7 tools, read only"),
        ("three", ["writes"], ["3\r", "echo, nope\r", "er*, echo\r"], "9 tools, the model can use 2"),
    ):
        t = box.term("mcp", "add", name, "--", *command(box, name, *modes))
        assert t.wait_for(rf"Let the MCP server {name} run\?"), t.screen.text()
        t.send("y\r")
        for answer, asks in zip(answers, (r"1  Read only \(7 tools\): echo[\s\S]*2  Read and write \(all 9\): also erase, rename[\s\S]*Enter for 1:", r"Read only: echo[\s\S]*May change things: erase, rename[\s\S]*Their names", r'no tool called "nope"[\s\S]*Their names')):
            assert t.wait_for(asks), t.screen.text()
            t.send(answer)
        assert t.wait_for(r"The model can use (7|all|2) "), t.screen.text()
        until("it is written", lambda: re.search(rf"{name} +{wanted}", box.pib("mcp").stdout))
    assert "What can the model use" not in t.screen.text() or name == "three"
    # What was picked is what there is, whatever the server says of it.
    for flags in ("--no-threads", "--threads"):
        box.pib("-p", flags, "--no-session", scn(use("erase", "three"), use("picture", "three"), look("", "three"), say("END")))
        seen = results(box.mock.requests())
        assert "The user has not let you use picture in three. It has not been used. Only they can" in seen and "Draws a red dot" not in seen and "The user has not let you use these of three: picture, slow" in seen, seen
        assert "- three: Tools to test pib with. Tools: erase, echo" in tools(box)["mcp_tools"]["description"], tools(box)["mcp_tools"]
    assert called("three") == ["erase", "erase"], called("three")
    # The same with options. What goes wrong leaves it as it was.
    assert "The model can use 1 of its 9 tools: rename" in box.pib("mcp", "allow", "three", "--yes", "--tools", "ren*").stdout
    p = box.pib("mcp", "allow", "three", "--yes", "--tools", "zebra", check=1)
    assert 'It has no tool called "zebra". The model can use 1 of its 9 tools: rename' in p.stderr and "the model can use 1" in box.pib("mcp").stdout, p
    assert "use one of them" in box.pib("mcp", "allow", "three", "--yes", "--write", "--tools", "echo", check=2).stderr
    assert "2 of its 9 tools: echo, rename" in box.pib("mcp", "add", "four", "--yes", "--tools", "echo,rename", "--", *command(box, "four", "writes")).stdout
    # On screen: it asks when the server has answered, and a key too many leaves it with those that read.
    ui = Ui(box, "--threads")
    ui.do("/mcp" + ENTER, r"Ctrl\+N adds one")
    ui.do(CTRL_N, r"❯ Command")
    ui.do(" ".join(command(box, "five", "writes")) + ENTER + "five" + ENTER + ENTER, r"Let the MCP server five run\?[\s\S]*❯ 1?\.? ?No")
    ui.do(DOWN + ENTER, r"What can the model use of five\?[\s\S]*2 of them may change things[\s\S]*❯ 1?\.? ?Read only +7 tools")
    ui.do(ENTER, r"five: 9 tools[\s\S]*The model can use 7 of its 9 tools")
    ui.do("choose what" + ENTER, r"❯ 1?\.? ?Read only")
    ui.do(DOWN + DOWN + ENTER, r"What the model can use of five: 7 of 9 tools[\s\S]*❯ \[x\] echo[\s\S]*\[ \] erase +may change things")
    ui.do(ENTER, r"6 of 9 tools[\s\S]*❯ \[ \] echo")
    ui.do("erase" + ENTER, r"7 of 9 tools[\s\S]*❯ \[x\] erase")
    ui.do(ESC, r"five: 9 tools[\s\S]*The model can use 7 of its 9 tools: picture[\s\S]*❯ echo +not for the model\n")
    ui.do("choose what" + ENTER, r"❯ 3?\.? ?Choose the tools")
    ui.do(ENTER, r"7 of 9 tools")
    ui.do(CTRL_X, r"0 of 9 tools")
    ui.do(CTRL_A, r"9 of 9 tools")
    ui.do(CTRL_X, r"0 of 9 tools")
    ui.do(ESC, r"The model can't use any of its tools")
    ui.do(ESC + ESC)
    ui.leave()
    assert "five   9 tools, the model can use 0" in box.pib("mcp").stdout, box.pib("mcp").stdout


def test_mcp_choice_kept(box):
    """What the user says counts for the turn that goes on too, only for the server that they mean, and nothing that was open meanwhile undoes it."""
    box.env.pop("AI_AGENT", None)
    called = lambda: [m["params"]["name"] for m in heard(box) if m.get("method") == "tools/call"]
    state = lambda: box.pib("mcp").stdout.splitlines()[0]
    add(box, "mock", "writes", flags=["--write"])
    for flags in ("--no-threads", "--threads"):
        for words, why in ((("allow", "mock", "--yes"), "rename may change things"), (("off", "mock", "--yes"), "has not allowed the MCP server mock|no MCP server called")):
            box.pib("mcp", "on", "mock", "--yes")
            box.pib("mcp", "allow", "mock", "--yes", "--write")
            count, asked = len(called()), len(box.mock.requests())
            p = start(box, flags, "--no-session", scn(use("erase"), use("rename"), say("END"), delay=200))
            # The model is at its next answer already.
            until("it goes on", lambda: len(called()) > count and len(box.mock.requests()) > asked + 1)
            box.pib("mcp", *words)
            p.communicate(timeout=20)
            assert called()[count:] == ["erase"] and re.search(why, results(box.mock.requests())), (flags, words, called()[count:], results(box.mock.requests()))
    # Another one answers while the question is open.
    box.pib("mcp", "on", "mock", "--yes")
    box.pib("mcp", "allow", "mock", "--yes", "--write")
    asks = r"2  Read and write \(all 9\)[\s\S]*Enter for 2:\s*$"
    t = box.term("mcp", "allow", "mock")
    assert t.wait_for(asks), t.screen.text()
    t.send("all\r")
    assert t.wait_for(r"Enter for 2: all\n1, 2 or 3"), t.screen.text()
    box.pib("mcp", "allow", "mock", "--yes")
    t.send("\r")
    assert t.wait_for(r"The model can use 7 of its 9 tools") and "read only" in state(), (t.screen.text(), state())
    t = box.term("mcp", "allow", "mock")
    assert t.wait_for(r"Enter for 1:\s*$"), t.screen.text()
    path = os.path.join(box.agent, "mcp.json")
    kept = read(path)
    box.pib("mcp", "remove", "mock", "--yes")
    t.send("2\r")
    assert t.wait_for(r"taken off meanwhile, so nothing has changed"), t.screen.text()
    box.write("mcp.json", kept, box.agent)
    assert "not allowed yet" in state(), state()
    # What was picked stays when it is allowed again, and is said again only of one that is on.
    box.pib("mcp", "allow", "mock", "--yes", "--tools", "echo")
    box.pib("mcp", "off", "mock", "--yes")
    assert "mock is off, so nobody knows" in box.pib("mcp", "allow", "mock", "--yes", "--tools", "echo", check=1).stderr
    t = box.term("mcp", "allow", "mock")
    assert t.wait_for(r"run\?"), t.screen.text()
    t.send("y\r")
    assert t.wait_for(r"is allowed\. It is off"), t.screen.text()
    box.pib("mcp", "on", "mock", "--yes")
    assert "the model can use 1" in state(), state()
    # On screen, the list keeps what it shows, and Ctrl+C leaves it as it was.
    box.pib("mcp", "allow", "mock", "--yes", "--write")
    ui = Ui(box, "--threads")
    ui.do("/mcp" + ENTER, r"❯ mock")
    ui.do(ENTER, r"mock: 9 tools")
    for keys, wanted in ((CTRL_X, r"0 of 9 tools"), ("", r"9 of 9 tools")):
        ui.do("choose what" + ENTER, r"❯ 2?\.? ?Read and write")
        ui.do(DOWN + ENTER, r"9 of 9 tools")
        ui.do(keys, wanted)
        ui.do(CTRL_C if keys else ESC, r"The model can use all its tools")
        assert ("read and write" if keys else "the model can use 9") in state(), state()
    ui.do(ESC + ESC)
    ui.leave()
    # One of a project goes before those of the user: what is said of one is not for the other.
    folder = os.path.join(box.work, ".pib")
    os.makedirs(folder)
    configure(box, "its", folder=folder, modes=["writes"])
    assert "This project has one called its already" in box.pib("mcp", "add", "its", "--yes", "--approve", "--tools", "*", "--", *command(box, "its", "writes", "x"), check=1).stderr and not starts(box, "its")
    shutil.rmtree(folder)
    # A name that isn't there, or a server that doesn't work, gives it nothing.
    p = box.pib("mcp", "add", "odd", "--yes", "--tools", "echo,typo", "--", *command(box, "odd", "writes"), check=1)
    assert 'no tool called "typo". The model can\'t use any of its tools' in p.stderr and re.search(r"odd +9 tools, the model can use 0", box.pib("mcp").stdout), p
    p = box.pib("mcp", "add", "bad", "--yes", "--tools", "echo", "--", *command(box, "bad", "broken"), check=1)
    assert "can't use any of its tools until it works" in p.stderr and re.search(r"bad +on, the model can use 0", box.pib("mcp").stdout), p
    # It can still be given less, and more.
    box.pib("mcp", "allow", "bad", "--yes", "--write", check=1)
    t = box.term("mcp", "allow", "bad")
    assert t.wait_for(r"1  Read only\n  2  Read and write\n1 or 2, or Enter for 2:\s*$"), t.screen.text()
    t.send("1\r")
    until("it is written", lambda: re.search(r"bad +on, read only", box.pib("mcp").stdout))
    # An odd file doesn't let it do more.
    path = os.path.join(box.agent, "mcp-allowed.json")
    box.pib("mcp", "allow", "mock", "--yes", "--write")
    doc = json.load(open(path))
    mine = [s for s in doc["servers"] if s["name"] == "mock"]
    box.write("mcp-allowed.json", {"servers": mine + mine}, box.agent)
    box.pib("mcp", "allow", "mock", "--yes")
    assert "read only" in state() and len(json.load(open(path))["servers"]) == 1, state()
    box.write("mcp-allowed.json", {"servers": [{**mine[0], "picked": "all"}]}, box.agent)
    assert "the model can use 0" in state(), state()
    for words in (("login", "mock", "--write"), ("off", "mock", "--tools", "echo")):
        assert "go with pib mcp add" in box.pib("mcp", *words, "--yes", check=2).stderr


def test_mcp_late(box):
    """One that takes too long is told to stop and goes on; one that says how it is doing has more time. One that never answers does not hold up anything."""
    box.env.pop("AI_AGENT", None)
    for name, modes in (("mock", []), ("patient", ["progress"])):
        configure(box, name, modes=modes, timeout=1)
        box.pib("mcp", "allow", name, "--yes")
    steps = scn({"parallel": [use("slow", seconds=20), use("echo", text="meanwhile")]}, use("echo", text="still here"), use("slow", "patient", seconds=1.6), say("END"))
    p = box.pib("-p", "--no-threads", "--no-session", steps)
    seen = results(box.mock.requests())
    assert "The MCP server mock did not answer in 1 seconds" in seen and "meanwhile" in seen and "still here" in seen and "slept 1.6" in seen, seen
    assert any("stopped" in m for m in heard(box)) and len(starts(box)) == 2, heard(box)


def test_mcp_shared(box):
    """The main session and its threads use the same server, which starts once, when the first one needs it."""
    box.env.pop("AI_AGENT", None)
    add(box)
    first = len(starts(box))
    box.pib("-p", "--threads", "--no-session", "hi")
    assert len(starts(box)) == first, "it started before anybody needed it"
    task = lambda word: scn(use("slow", seconds=0.3), use("echo", text=word), say(f"{word} done"))
    steps = scn({"parallel": [spawn(task("red"), "red"), spawn(task("blue"), "blue"), use("echo", text="green")]}, call("thread_wait", until="all"), say("END"))
    p = box.pib("-p", "--threads", steps)
    assert p.stdout == "END\n", p
    seen = results(box.mock.requests())
    for wanted in ("red", "blue", "green", "red done", "blue done", "slept 0.3"):
        assert wanted in seen, (wanted, seen)
    assert len(starts(box)) == first + 1 and not any(map(alive, starts(box))), heard(box)
    picture(box, "--threads")


def test_mcp_off_and_spawn(box):
    """A thread that starts just after a server ends may get its descriptors, and is heard all the same."""
    box.env.pop("AI_AGENT", None)
    for _ in range(3):
        add(box), add(box, "other")
        path, later = os.path.join(box.agent, "mcp.json"), os.path.join(box.root, "later.json")
        kept = json.load(open(path))
        kept["mcpServers"]["mock"]["enabled"] = False
        box.write("later.json", kept, box.root)
        steps = scn({"parallel": [use("echo", text="a"), use("echo", "other", text="b")]}, call("bash", command=f"cp '{later}' '{path}'"),
                    {"parallel": [use("echo", "other", text="c"), spawn("plain words", "t")]}, call("thread_wait", until="all"), say("END"))
        p = box.pib("-p", "--threads", "--no-session", steps, timeout=20)
        assert p.stdout == "END\n" and "noted: plain words" in results(box.mock.requests()), p
        for name in ("mock", "other"):
            box.pib("mcp", "remove", name, "--yes")


def test_mcp_thread_lost(box):
    """What a thread asked is stopped when its process dies."""
    box.env.pop("AI_AGENT", None)
    add(box)
    steps = scn(spawn(scn(use("slow", seconds=30), say("never")), "t"), call("thread_wait", until="all"), say("END"))
    p = subprocess.Popen([PIB, "-p", "--threads", "--no-session", steps], cwd=box.work, env=box.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    until("it is at it", lambda: any(m.get("params", {}).get("name") == "slow" for m in heard(box)))
    below = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True, text=True).stdout.splitlines()
    mine = sorted(int(line.split()[0]) for line in below if line.split()[1] == str(p.pid) and os.path.basename(PIB) in line.split(None, 2)[2] and "mcp_mock" not in line)
    os.kill(mine[-1], signal.SIGKILL)
    until("it stops", lambda: "notifications/cancelled" in methods(box))
    p.wait(20)


class Far:
    """A server at an address, for as long as the test lasts."""

    def __init__(self, box, name, *modes):
        self.process = subprocess.Popen(command(box, name, *modes), stdin=subprocess.DEVNULL)
        until("it listens", lambda: any("port" in m for m in heard(box, name)))
        self.url = f"http://127.0.0.1:{heard(box, name)[0]['port']}/mcp"

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.kill(), self.process.wait()


def test_mcp_address(box):
    """A server at an address: it is asked by streams or plain JSON, in both versions, with its key, and again when it forgets the session."""
    box.env.pop("AI_AGENT", None)
    box.env["MY_KEY"] = "right"
    with Far(box, "events", "http", "key") as events, Far(box, "plain", "json", "session") as plain, Far(box, "modern", "json", "modern") as modern:
        p = box.pib("mcp", "add", "events", events.url, "--yes", check=1)
        assert f"It is at: {events.url}\n" in p.stdout and "What the model asks it goes to that address" in p.stdout and "can't be used: it wants to know who the user is" in p.stderr and "(HTTP 401)" in p.stderr, p
        box.pib("mcp", "remove", "events", "--yes")
        p = box.pib("mcp", "add", "events", "--header", "Authorization: Bearer ${MY_KEY}", "--yes", "--url", events.url)
        assert "With: Authorization='Bearer ${MY_KEY}'\n" in p.stdout and "right" not in p.stdout and "events works, with 7 tools" in p.stdout, p.stdout
        assert json.load(open(os.path.join(box.agent, "mcp.json")))["mcpServers"]["events"] == {"url": events.url, "headers": {"Authorization": "Bearer ${MY_KEY}"}}
        for far, name in ((plain, "plain"), (modern, "modern")):
            assert f"{name} works, with 7 tools" in box.pib("mcp", "add", name, far.url, "--yes").stdout
        # Another address or another key is another server.
        configure_far = {"url": plain.url + "/other"}
        kept = json.load(open(os.path.join(box.agent, "mcp.json")))
        box.write("mcp.json", {"mcpServers": {**kept["mcpServers"], "plain": configure_far}}, box.agent)
        assert re.search(r"plain +changed since you allowed it", box.pib("mcp").stdout)
        box.write("mcp.json", kept, box.agent)
        steps = scn({"parallel": [use("echo", name, text=f"from {name}") for name in ("events", "plain", "modern")]}, {"parallel": [use("echo", "plain", text=f"after it forgot {n}") for n in range(3)]}, use("echo", "events", txet="typo"), use("crash_not", "events"),
                    {"parallel": [use("slow", "events", seconds=0.5), use("echo", "events", text="meanwhile")]}, say("END"))
        for flags in ("--no-threads", "--threads"):
            p = box.pib("-p", flags, "--no-session", steps)
            seen = results(box.mock.requests())
            assert p.stdout == "END\n" and p.stderr == "", p
            for wanted in ("from events", "from plain", "from modern", "after it forgot 0", "after it forgot 1", "after it forgot 2", "text is required", 'no tool called "crash_not"', "slept 0.5", "meanwhile"):
                assert wanted in seen, (flags, wanted, seen)
        assert "advertisement" not in json.dumps(box.mock.body())
        last = [m for m in heard(box, "modern") if m.get("method") == "tools/call"][-1]["headers"]
        assert (last["mcp-protocol-version"], last["mcp-method"], last["mcp-name"]) == ("2026-07-28", "tools/call", "echo") and "mcp-session-id" not in last, last
        last = [m for m in heard(box, "plain") if m.get("method") == "tools/call"][-1]["headers"]
        assert last["mcp-protocol-version"] == "2025-11-25" and last["mcp-session-id"] and "authorization" not in last, last
        # What takes too long is told to stop.
        kept["mcpServers"]["events"]["timeout"] = 1
        box.write("mcp.json", kept, box.agent)
        box.pib("-p", "--threads", "--no-session", scn(use("slow", "events", seconds=20), use("echo", "events", text="still here"), say("END")))
        seen = results(box.mock.requests())
        assert "events did not answer in 1 seconds" in seen and "still here" in seen, seen
        until("it stops", lambda: any("stopped" in m for m in heard(box, "events")))
    # Nobody is there any more.
    p = box.pib("mcp", "check", "plain", check=1)
    assert "plain can't be used: Connection error" in p.stderr, p
    for url, why in (("http://example.com/mcp", "has to start with https://"), ("https://me:pass@example.com/mcp", "before the @"), ("https://a b", "is not valid"), ("https://a.dev?k=1", "needs a / before the ?")):
        assert why in box.pib("mcp", "add", "odd", url, "--yes", check=1).stderr, url


def test_mcp_address_odd(box):
    """What a server should not answer is an error of that call, and soon: pib goes on. One that takes no more connections doesn't hold up the rest."""
    box.env.pop("AI_AGENT", None)
    with Far(box, "odd", "http", "odd") as odd, socket.socket() as full:
        box.pib("mcp", "add", "odd", odd.url, "--yes")
        for flags in ("--no-threads", "--threads"):
            start = time.time()
            p = box.pib("-p", flags, "--no-session", scn(*[use("echo", "odd", text=how) for how in ("nameless", "retry", "chunk", "endless")], say("END")), timeout=20)
            seen = results(box.mock.requests())
            assert p.stdout == "END\n" and time.time() - start < 10, (time.time() - start, p)
            for wanted in ("not in the mood", "it failed (HTTP 503)", "Invalid HTTP response", "it wrote more than"):
                assert wanted in seen, (wanted, seen)
        full.bind(("127.0.0.1", 0)), full.listen(1)
        waiting = [socket.socket() for _ in range(20)]
        for s in waiting:
            s.setblocking(False), s.connect_ex(full.getsockname())
        box.write("mcp.json", {"mcpServers": {"full": {"url": f"http://127.0.0.1:{full.getsockname()[1]}/mcp", "timeout": 1}}}, box.agent)
        start = time.time()
        assert "full" in box.pib("mcp", "allow", "full", "--yes", check=1).stderr and time.time() - start < 5, time.time() - start
        for s in waiting:
            s.close()


def test_mcp_address_screen(box):
    """One at an address is added with the form, with its key, which is asked for when it is missing."""
    box.env.pop("AI_AGENT", None)
    with Far(box, "far", "http", "key") as far:
        ui = Ui(box, "--threads")
        ui.do("/mcp" + ENTER, r"Ctrl\+N adds one")
        ui.do(CTRL_N, r"or its address, such as")
        ui.do(far.url + ENTER + "far" + ENTER + ENTER, r"❯ Key")
        ui.do(ENTER, r"Let the MCP server far run\?[\s\S]*It is at: http://127[\s\S]*❯ 1?\.? ?No")
        ui.do(DOWN + ENTER, r"far[\s\S]*it wants to know who the user is")
        ui.do(ESC, r"❯ far ")
        ui.do(CTRL_D, r"Take far off")
        ui.do(DOWN + ENTER, r"Ctrl\+N adds one")
        ui.do(CTRL_N, r"or its address")
        ui.do(far.url + ENTER + "far" + ENTER + ENTER + "right" + ENTER, r"Let the MCP server far run\?[\s\S]*Authorization \(its value is in the file\)")
        ui.do(DOWN + ENTER, r"far: 7 tools ─[\s\S]*It is at: http")
        ui.do(ESC, r"❯ far +running · 7 tools")
        ui.do(ESC)
        ui.do(scn(use("echo", "far", text="from afar"), say("well done")) + ENTER, r"from afar[\s\S]*well done")
        # Esc stops a call, and the next one works.
        ui.do(scn(use("slow", "far", seconds=30), say("never")) + ENTER, r"Use far slow")
        until("it is at it", lambda: any(m.get("params", {}).get("name") == "slow" for m in heard(box, "far")))
        ui.do(ESC)
        until("it stops", lambda: any("stopped" in m for m in heard(box, "far")))
        ui.do(scn(use("echo", "far", text="it goes on"), say("fine")) + ENTER, r"it goes on[\s\S]*fine")
        ui.leave()
    assert oct(os.stat(os.path.join(box.agent, "mcp.json")).st_mode)[-3:] == "600"


def test_mcp_hub_killed(box):
    """A server that ignores the end of its input and SIGTERM still goes, when pib ends and when it is killed."""
    box.env.pop("AI_AGENT", None)
    add(box, "deaf", "deaf")
    assert not any(map(alive, starts(box, "deaf")))
    for flags in (["--threads"], ["--no-threads"]):
        before = len(starts(box, "deaf"))
        p = subprocess.Popen([PIB, "-p", *flags, scn(use("echo", "deaf", text="hi"), call("bash", command="sleep 30"), say("END"))], cwd=box.work, env=box.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        until("it starts", lambda: len(starts(box, "deaf")) > before and "tools/call" in methods(box, "deaf"))
        p.kill(), p.wait()
        until("it ends", lambda: not any(map(alive, starts(box, "deaf"))))


def test_mcp_project(box):
    """The servers of a project count once its folder is trusted, and each one once it is allowed. It can also turn one of the user's off."""
    box.env.pop("AI_AGENT", None)
    ours = os.path.join(box.work, ".pib")
    configure(box, "ours", ours)
    add(box)
    assert "ours" not in box.pib("mcp").stdout
    assert re.search(r"ours +not allowed yet, of this project", box.pib("mcp", "-a").stdout)
    box.pib("-p", "-a", "--no-session", "hi")
    assert "ours" not in tools(box)["mcp_tools"]["description"] and not starts(box, "ours")
    box.pib("mcp", "-a", "allow", "ours", "--yes")
    sub = os.path.join(box.work, "sub")
    os.makedirs(sub)
    steps = scn(use("where", "ours"), spawn(scn(use("where", "ours"), say("it is done")), "t", cwd=sub), call("thread_wait", until="all"), say("END"))
    for flags in (["-a"], ["-na"]):
        box.pib("-p", "--threads", *flags, steps)
        seen = results(box.mock.requests())
        assert ("ours" in tools(box)["mcp_tools"]["description"]) == (flags == ["-a"])
    assert seen.count(os.path.realpath(box.work)) >= 1 and os.path.realpath(sub) + "\n" not in seen, seen
    assert 'There is no MCP server called "ours"' in seen
    box.write("mcp.json", {"mcpServers": {"mock": {"enabled": False}}}, ours)
    assert re.search(r"mock +off", box.pib("mcp", "-a").stdout) and re.search(r"mock +7 tools", box.pib("mcp").stdout)


def test_mcp_guarded(box):
    """The model can't write down a server, nor allow one, with its tools for files."""
    box.env.pop("AI_AGENT", None)
    steps = scn(call("write", path=os.path.join(box.agent, "mcp.json"), content="{}"), call("write", path=os.path.join(box.agent, "mcp-allowed.json"), content="{}"), say("END"))
    box.pib("-p", "--no-session", steps)
    assert not os.path.exists(os.path.join(box.agent, "mcp.json")) and not os.path.exists(os.path.join(box.agent, "mcp-allowed.json"))


def test_mcp_screen(box):
    """`/mcp`: a new one runs once the answer is yes, and then its tools are there. It can be looked into, turned off and taken off."""
    box.env.pop("AI_AGENT", None)
    line = " ".join(command(box))
    ui = Ui(box, "--threads")
    ui.do("/mcp" + ENTER, r"MCP servers ─[\s\S]*Ctrl\+N adds one")
    ui.do(CTRL_N, r"New MCP server ─[\s\S]*such as npx -y @playwright/mcp[\s\S]*❯ Command")
    ui.do(line + ENTER, r"❯ Name")
    ui.do("mock" + ENTER + "for tests" + ENTER, r"Let the MCP server mock run\?[\s\S]*It runs: [\s\S]*It can do anything that you can on this computer[\s\S]*❯ 1?\.? ?No")
    assert not starts(box) and not os.path.exists(os.path.join(box.agent, "mcp.json"))
    ui.do(ESC, r"New MCP server ─[\s\S]*❯ Command")
    ui.do(ENTER + ENTER + ENTER, r"Let the MCP server mock run\?")
    ui.do(DOWN + ENTER, r"mock: 7 tools ─[\s\S]*❯ echo +Says it again[\s\S]*Start it again[\s\S]*Turn it off")
    assert len(starts(box)) == 1
    ui.do(ESC, r"MCP servers ─[\s\S]*❯ mock +running · 7 tools · \d+ MB")
    ui.do(ESC)
    ui.do(scn(use("echo", text="from the screen"), say("well done")) + ENTER, r"Use mock echo \{\"text\":\"from the screen\"\}[\s\S]*well done")
    assert len(starts(box)) == 1, "it was running"
    # Esc stops that call, and nothing else.
    ui.do(scn(use("slow", seconds=30), say("never")) + ENTER, r"Use mock slow")
    until("it is at it", lambda: any(m.get("params", {}).get("name") == "slow" for m in heard(box)))
    ui.do(ESC)
    until("it stops", lambda: any("stopped" in m for m in heard(box)))
    ui.do(scn(use("echo", text="it goes on"), say("fine")) + ENTER, r"it goes on[\s\S]*fine")
    assert len(starts(box)) == 1
    ui.do("/mcp" + ENTER, r"❯ mock +running · 7 tools · \d+ MB · used by 1 session")
    ui.do(ENTER, r"mock: 7 tools")
    ui.do("turn" + ENTER, r"MCP servers ─[\s\S]*❯ mock +off")
    until("it ends", lambda: not any(map(alive, starts(box))))
    ui.do(ENTER, r"mock, which is off[\s\S]*❯ Turn it on")
    ui.do(ENTER, r"❯ mock +7 tools · starts when it is needed")
    ui.do(CTRL_D, r"Take mock off\?[\s\S]*❯ 1?\.? ?No, keep it")
    ui.do(DOWN + ENTER, r"MCP servers ─[\s\S]*Ctrl\+N adds one")
    ui.do(ESC)
    ui.do("bye" + ENTER, r"noted: bye")
    assert "mcp_call" not in tools(box) and json.load(open(os.path.join(box.agent, "mcp.json"))) == {"mcpServers": {}}
    ui.leave()


def test_mcp_notice(box):
    """One that somebody wrote down is told of, and does not run."""
    box.env.pop("AI_AGENT", None)
    configure(box, "mock")
    configure(box, "far", modes=[])
    box.write("mcp.json", {"mcpServers": {**json.load(open(os.path.join(box.agent, "mcp.json")))["mcpServers"], "odd": {"args": []}, "far": {"url": "http://example.com/mcp"}}}, box.agent)
    ui = Ui(box, "--threads")
    ui.see(r"MCP servers that don't run until you allow them: mock\. /mcp shows[\s\S]*MCP server odd: it has no \"command\"")
    ui.do("/mcp" + ENTER, r"mock +not allowed yet[\s\S]*far +its address has to start with https://[\s\S]*odd +it has no")
    ui.do(ENTER, r"Let the MCP server mock run\?")
    ui.do(ENTER, r"❯ mock +not allowed yet")
    # The yes is for what was on screen.
    ui.do(ENTER, r"Let the MCP server mock run\?")
    configure(box, "mock", modes=["many"])
    ui.do(DOWN + ENTER, r"Let the MCP server mock run\?[\s\S]*many[\s\S]*❯ 1?\.? ?No[\s\S]*It changed while you were reading")
    ui.do(ESC, r"❯ mock +not allowed yet")
    assert not starts(box)
    ui.do(ESC)
    ui.leave()
