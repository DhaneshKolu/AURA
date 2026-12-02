from app.agent.planner import AgentPlanner


def main():

    planner = AgentPlanner()

    queries = [
        "Create a quiz about AURA",
        "Make flashcards from my documents",
        "Summarize my documents",
        "What is my career goal?",
        "What is AURA?",
    ]

    for query in queries:

        plan = planner.plan(query)

        print("\nQuery:")
        print(query)

        print("Plan:")

        for step in plan.steps:
            print(f"  -> {step.tool_name}")


if __name__ == "__main__":
    main()