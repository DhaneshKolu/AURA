from test_memory_flow import StudyCase

from evaluation.study_benchmark import compare, latencies, ranking


class InsightTests(StudyCase):
    def test_private_aggregate_and_quiz_to_plan(self):
        self.store("My goal is to pass GATE.", "GOAL")
        doc = self.study_document(
            text="TCP delivers ordered data over connections. UDP sends datagrams without delivery guarantees."
        )
        quiz = self.client.post(
            "chat", json={"question": "Quiz me", "document_id": doc}
        ).json()
        path = f"goals/practice/{quiz['message_id']}"
        for i, question in enumerate(quiz["quiz"]):
            self.assertEqual(
                self.client.put(
                    path,
                    json={
                        "version": i,
                        "action": "answer",
                        "index": i,
                        "choice": question["correct_answer"] if i else "incorrect",
                    },
                ).status_code,
                200,
            )
        plan = self.client.post(
            "chat",
            json={
                "question": "Create a study plan from my missed quiz questions",
                "conversation_id": quiz["conversation_id"],
            },
        ).json()
        goal = self.client.get(f"goals/{plan['goal_id']}").json()
        self.assertIn(quiz["quiz"][0]["explanation"], goal["sessions"][0]["task"])
        self.assertEqual(len(goal["sessions"]), 1)
        self.assertEqual(
            self.client.put(
                path, json={"version": len(quiz["quiz"]), "action": "retry"}
            ).status_code,
            200,
        )
        response = self.client.get("insights")
        data = response.json()
        self.assertEqual(data["practice"], {"quizzes": 1, "answered": 2, "correct": 1})
        self.assertEqual(data["goals"], {"active": 1})
        self.assertEqual(data["memories"], {"ACTIVE": 1})
        self.assertEqual(data["tools"]["quiz"]["calls"], 1)
        self.assertEqual(data["sessions"], {"done": 0, "planned": 1})
        for text in ["GATE", "TCP", "incorrect", "quiz questions", "test1@example.org"]:
            self.assertNotIn(text, response.text)
        self.login(2)
        other = self.client.get("insights").json()
        self.assertEqual(other["practice"]["answered"], 0)
        self.assertEqual(other["turns"], 0)
        for key in ("memories", "goals", "tools"):
            self.assertEqual(other[key], {})
        self.generate.assert_not_called()

    def test_benchmark_statistics(self):
        self.assertTrue(ranking(50, 2)["target_at_one"])
        self.assertEqual(latencies(range(1, 21))["p95_ms"], 19)

        def rows(values):
            return {
                "summary": {},
                "cases": [
                    {"question": str(i), "expected_ids": [1], "k": 1, "recall_at_k": v}
                    for i, v in enumerate(values)
                ],
            }

        metrics = compare({"baseline": rows([1, 0, 1]), "adaptive": rows([0, 1, 1])})
        self.assertEqual(metrics["regressions"], ["0"])
        self.assertEqual(metrics["sign_test_p"], 1)
