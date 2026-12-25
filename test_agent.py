import csv, os, tempfile, unittest
from pathlib import Path
from unittest import mock

import agent


def call(name, /, **args):
    return {"functionCall": {"id": f"id-{name}", "name": name, "args": args}, "thoughtSignature": "sig"}


class script:
    """A stand-in for Gemini that plays fixed turns and keeps what it was sent."""
    def __init__(self, *turns):
        self.turns, self.seen = iter(turns), []

    def __call__(self, contents):
        self.seen = list(contents)
        return {"role": "model", "parts": next(self.turns)}


LEAD = call("log_lead", name="=Maria", contact="+1 604 555 0100", room_id="BUR-01", status="qualified", summary="cat")
DONE = [{"text": "Done."}]


class AgentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "maria"
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("SHEETS_WEBHOOK_URL", None)

    def test_full_run(self):
        model = script([call("search_rooms", city="burnaby", max_rent=1000, move_in="2027-01-20")],
                       [LEAD, call("draft_reply", text="Rent is $980, deposit $490."),
                        call("prepare_tenant_form", name="Maria", contact="m@example.com",
                             room_id="BUR-01", move_in="2027-01-20")],
                       DONE)
        agent.handle("hi", self.out, model)
        self.assertIn("CAD 980", (self.out / "tenant_form.md").read_text(encoding="utf-8"))
        with (self.out.parent / "leads.csv").open(encoding="utf-8") as f:
            header, row = csv.reader(f)
        self.assertEqual(row[1:3], ["'=Maria", "'+1 604 555 0100"])
        self.assertEqual(len(header), len(row))
        # Gemini 3 needs its own turn back unchanged, and one answer per call with the same id
        self.assertEqual(model.seen[1]["parts"][0]["thoughtSignature"], "sig")
        self.assertEqual([p["functionResponse"]["id"] for p in model.seen[4]["parts"]],
                         ["id-log_lead", "id-draft_reply", "id-prepare_tenant_form"])

    def test_invented_price_is_refused_then_corrected(self):
        model = script([LEAD, call("draft_reply", text="VAN-02 is $100 a month.")],
                       [call("draft_reply", text="VAN-02 is $1,450 a month.")], DONE)
        agent.handle("hi", self.out, model)
        self.assertIn("$1,450", (self.out / "reply.txt").read_text(encoding="utf-8"))

    def test_budget_must_come_from_the_inquiry(self):
        lead = dict(LEAD["functionCall"]["args"], budget=1450)
        self.assertIn("budget", agent.Tools(self.out, "what is the price").run("log_lead", lead)["error"])
        self.out.mkdir()
        self.assertIn("result", agent.Tools(self.out, "about $1,450 a month").run("log_lead", lead))

    def test_double_escaped_line_breaks_are_fixed(self):
        self.out.mkdir()
        agent.Tools(self.out).draft_reply("Hi,\\nRent is $980.")
        self.assertEqual((self.out / "reply.txt").read_text(encoding="utf-8"), "Hi,\nRent is $980.")

    def test_stopping_early_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "draft_reply"):
            agent.handle("hi", self.out, script([LEAD], DONE))

    def test_sheet_refusal_is_not_counted_as_logged(self):
        os.environ["SHEETS_WEBHOOK_URL"] = "https://example.com"
        tools = agent.Tools(self.out)
        with mock.patch.object(agent, "post_json", return_value={"ok": False, "error": "bad token"}):
            self.assertIn("bad token", tools.run("log_lead", LEAD["functionCall"]["args"])["error"])
        self.assertEqual(tools.done, [])

    def test_bad_calls_return_errors(self):
        tools = agent.Tools(self.out)
        for name, args in [("send_email", {}), ("run", {}), ("search_rooms", {"move_in": "soon"}),
                           ("log_lead", {"name": "x", "status": "qualified", "summary": "", "room_id": "NOPE"})]:
            self.assertIn("error", tools.run(name, args), name)

    def test_search_respects_filters(self):
        def ids(**filters):
            return [r["id"] for r in agent.Tools(self.out).search_rooms(**filters)]
        self.assertEqual(ids(city="Vancouver", move_in="2027-01-10"), ["VAN-01"])
        self.assertEqual(ids(max_rent=900), ["SUR-01"])

    def test_approval_defaults_to_no_and_is_cleared_by_a_new_run(self):
        def run():
            agent.handle("hi", self.out, script([LEAD, call("draft_reply", text="Hello")], DONE))
        run()
        self.assertEqual(agent.approve(self.out, ask=lambda _: ""), [])
        self.assertEqual(agent.approve(self.out, ask=lambda _: "y"), ["reply.txt"])
        run()
        self.assertFalse((self.out / "approved.txt").exists())


if __name__ == "__main__":
    unittest.main(buffer=True)
