import api from "./client";

export async function uploadDocument(file) {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post(
    "/documents/upload",
    formData,
    {
      headers: {
        "Content-Type": "multipart/form-data",
      },
    }
  );

  return response.data;
}

export async function getDocuments() {
  const response = await api.get("/documents");

  return response.data;
}

export async function getDocument(documentId) {
  const response = await api.get(
    `/documents/${documentId}`
  );

  return response.data;
}

export async function deleteDocument(documentId) {
  await api.delete(
    `/documents/${documentId}`
  );
}