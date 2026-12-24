import api from "./client";

export function retrievalDepth() {
  const value = Number(localStorage.getItem("aura_top_k"));
  return Number.isInteger(value) && value >= 1 && value <= 10 ? value : 5;
}

export async function sendChatMessage({
  question,
  mode = "auto",
  signal,
  requestId,
  conversationId = null,
  documentId = null,
  topK = retrievalDepth(),
}) {
  const response = await api.post(
    "/chat",
    {
      question,
      mode,
      request_id: requestId,
      conversation_id: conversationId,
      document_id: documentId,
      top_k: topK,
    },
    { signal, timeout: 135000 },
  );

  return response.data;
}
