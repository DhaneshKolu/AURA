"""Exercise a built frontend with Chromium and the isolated authenticated test API."""

import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_memory_flow import StudyCase

ORIGIN = "http://127.0.0.1:5173"


def walk(browser, width):
    case = StudyCase()
    case.setUp()
    page = browser.new_page(viewport={"width": width, "height": 825})
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        doc = case.study_document(
            text="TCP delivers ordered data over connections. UDP sends datagrams without delivery guarantees."
        )
        case.store("I live in Hyderabad.", "FACT")
        case.store("I live in Mumbai.", "FACT")
        quiz = case.client.post(
            "chat", json={"question": "Quiz me", "document_id": doc}
        ).json()

        def route(r):
            req = r.request
            url = urlsplit(req.url)
            if url.path.startswith("/api/v1/"):
                headers = {
                    "Access-Control-Allow-Origin": ORIGIN,
                    "Access-Control-Allow-Methods": "POST,PUT,PATCH,GET,DELETE",
                    "Access-Control-Allow-Headers": "authorization,content-type",
                }
                if req.method == "OPTIONS":
                    return r.fulfill(status=204, headers=headers)
                body = {"json": req.post_data_json} if req.post_data else {}
                resp = case.client.request(
                    req.method, req.url.split("/api/v1/")[1], **body
                )
                if resp.status_code >= 400:
                    errors.append(f"{url.path} {resp.status_code} {resp.text[:180]}")
                return r.fulfill(
                    status=resp.status_code,
                    body=resp.content,
                    content_type="application/json",
                    headers=headers,
                )
            if not req.url.startswith(ORIGIN + "/"):
                return r.abort()
            file = (
                url.path.lstrip("/")
                if url.path.startswith("/assets/")
                else "index.html"
            )
            return r.fulfill(path=ROOT / "frontend" / "dist" / file)

        page.route("**/*", route)


        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def check_width():
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth"
            ), page.url

        page.goto(ORIGIN + "/app/goals")
        page.get_by_label("Goal name").fill("GATE 2027")
        page.get_by_label("Topics, separated").fill("Networks, Operating systems, TOC")
        page.get_by_label("Daily minutes").fill("90")
        button("Create plan").click()
        checks = page.get_by_role("checkbox")
        checks.first.click()
        expect(page.get_by_text("1 of 7 sessions complete")).to_be_visible()
        page.reload()
        expect(checks.first).to_be_checked()
        button("Log score").click()
        page.get_by_label("Score out of 100").fill("52")
        page.get_by_label("Weak topic").fill("TOC")
        button("Save score").click()
        expect(page.get_by_text("Latest score", exact=False)).to_be_visible()
        button("Reschedule").click()
        page.get_by_label("Daily minutes").fill("60")
        button("Update schedule").click()
        expect(page.get_by_text("60 min per day", exact=False)).to_be_visible()
        check_width()
        if os.getenv("AURA_SCREENSHOTS"):
            page.screenshot(
                path=Path(os.environ["AURA_SCREENSHOTS"]) / f"goals-{width}.png"
            )
        button("Pause").click()
        button("Resume").click()
        expect(button("Pause")).to_be_visible()
        print(width, "goal lifecycle OK", flush=True)
        page.goto(ORIGIN + "/app/agent")
        ask = page.get_by_label("Ask AURA")
        ask.fill("Hello, my name is Mira")
        ask.press("Enter")
        expect(page.get_by_text("Hi Mira!", exact=False)).to_be_visible()
        ask.fill("what is this pdf says about?")
        ask.press("Enter")
        expect(
            page.get_by_text("Here’s what the document covers", exact=False)
        ).to_be_visible()
        expect(
            page.get_by_text("TCP delivers ordered data", exact=False).first
        ).to_be_visible()
        source = page.get_by_role("button", name="Source 1, notes.txt, passage 1").first
        source.click()
        expect(page.locator(".inlinePassage")).to_contain_text(
            "TCP delivers ordered data"
        )
        check_width()
        source.click()
        expect(page.locator(".inlinePassage")).to_have_count(0)
        case.generate.assert_not_called()
        check_width()
        print(width, "greeting and file overview OK", flush=True)
        mode = page.get_by_label("Chat mode")
        page.get_by_label("Document scope").select_option(str(doc))
        expect(button("Start here")).to_be_enabled()
        ask.fill("say about the document")
        ask.press("Enter")
        expect(page.locator(".reply").last).to_contain_text("From your files")
        button("Start here").click()
        expect(page.locator(".reply").last).to_contain_text("Start with TCP")
        case.generate.assert_not_called()
        case.generate.return_value = "TCP keeps data in order, like numbered envelopes."
        button("General chat · Learn about TCP").click()
        expect(mode).to_have_value("general")
        expect(page.locator(".reply").last).to_contain_text("General knowledge")
        expect(page.locator(".reply").last).to_contain_text("numbered envelopes")
        assert "UDP sends" not in case.generate.call_args.args[0]
        check_width()
        page.reload()
        expect(mode).to_have_value("general")
        case.generate.return_value = "Envelope two can arrive before envelope one."
        button("Give an example").click()
        expect(page.locator(".reply").last).to_contain_text("Envelope two")
        assert "numbered envelopes" in case.generate.call_args.args[0]
        assert case.generate.call_count == 2
        ask.fill("What's this PDF about?")
        ask.press("Enter")
        button("Ask in Auto").click()
        expect(mode).to_have_value("auto")
        expect(page.locator(".reply").last).to_contain_text("From your files")
        expect(page.get_by_label("Document scope")).to_have_value(str(doc))
        assert case.generate.call_count == 2
        expect(page.locator(".reply").last).to_contain_text("without calling Ollama")
        case.generate.return_value = "TCP delivers data in order. UDP sends datagrams without that guarantee. [1]"
        ask.fill("can you explain the things somewhat deeper")
        ask.press("Enter")
        last = page.locator(".reply").last
        expect(last).to_contain_text("Ollama explained the selected passages")
        expect(last).to_contain_text("From your files")
        assert "TCP delivers ordered data" in case.generate.call_args.args[0]
        assert "numbered envelopes" not in case.generate.call_args.args[0]
        last.locator(".sourceLink").first.click()
        expect(last.locator(".inlinePassage")).to_contain_text("UDP sends datagrams")
        page.reload()
        expect(last).to_contain_text("Ollama explained the selected passages")
        button("Go deeper").click()
        expect(page.locator(".reply")).to_contain_text(["From your files"])
        expect(button("Go deeper")).to_be_visible()
        assert case.generate.call_count == 4
        expect(last).to_contain_text("Ollama explained the selected passages")
        last.get_by_text("Timing breakdown", exact=True).click()
        expect(last).to_contain_text("Original server processing")
        expect(last).to_contain_text("Browser wait for this request")
        last.get_by_text("Timing breakdown", exact=True).click()
        check_width()
        print(width, "file-grounded tutoring and timing after reload OK", flush=True)
        if os.getenv("AURA_SCREENSHOTS"):
            page.screenshot(path=Path(os.environ["AURA_SCREENSHOTS"]) / f"chat-{width}.png")
        mode.select_option("study")
        check_width()
        mode.select_option("auto")
        page.get_by_label("Document scope").select_option("")
        case.generate.reset_mock()
        print(width, "beginner path, general chat, reload and file return OK", flush=True)
        ask.fill("Create a 3-day study plan for Networks with 2 hours per day")
        ask.press("Enter")
        page.locator(".inlineGoal input").first.click()
        expect(page.locator(".inlineGoal")).to_contain_text("1 of 3")
        page.reload()
        expect(page.locator(".inlineGoal input").first).to_be_checked()
        ask.fill("I completed day 2")
        ask.press("Enter")
        expect(page.locator(".inlineGoal")).to_contain_text("2 of 3")
        check_width()
        print(width, "inline planning OK", flush=True)
        page.goto(
            ORIGIN + f"/app/documents/{doc}/chat?conversation={quiz['conversation_id']}"
        )
        word = page.get_by_label("Your answer")
        word.fill("wrong")
        button("Check").click()
        button("Next question →").click()
        page.reload()
        expect(page.get_by_text("Question 2 / 2")).to_be_visible()
        word.fill(quiz["quiz"][1]["correct_answer"])
        button("Check").click()
        expect(button("Plan a review")).to_be_visible()
        button("Retry missed (1)").click()
        expect(page.get_by_text("Review 1 / 1", exact=False)).to_be_visible()
        page.reload()
        expect(page.get_by_text("Review 1 / 1", exact=False)).to_be_visible()
        check_width()
        print(width, "quiz resume and retry OK", flush=True)
        page.goto(ORIGIN + "/app/memories")
        button("Add Memory").click()
        expect(page.locator("textarea").first).to_be_visible()
        page.reload()
        button("Needs review (1)").click()
        button("Replace shown memories").click()
        expect(button("Needs review (0)")).to_be_visible()
        expect(page.get_by_text("I live in Mumbai.", exact=True)).to_be_visible()
        check_width()
        print(width, "memory review OK", flush=True)
        page.goto(ORIGIN + "/app/insights")
        expect(page.get_by_text("1 of 2 correct")).to_be_visible()
        expect(page.get_by_text("3 / 10")).to_be_visible()
        assert (
            page.locator(".insightChart button small").first.bounding_box()["height"]
            < 23
        )
        check_width()
        if os.getenv("AURA_SCREENSHOTS"):
            page.screenshot(
                path=Path(os.environ["AURA_SCREENSHOTS"]) / f"insights-{width}.png",
                full_page=True,
            )
        button("Benchmark").click()
        expect(page.get_by_text("Retrieval benchmark")).to_be_visible()
        check_width()
        button("My activity").click()
        print(width, "personal insights and sample OK", flush=True)
        assert not errors, errors
    except Exception:
        print(
            errors,
            page.evaluate(
                "Array.from(document.querySelectorAll('*')).filter(x=>x.getBoundingClientRect().right>innerWidth+2).slice(0,5).map(x=>[x.className,x.getBoundingClientRect().right])"
            ),
        )
        print(page.locator("body").inner_text()[:1500])
        raise
    finally:
        page.close()
        case.doCleanups()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"),
            args=["--disable-dev-shm-usage", "--disable-gpu"],
        )
        try:
            for width in [390, 1366]:
                walk(browser, width)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
