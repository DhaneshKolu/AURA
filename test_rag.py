from app.database.session import SessionLocal
from app.services.rag_service import RAGService


db = SessionLocal()

rag = RAGService()

result = rag.answer(
    db=db,
    question="Who founded Microsoft?",
    user_id=1,
    top_k=5,
)

print("\nANSWER:")
print(result["answer"])

print("\nSOURCES:")

for source in result["sources"]:
    print(
        f"\n{source['filename']} "
        f"(score={source['score']})"
    )
    print(source["content"])


db.close()