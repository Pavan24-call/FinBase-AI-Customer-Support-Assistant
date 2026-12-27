import React, { useState } from "react";

function SourceReferences({ sources }) {
  const [expanded, setExpanded] = useState(true);

  if (!sources || sources.length === 0) {
    return null;
  }

  return (
    <div className="sources-box">
      <button
        type="button"
        className="sources-toggle"
        onClick={() => setExpanded((prev) => !prev)}
      >
        <span>
          Sources ({sources.length})
        </span>
        <span className="sources-arrow">{expanded ? "Hide" : "Show"}</span>
      </button>

      {expanded && (
        <ul className="sources-list">
          {sources.map((src, index) => (
            <li key={`${src.document}-${src.page}-${index}`} className="source-card">
              <div className="source-top">
                <strong className="source-doc">{src.document}</strong>
                <span className="source-meta">
                  Page {src.page}
                  {typeof src.score === "number"
                    ? ` • ${Math.round(src.score * 100)}% match`
                    : ""}
                </span>
              </div>
              <div className="source-section">
                {src.section}
                {src.policy_ref ? ` (${src.policy_ref})` : ""}
              </div>
              {src.snippet && <p className="source-snippet">"{src.snippet}"</p>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default SourceReferences;
