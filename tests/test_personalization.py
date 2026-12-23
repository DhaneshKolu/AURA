from unittest.mock import patch

from test_memory_flow import StudyCase

from app.services.memory_conflict_resolution import MemoryConflictResolutionService
from app.services.retrieval_service import RetrievalService
from app.workers import tasks


class KnowledgeTests(StudyCase):
    def memories(self):
        return {r["id"]: r for r in self.client.get("memories").json()}

    def test_worker_tracks_change_and_reconfirmation(self):
        self.generate.return_value = '{"relationship":"INDEPENDENT"}'
        for statement in [
            "I live in Hyderabad.",
            "I moved to Bengaluru.",
            "I live in Bengaluru.",
        ]:
            self.assertEqual(
                tasks.process_memory.run(1, statement)["status"], "completed"
            )
        rows = self.memories()
        self.assertEqual(len(rows), 2)
        prior = next(r for r in rows.values() if r["status"] == "SUPERSEDED")
        current = rows[prior["superseded_by_id"]]
        self.assertEqual(current["confirmation_count"], 2)
        self.assertTrue(prior["superseded_at"])
        self.generate.reset_mock()
        answer = self.client.post("chat", json={"question": "Where do I live?"}).json()
        self.assertIn("Bengaluru", answer["answer"])
        self.assertNotIn("Hyderabad", answer["answer"])
        self.generate.assert_not_called()

    def test_evolution_is_directional_and_specific(self):
        for category, old, new in [
            ("SKILL", "I am studying Redis.", "I have finished studying Redis."),
            ("FACT", "I work as a student.", "I now work as a developer."),
            (
                "PREFERENCE",
                "I prefer Java for backend development.",
                "I now prefer Python for backend development.",
            ),
            (
                "GOAL",
                "My goal is to run a marathon.",
                "I achieved my goal to run a marathon.",
            ),
        ]:
            with self.subTest(category):
                self.assertTrue(
                    MemoryConflictResolutionService.verify(old, new, category, category)
                )
        for new in [
            "I now prefer Python for scripting.",
            "I also prefer Go for backend.",
            "I now prefer Java or Go for backend.",
            "I might prefer Python for backend.",
            "I prefer Python for backend.",
        ]:
            self.assertFalse(
                MemoryConflictResolutionService.verify(
                    "I prefer Java for backend.", new, "PREFERENCE", "PREFERENCE"
                )
            )

    def test_pending_change_needs_current_review_and_owner(self):
        original = self.store("I live in Hyderabad.", "FACT")
        pending = self.store("I live in Mumbai.", "FACT")
        rows = self.memories()
        self.assertEqual(rows[pending]["review_ids"], [original])
        self.assertEqual(rows[pending]["status"], "CONFLICTED")
        path = f"memories/{pending}/resolve"
        data = {
            "choice": "replace",
            "reviewed": {k: v["content"] for k, v in rows.items()},
        }
        self.login(2)
        self.assertEqual(self.client.post(path, json=data).status_code, 404)
        self.login(1)
        self.assertEqual(
            self.client.post(path, json={**data, "reviewed": {}}).status_code, 409
        )
        self.assertEqual(self.client.post(path, json=data).status_code, 200)
        self.assertEqual(self.client.post(path, json=data).status_code, 409)
        self.assertEqual(self.memories()[original]["superseded_by_id"], pending)

    def test_keep_existing_and_block_inconsistent_restore(self):
        self.store("I work as a developer.", "FACT")
        pending = self.store("I work as a designer.", "FACT")
        data = {
            "choice": "keep",
            "reviewed": {k: v["content"] for k, v in self.memories().items()},
        }
        self.assertEqual(
            self.client.post(f"memories/{pending}/resolve", json=data).json()["status"],
            "ARCHIVED",
        )
        self.assertEqual(
            self.client.post(f"memories/{pending}/restore").status_code, 409
        )

    def test_personalized_document_request_is_selective(self):
        self.generate.return_value = '{"relationship":"INDEPENDENT"}'
        old = self.store("I prefer Java for backend development.", "PREFERENCE")
        new = self.store("I now prefer Python for backend development.", "PREFERENCE")
        unrelated = self.store("I prefer tea for breakfast.", "PREFERENCE")
        self.login(2)
        self.store("I prefer Rust for backend development.", "PREFERENCE")
        self.login(1)
        doc = self.study_document()
        with self.sessions() as db:
            sources = RetrievalService().get_all_user_chunks(db, 1, doc)
        self.generate.return_value = "A document answer."
        with patch.object(RetrievalService, "search", return_value=sources):
            result = self.client.post(
                "chat",
                json={
                    "question": "Explain TCP from my documents using my preferred programming language."
                },
            ).json()
        self.assertEqual(
            [r["tool"] for r in result["steps"]],
            ["document_search", "memory_search", "generate"],
        )
        self.assertEqual(result["steps"][1]["selected"], 1)
        prompt = self.generate.call_args.args[0]
        self.assertIn("ordered delivery", prompt)
        self.assertIn("Python", prompt)
        for other in ["Rust", "Java", "breakfast"]:
            self.assertNotIn(other, prompt)
        rows = self.memories()
        self.assertEqual(rows[old]["status"], "SUPERSEDED")
        self.assertEqual(rows[new]["access_count"], 1)
        self.assertEqual(rows[unrelated]["access_count"], 0)
        self.delay.assert_not_called()

    def test_missing_preference_does_not_hide_document(self):
        with patch.object(RetrievalService, "search", return_value=[]):
            reply = self.client.post(
                "chat", json={"question": "Explain DNS using my preferred language."}
            ).json()
            self.assertIn("matching document", reply["answer"])
            self.generate.assert_not_called()
        self.generate.return_value = "Grounded answer."
        doc = self.study_document()
        with self.sessions() as db:
            sources = RetrievalService().get_all_user_chunks(db, 1, doc)
        with patch.object(RetrievalService, "search", return_value=sources):
            reply = self.client.post(
                "chat", json={"question": "Explain DNS using my preferred language."}
            ).json()
            self.assertEqual(reply["answer"], "Grounded answer.")

    def test_explicit_opt_out_does_not_fall_back_to_memory_recall(self):
        key = self.store("I prefer Java for backend development.", "PREFERENCE")
        with patch.object(RetrievalService, "search", return_value=[]):
            for query in [
                "Explain TCP without my preferences.",
                "Explain TCP. Ignore my preferences.",
                "Documents only. Explain my preferred language.",
            ]:
                response = self.client.post("chat", json={"question": query})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(
                    [step["tool"] for step in response.json()["steps"]],
                    ["document_search", "generate"],
                )
        self.assertEqual(self.memories()[key]["access_count"], 0)
        self.delay.assert_not_called()

    def test_single_current_study_goal_is_used_only_when_requested(self):
        self.client.post(
            "goals", json={"title": "GATE computer networks", "target": 72}
        )
        self.login(2)
        self.client.post("goals", json={"title": "Other account"})
        self.login(1)
        doc = self.study_document()
        with self.sessions() as db:
            sources = RetrievalService().get_all_user_chunks(db, 1, doc)
        with patch.object(RetrievalService, "search", return_value=sources):
            for question, personal in [
                ("Explain TCP based on my current study goal", True),
                ("Explain TCP based on my career goals", False),
                ("Explain TCP", False),
            ]:
                response = self.client.post("chat", json={"question": question})
                self.assertEqual(response.status_code, 200, response.text)
                prompt = self.generate.call_args.args[0]
                self.assertEqual("GATE computer networks" in prompt, personal)
                self.assertNotIn("Other account", prompt)
                self.assertNotIn("72", prompt)
