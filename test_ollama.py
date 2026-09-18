from app.services.llm_service import LLMService


llm = LLMService()

answer = llm.generate(
    "Explain Retrieval-Augmented Generation in two sentences."
)

print("\nLLM ANSWER:")
print(answer)