import api from "./client";

export async function runAgent({
  question,
  documentId = null,
  conversationId = null,
  topK = 5,
}) {
  const response = await api.post("/chat", {
    question,
    document_id: documentId,
    conversation_id: conversationId,
    top_k: topK,
  });

  return response.data;
}