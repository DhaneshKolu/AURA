from collections import Counter
from datetime import timedelta
from uuid import uuid4

from test_memory_flow import StudyCase

from app.goals.schedule import today


class GoalTests(StudyCase):
    def create(self, **overrides):
        response = self.client.post(
            "goals",
            json={
                "title": "GATE 2027",
                "topics": ["Networks", "TOC", "COA"],
                "days": 7,
                "minutes": 120,
                "target": 65,
                **overrides,
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def change(self, goal, action, status=200, **fields):
        response = self.client.patch(
            f"goals/{goal['id']}",
            json=dict(version=goal["version"], action=action, **fields),
        )
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def ask(self, question, **kwargs):
        response = self.client.post("chat", json=dict(question=question, **kwargs))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_create_from_chat_and_replay(self):
        key = str(uuid4())
        q = "Create a 7-day study plan for computer networks. I have 2 hours per day."
        result = self.ask(q, request_id=key)
        self.assertEqual(result, self.ask(q, request_id=key))
        (goal,) = self.client.get("goals").json()
        self.assertEqual(goal["title"], "computer networks")
        self.assertEqual(goal["id"], result["goal_id"])
        self.assertEqual(goal["minutes"], 120)
        self.assertEqual(len(goal["sessions"]), 7)
        self.assertIn("120 minutes", result["answer"])
        cid = result["conversation_id"]
        history = self.client.get(f"conversations/{cid}").json()["messages"]
        self.assertEqual(history[-1]["goal_id"], goal["id"])
        self.ask("I completed day 1", conversation_id=cid)
        event = {"conversation_id": cid, "request_id": str(uuid4())}
        text = "I missed day 2. Reschedule the remaining topics."
        update = self.ask(text, **event)
        self.assertEqual(self.ask(text, **event), update)
        self.assertEqual(update["steps"][0]["tool"], "goal_progress")
        current = self.client.get(f"goals/{goal['id']}").json()
        self.assertEqual(len(current["events"]), 3)
        self.assertTrue(current["sessions"][0]["done"])
        self.assertGreater(current["sessions"][1]["date"], goal["sessions"][1]["date"])
        self.assertIn("1 of 7", self.ask("What should I study today?")["answer"])
        self.delay.assert_not_called()
        self.generate.assert_not_called()

    def test_goal_registration_and_mock_followup(self):
        response = self.ask(
            "I am preparing for GATE 2027. My target is 65 marks, and I have four hours every day."
        )
        goal = self.client.get(f"goals/{response['goal_id']}").json()
        self.assertEqual(
            (goal["title"], goal["target"], goal["minutes"]), ("GATE 2027", 65, 240)
        )
        self.ask("I scored 42 in my mock and struggled with COA.")
        goal = self.client.get(f"goals/{response['goal_id']}").json()
        self.assertEqual(goal["score"], 42)
        self.assertEqual(goal["sessions"][0]["topic"], "COA")
        self.assertIn("COA", self.ask("What should I study today?")["answer"])
        self.assertEqual(goal["status"], "active")

    def test_plan_revisions_preserve_work_and_daily_limits(self):
        initial = self.create()
        goal = self.change(initial, "done", session_id=1)
        self.change(initial, "done", session_id=2, status=409)
        first = goal["sessions"][0]
        goal = self.change(goal, "miss", session_id=2)
        goal = self.change(goal, "score", score=41, weak="COA")
        self.assertIn(first, goal["sessions"])
        self.assertEqual(goal["sessions"][0]["topic"], "COA")
        due = (today() + timedelta(days=2)).isoformat()
        goal = self.change(goal, "revise", deadline=due, minutes=60)
        total = Counter()
        for item in goal["sessions"]:
            if not item["done"]:
                total[item["date"]] += item["minutes"]
                self.assertLessEqual(item["date"], due)
        self.assertLessEqual(max(total.values()), 60)
        self.change(
            goal, "revise", deadline=today().isoformat(), minutes=10, status=422
        )
        self.assertEqual(goal, self.client.get(f"goals/{goal['id']}").json())

    def test_goal_status_and_ownership(self):
        goal = self.create(days=1, topics=["OS"])
        self.login(2)
        self.assertEqual(self.client.get("goals").json(), [])
        self.assertEqual(self.client.get(f"goals/{goal['id']}").status_code, 404)
        self.change(goal, "done", session_id=1, status=404)
        self.login(1)
        goal = self.change(goal, "pause")
        self.change(goal, "done", session_id=1, status=409)
        goal = self.change(goal, "resume")
        goal = self.change(goal, "done", session_id=1)
        self.assertEqual(goal["status"], "complete")
        goal = self.change(goal, "undo", session_id=1)
        self.assertEqual(goal["status"], "active")
        self.assertEqual(self.change(goal, "archive")["status"], "archived")

    def test_ambiguous_goal_reference_does_not_modify_a_plan(self):
        self.create()
        self.create(title="Campus placement")
        before = self.client.get("goals").json()
        self.assertIn("several", self.ask("I completed day 2")["answer"])
        self.assertEqual(before, self.client.get("goals").json())

    def test_quiz_score_survives_reload_and_retry(self):
        doc = self.study_document(
            text="TCP delivers ordered data over connections. UDP sends datagrams without delivery guarantees."
        )
        reply = self.ask("Quiz me", document_id=doc)
        path = f"goals/practice/{reply['message_id']}"

        def write(version, action, status=200, **fields):
            response = self.client.put(
                path, json=dict(version=version, action=action, **fields)
            )
            self.assertEqual(response.status_code, status, response.text)
            return response.json()

        self.login(2)
        write(0, "restart", 404)
        self.login(1)
        write(0, "answer", 409, index=1)
        write(0, "answer", index=0, choice="wrong")
        write(0, "answer", 409, index=0)
        write(1, "retry", 409)
        state = write(
            1, "answer", index=1, choice=reply["quiz"][1]["correct_answer"].lower()
        )
        self.assertEqual([a["correct"] for a in state["answers"]], [False, True])
        history = self.client.get(f"conversations/{reply['conversation_id']}").json()
        self.assertEqual(history["messages"][-1]["attempt"], state)
        review = self.ask(
            "What should I study based on the quiz questions I missed?",
            conversation_id=reply["conversation_id"],
        )
        self.assertIn(reply["quiz"][0]["explanation"], review["answer"])
        self.assertEqual(write(2, "retry")["round"], [0])
        self.assertEqual(write(3, "restart")["round"], [0, 1])
        self.generate.assert_not_called()
        self.delay.assert_not_called()

    def test_stable_session_numbers_after_prioritizing_and_recall(self):
        goal = self.create()
        goal = self.change(goal, "score", score=53, weak="COA")
        self.assertEqual(goal["sessions"][0]["id"], 3)
        self.assertIn("COA", self.ask("I completed session 3")["answer"])
        self.assertIn("GATE 2027 · 1/7", self.ask("What are my goals?")["answer"])
        self.login(2)
        self.assertNotIn("GATE", self.ask("What are my goals?")["answer"])
        self.generate.assert_not_called()

    def test_closed_conversation_does_not_change_another_goal(self):
        first = self.ask("Create a 1-day study plan for OS")
        self.ask("I completed day 1", conversation_id=first["conversation_id"])
        self.create()
        before = self.client.get("goals").json()
        self.ask("I missed day 1", conversation_id=first["conversation_id"])
        self.assertEqual(self.client.get("goals").json(), before)

    def test_invalid_plan_does_not_save_any_turn(self):
        for text in [
            "Create a 31-day study plan for GATE",
            "Study plan for TOC by 2027-02-31",
            "Study plan for TOC with 20 hours daily",
        ]:
            response = self.client.post("chat", json={"question": text})
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get("goals").json(), [])
        self.assertEqual(self.client.get("conversations").json(), [])

    def test_quiz_multiple_choice_and_stale_replies(self):
        from app.models import Message

        doc = self.study_document(text="TCP delivers ordered data over connections.")
        reply = self.ask("Quiz me", document_id=doc)
        with self.sessions() as db:
            row = db.get(Message, reply["message_id"])
            row.study_data = {
                **row.study_data,
                "quiz": [
                    dict(
                        question="Which protocol?",
                        options=["TCP", "UDP", "IP", "DHCP"],
                        correct_answer="TCP",
                        explanation="Ordered delivery.",
                    )
                ],
            }
            db.commit()
        url = f"goals/practice/{reply['message_id']}"
        request = dict(version=0, action="answer", index=0, choice="TCP")
        self.assertEqual(
            self.client.put(url, json={**request, "choice": "bogus"}).status_code, 422
        )
        self.assertTrue(
            self.client.put(url, json=request).json()["answers"][0]["correct"]
        )
        self.assertEqual(self.client.put(url, json=request).status_code, 409)
        self.assertEqual(
            self.client.put(url, json=dict(action="retry", version=1)).status_code, 409
        )

    def test_daily_budget_change_in_an_ordinary_followup(self):
        response = self.ask("Make me a 5-day plan to study algorithms")
        cid = response["conversation_id"]
        self.ask(
            "I only have 30 minutes a day now. Update my plan.", conversation_id=cid
        )
        current = self.client.get(f"goals/{response['goal_id']}").json()
        self.assertEqual(current["minutes"], 30)
        self.assertEqual(current["title"], "algorithms")
        self.assertEqual(len(current["sessions"]), 5)
        self.assertTrue(all(s["minutes"] == 30 for s in current["sessions"]))
        self.delay.assert_not_called()
        self.generate.assert_not_called()

    def test_chat_only_fetches_its_own_plans(self):
        self.create()
        chat = self.ask("Create a study plan for TOC")
        path = f"goals?conversation_id={chat['conversation_id']}"
        rows = self.client.get(path).json()
        self.assertEqual([g["id"] for g in rows], [chat["goal_id"]])
        self.login(2)
        self.assertEqual(self.client.get(path).json(), [])
