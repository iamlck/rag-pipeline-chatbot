import { useEffect, useState } from "react";
import {
  getChunkingStrategy,
  setChunkingStrategy,
  listDocuments,
  previewChunking,
} from "../api/configClient.js";

const STRATEGY_LABELS = {
  fixed: "Fixed-size",
  recursive: "Recursive",
  sentence_window: "Sentence window retrieval",
  hierarchical: "Hierarchical",
  semantic: "Semantic (lexical proxy)",
  document_aware: "Document-type aware",
};

export default function ChunkingSettings() {
  const [options, setOptions] = useState([]);
  const [selected, setSelected] = useState(null);
  const [status, setStatus] = useState("loading");

  const [documents, setDocuments] = useState([]);
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [previewChunks, setPreviewChunks] = useState(null);
  const [previewTotal, setPreviewTotal] = useState(null);
  const [previewStatus, setPreviewStatus] = useState("idle");

  useEffect(() => {
    Promise.all([getChunkingStrategy(), listDocuments()])
      .then(([strategyData, documentsData]) => {
        setOptions(strategyData.options);
        setSelected(strategyData.strategy);
        setDocuments(documentsData.documents);
        setSelectedDocument(documentsData.documents[0]);
        setStatus("ready");
      })
      .catch(() => setStatus("error"));
  }, []);

  async function handleSave() {
    setStatus("saving");
    try {
      await setChunkingStrategy(selected);
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  }

  async function handlePreview() {
    setPreviewStatus("loading");
    setPreviewChunks(null);
    setPreviewTotal(null);
    try {
      const result = await previewChunking(selected, selectedDocument);
      setPreviewChunks(result.chunks);
      setPreviewTotal(result.total_chunks);
      setPreviewStatus("ready");
    } catch {
      setPreviewStatus("error");
    }
  }

  if (status === "loading") {
    return <p className="settings-message">Loading current setting…</p>;
  }

  if (status === "error" && options.length === 0) {
    return <p className="settings-message">Couldn't reach the backend. Is it running?</p>;
  }

  return (
    <div className="settings-page">
      <h2>Chunking strategy</h2>
      <p className="settings-description">
        Choose which chunking strategy the ingestion pipeline should use,
        then preview the chunks it produces for a document.
      </p>
      <div className="strategy-options">
        {options.map((option) => (
          <label key={option} className="strategy-option">
            <input
              type="radio"
              name="chunking-strategy"
              value={option}
              checked={selected === option}
              onChange={() => setSelected(option)}
            />
            {STRATEGY_LABELS[option] || option}
          </label>
        ))}
      </div>
      <button onClick={handleSave} disabled={status === "saving"}>
        Save
      </button>
      {status === "saved" && <p className="settings-message settings-message--success">Saved.</p>}
      {status === "error" && <p className="settings-message">Couldn't save. Try again.</p>}

      <h3 className="preview-heading">Preview chunks</h3>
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
        <button onClick={handlePreview} disabled={previewStatus === "loading"}>
          {previewStatus === "loading" ? "Chunking…" : "Preview"}
        </button>
      </div>
      {previewStatus === "error" && (
        <p className="settings-message">Couldn't chunk that document. Try again.</p>
      )}
      {previewChunks !== null && (
        <div className="chunk-list">
          <p className="settings-message">
            Showing {previewChunks.length} of {previewTotal} chunks
          </p>
          {previewChunks.map((chunk) => (
            <div key={chunk.chunk_id} className="chunk-item">
              <div className="chunk-item-meta">
                Page {chunk.page} · {chunk.chunk_id}
              </div>
              <div className="chunk-item-text">{chunk.text}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
