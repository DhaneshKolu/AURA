import api from "./client";

export async function sendChatMessage({
  question,
  conversationId = null,
  documentId = null,
  topK = 5,
}) {
  const response = await api.post("/chat", {
    question,
    conversation_id: conversationId,
    document_id: documentId,
    top_k: topK,
  });

  return response.data;
}