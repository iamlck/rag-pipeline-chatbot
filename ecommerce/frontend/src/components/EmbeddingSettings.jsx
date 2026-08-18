import { useEffect, useState } from "react";
import {
  getEmbeddingModel,
  setEmbeddingModel,
  getVectorStore,
  setVectorStore,
  listDocuments,
  indexDocument,
  searchEmbeddings,
} from "../api/configClient.js";

const MODEL_LABELS = {
  "all-MiniLM-L6-v2": "MiniLM (fast, general-purpose)",
  "bge-small-en-v1.5": "BGE-small",
  "e5-small-v2": "E5-small",
};

const STORE_LABELS = {
  faiss: "FAISS (local file index)",
  chroma: "ChromaDB (docker service)",
};

export default function EmbeddingSettings() {
  const [modelOptions, setModelOptions] = useState([]);
  const [selectedModel, setSelectedModel] = useState(null);
  const [storeOptions, setStoreOptions] = useState([]);
  const [selectedStore, setSelectedStore] = useState(null);
  const [status, setStatus] = useState("loading");

  const [documents, setDocuments] = useState([]);
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [indexResult, setIndexResult] = useState(null);
  const [indexStatus, setIndexStatus] = useState("idle");

  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [searchResults, setSearchResults] = useState(null);
  const [searchStatus, setSearchStatus] = useState("idle");

  useEffect(() => {
    Promise.all([getEmbeddingModel(), getVectorStore(), listDocuments()])
      .then(([modelData, storeData, documentsData]) => {
        setModelOptions(modelData.options);
        setSelectedModel(modelData.model);
        setStoreOptions(storeData.options);
        setSelectedStore(storeData.store);
        setDocuments(documentsData.documents);
        setSelectedDocument(documentsData.documents[0]);
        setStatus("ready");
      })
      .catch(() => setStatus("error"));
  }, []);

  async function handleSave() {
    setStatus("saving");
    try {
      await Promise.all([setEmbeddingModel(selectedModel), setVectorStore(selectedStore)]);
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  }

  async function handleIndex() {
    setIndexStatus("loading");
    setIndexResult(null);
    try {
      const result = await indexDocument(selectedModel, selectedDocument, selectedStore);
      setIndexResult(result);
      setIndexStatus("ready");
    } catch {
      setIndexStatus("error");
    }
  }

  async function handleSearch() {
    setSearchStatus("loading");
    setSearchResults(null);
    try {
      const result = await searchEmbeddings(selectedModel, query, topK, selectedStore);
      setSearchResults(result);
      setSearchStatus("ready");
    } catch {
      setSearchStatus("error");
    }
  }

  if (status === "loading") {
    return <p className="settings-message">Loading current setting…</p>;
  }

  if (status === "error" && modelOptions.length === 0) {
    return <p className="settings-message">Couldn't reach the backend. Is it running?</p>;
  }

  return (
    <div className="settings-page">
      <h2>Embedding model</h2>
      <p className="settings-description">
        Choose which embedding model and vector store to use, then index a
        document and try a search.
      </p>
      <div className="strategy-options">
        {modelOptions.map((option) => (
          <label key={option} className="strategy-option">
            <input
              type="radio"
              name="embedding-model"
              value={option}
              checked={selectedModel === option}
              onChange={() => setSelectedModel(option)}
            />
            {MODEL_LABELS[option] || option}
          </label>
        ))}
      </div>

      <h3 className="preview-heading">Vector store</h3>
      <div className="strategy-options">
        {storeOptions.map((option) => (
          <label key={option} className="strategy-option">
            <input
              type="radio"
              name="vector-store"
              value={option}
              checked={selectedStore === option}
              onChange={() => setSelectedStore(option)}
            />
            {STORE_LABELS[option] || option}
          </label>
        ))}
      </div>

      <button onClick={handleSave} disabled={status === "saving"}>
        Save
      </button>
      {status === "saved" && <p className="settings-message settings-message--success">Saved.</p>}
      {status === "error" && <p className="settings-message">Couldn't save. Try again.</p>}

      <h3 className="preview-heading">Index a document</h3>
      <p className="settings-description">
        The first index run for a model downloads its weights — this can
        take a while.
      </p>
      <div className="preview-controls">
        <select
          value={selectedDocument || ""}
          onChange={(e) => setSelectedDocument(e.target.value)}
        >
          {documents.map((document) => (
            <option key={document} value={document}>
              {document}
            </option>
          ))}
        </select>
        <button onClick={handleIndex} disabled={indexStatus === "loading"}>
          {indexStatus === "loading" ? "Indexing…" : "Index"}
        </button>
      </div>
      {indexStatus === "error" && (
        <p className="settings-message">Couldn't index that document. Try again.</p>
      )}
      {indexResult !== null && (
        <p className="settings-message settings-message--success">
          Indexed {indexResult.chunk_count} chunks into {STORE_LABELS[indexResult.store] || indexResult.store} —{" "}
          {indexResult.count} total vectors stored
        </p>
      )}

      <h3 className="preview-heading">Search</h3>
      <div className="preview-controls">
        <input
          type="text"
          placeholder="Ask a question…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <input
          type="number"
          min="1"
          max="20"
          value={topK}
          onChange={(e) => setTopK(Number(e.target.value))}
          style={{ width: 60 }}
        />
        <button onClick={handleSearch} disabled={searchStatus === "loading" || !query}>
          {searchStatus === "loading" ? "Searching…" : "Search"}
        </button>
      </div>
      {searchStatus === "error" && (
        <p className="settings-message">Couldn't search. Try again.</p>
      )}
      {searchResults !== null && (
        <div className="chunk-list">
          <p className="settings-message">
            {searchResults.results.length} results from {STORE_LABELS[searchResults.store] || searchResults.store}
          </p>
          {searchResults.results.map((result, i) => (
            <div key={result.chunk_id} className="chunk-item">
              <div className="chunk-item-meta">
                #{i + 1} · score {result.score.toFixed(3)} · page {result.page}
              </div>
              <div className="chunk-item-text">{result.text}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
