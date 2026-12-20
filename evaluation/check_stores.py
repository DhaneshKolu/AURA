"""Read-only SQL/Qdrant audit. Prints counts only. Run during a quiet period."""

from app.database.session import SessionLocal
from app.models import Document, DocumentChunk, Memory
from app.services.qdrant_service import QdrantService


def differences(client, name, expected, keys):
    found = {}
    if client.collection_exists(name):
        offset = None
        while True:
            points, offset = client.scroll(
                collection_name=name,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for point in points:
                found[point.id] = tuple((point.payload or {}).get(key) for key in keys)
            if offset is None:
                break
    return dict(
        missing=len(expected.keys() - found.keys()),
        orphan=len(found.keys() - expected.keys()),
        mismatched=sum(found[k] != expected[k] for k in found.keys() & expected.keys()),
    )


if __name__ == "__main__":
    service = QdrantService()
    with SessionLocal() as db:
        memories = {
            m.id: (m.user_id, m.id, m.content, m.memory_type) for m in db.query(Memory)
        }
        chunks = {
            c.id: (owner, c.id, c.document_id, c.content)
            for c, owner in db.query(DocumentChunk, Document.user_id).join(Document)
        }
        reports = [
            differences(
                service.client,
                service.MEMORY_COLLECTION_NAME,
                memories,
                ["user_id", "memory_id", "content", "memory_type"],
            ),
            differences(
                service.client,
                service.collection_name,
                chunks,
                ["user_id", "chunk_id", "document_id", "content"],
            ),
        ]
        print(dict(memories=reports[0], documents=reports[1]))
        raise SystemExit(int(any(any(row.values()) for row in reports)))
