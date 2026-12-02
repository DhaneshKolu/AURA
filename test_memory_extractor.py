from app.services.memory_extractor import MemoryExtractor


extractor = MemoryExtractor()

result = extractor.extract(
    user_message="I prefer Java for backend development.",
    assistant_message="I understand.",
)

print("\n================================")
print("MEMORY EXTRACTION RESULT")
print("================================")
print(result)