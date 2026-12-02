import api from "./client";

export async function getConversations(
  documentId = null
) {
  const params = {};

  if (
    documentId !== null &&
    documentId !== undefined
  ) {
    params.document_id = documentId;
  }

  const response = await api.get(
    "/conversations",
    {
      params,
    }
  );

  return response.data;
}

export async function getConversation(
  conversationId
) {
  const response = await api.get(
    `/conversations/${conversationId}`
  );

  return response.data;
}

export async function deleteConversation(
  conversationId
) {
  await api.delete(
    `/conversations/${conversationId}`
  );
}

export async function deleteAllConversations() {
  await api.delete("/conversations");
}