import { useEffect, useState } from "react";
import {
  getParsingStrategy,
  setParsingStrategy,
  listDocuments,
  previewParsing,
} from "../api/configClient.js";

const STRATEGY_LABELS = {
  pymupdf: "PyMuPDF",
  pdfplumber: "pdfplumber",
  layout_aware: "Layout-aware parsing",
};

export default function ParsingSettings() {
  const [options, setOptions] = useState([]);
  const [selected, setSelected] = useState(null);
  const [status, setStatus] = useState("loading");

  const [documents, setDocuments] = useState([]);
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [previewText, setPreviewText] = useState(null);
  const [previewStatus, setPreviewStatus] = useState("idle");

  useEffect(() => {
    Promise.all([getParsingStrategy(), listDocuments()])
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
      await setParsingStrategy(selected);
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  }

  async function handlePreview() {
    setPreviewStatus("loading");
    setPreviewText(null);
    try {
      const result = await previewParsing(selected, selectedDocument);
      setPreviewText(result.text);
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
      <h2>Parsing strategy</h2>
      <p className="settings-description">
        Choose which PDF parsing strategy the ingestion pipeline should use,
        then preview its output on the first page of a document.
      </p>
      <div className="strategy-options">
        {options.map((option) => (
          <label key={option} className="strategy-option">
            <input
              type="radio"
              name="parsing-strategy"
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

      <h3 className="preview-heading">Preview first page</h3>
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
          {previewStatus === "loading" ? "Parsing…" : "Preview"}
        </button>
      </div>
      {previewStatus === "error" && (
        <p className="settings-message">Couldn't parse that document. Try again.</p>
      )}
      {previewText !== null && <pre className="preview-output">{previewText}</pre>}
    </div>
  );
}
