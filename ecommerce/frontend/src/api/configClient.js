const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export async function getParsingStrategy() {
  const response = await fetch(`${API_BASE_URL}/config/parsing-strategy`);
  if (!response.ok) {
    throw new Error(`Failed to load parsing strategy: ${response.status}`);
  }
  return response.json();
}

export async function setParsingStrategy(strategy) {
  const response = await fetch(`${API_BASE_URL}/config/parsing-strategy`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ strategy }),
  });
  if (!response.ok) {
    throw new Error(`Failed to save parsing strategy: ${response.status}`);
  }
  return response.json();
}

export async function listDocuments() {
  const response = await fetch(`${API_BASE_URL}/ingestion/documents`);
  if (!response.ok) {
    throw new Error(`Failed to load document list: ${response.status}`);
  }
  return response.json();
}

export async function previewParsing(strategy, document) {
  const response = await fetch(`${API_BASE_URL}/ingestion/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ strategy, document }),
  });
  if (!response.ok) {
    throw new Error(`Failed to preview parsing: ${response.status}`);
  }
  return response.json();
}

export async function getChunkingStrategy() {
  const response = await fetch(`${API_BASE_URL}/config/chunking-strategy`);
  if (!response.ok) {
    throw new Error(`Failed to load chunking strategy: ${response.status}`);
  }
  return response.json();
}

export async function setChunkingStrategy(strategy) {
  const response = await fetch(`${API_BASE_URL}/config/chunking-strategy`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ strategy }),
  });
  if (!response.ok) {
    throw new Error(`Failed to save chunking strategy: ${response.status}`);
  }
  return response.json();
}

export async function previewChunking(strategy, document) {
  const response = await fetch(`${API_BASE_URL}/chunking/preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ strategy, document }),
  });
  if (!response.ok) {
    throw new Error(`Failed to preview chunking: ${response.status}`);
  }
  return response.json();
}

export async function getEmbeddingModel() {
  const response = await fetch(`${API_BASE_URL}/config/embedding-model`);
  if (!response.ok) {
    throw new Error(`Failed to load embedding model: ${response.status}`);
  }
  return response.json();
}

export async function setEmbeddingModel(model) {
  const response = await fetch(`${API_BASE_URL}/config/embedding-model`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model }),
  });
  if (!response.ok) {
    throw new Error(`Failed to save embedding model: ${response.status}`);
  }
  return response.json();
}

export async function getVectorStore() {
  const response = await fetch(`${API_BASE_URL}/config/vector-store`);
  if (!response.ok) {
    throw new Error(`Failed to load vector store: ${response.status}`);
  }
  return response.json();
}

export async function setVectorStore(store) {
  const response = await fetch(`${API_BASE_URL}/config/vector-store`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ store }),
  });
  if (!response.ok) {
    throw new Error(`Failed to save vector store: ${response.status}`);
  }
  return response.json();
}

export async function indexDocument(embeddingModel, document, vectorStore) {
  const response = await fetch(`${API_BASE_URL}/embedding/index`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ embedding_model: embeddingModel, document, vector_store: vectorStore }),
  });
  if (!response.ok) {
    throw new Error(`Failed to index document: ${response.status}`);
  }
  return response.json();
}

export async function searchEmbeddings(embeddingModel, query, topK, vectorStore) {
  const response = await fetch(`${API_BASE_URL}/embedding/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ embedding_model: embeddingModel, query, top_k: topK, vector_store: vectorStore }),
  });
  if (!response.ok) {
    throw new Error(`Failed to search embeddings: ${response.status}`);
  }
  return response.json();
}
