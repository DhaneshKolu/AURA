import api from "./client";

// =========================================================
// GET ALL MEMORIES
// =========================================================

export async function getMemories() {
  const response = await api.get("/memories");

  return response.data;
}

// =========================================================
// GET ONE MEMORY
// =========================================================

export async function getMemory(memoryId) {
  const response = await api.get(
    `/memories/${memoryId}`
  );

  return response.data;
}

// =========================================================
// CREATE MEMORY
// =========================================================

export async function createMemory(data) {
  const response = await api.post(
    "/memories",
    data
  );

  return response.data;
}

// =========================================================
// UPDATE MEMORY
// =========================================================

export async function updateMemory(
  memoryId,
  data
) {
  const response = await api.put(
    `/memories/${memoryId}`,
    data
  );

  return response.data;
}

// =========================================================
// DELETE MEMORY
// =========================================================

export async function deleteMemory(memoryId) {
  const response = await api.delete(
    `/memories/${memoryId}`
  );

  return response.data;
}

// =========================================================
// SEARCH MEMORIES
// =========================================================

export async function searchMemories(
  query,
  topK = 5
) {
  const response = await api.post(
    "/memories/search",
    {
      query,
      top_k: topK,
    }
  );

  return response.data;
}

export async function setArchived(memoryId, archived) {
  const action = archived ? "archive" : "restore";
  const response = await api.post(`/memories/${memoryId}/${action}`);
  return response.data;
}

export async function resolveMemory(memory, peers, choice) {
  await api.post('/memories/' + memory.id + '/resolve', {
    choice,
    reviewed: Object.fromEntries([memory, ...peers].map((m) => [m.id, m.content])),
  });
}
