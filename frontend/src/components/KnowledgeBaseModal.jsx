import React, { useState, useEffect } from 'react';
import {
  X,
  BookOpen,
  FileText,
  Upload,
  Search,
  Check,
  Copy,
  Layers,
  Database,
  ExternalLink,
  ChevronRight,
  Sparkles,
  RefreshCw,
  ShieldCheck,
  Filter,
} from 'lucide-react';

export default function KnowledgeBaseModal({ isOpen, onClose }) {
  const [documents, setDocuments] = useState([]);
  const [totalChunks, setTotalChunks] = useState(0);
  const [collectionInfo, setCollectionInfo] = useState({});
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [docContent, setDocContent] = useState('');
  const [loadingDoc, setLoadingDoc] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('ALL');
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState('');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (isOpen) {
      fetchDocuments();
    }
  }, [isOpen]);

  const fetchDocuments = async () => {
    try {
      const res = await fetch('/api/v1/knowledge-base/documents');
      if (res.ok) {
        const data = await res.json();
        setDocuments(data.documents || []);
        setTotalChunks(data.total_chunks || 0);
        setCollectionInfo({
          collection: data.collection_name,
          model: data.embedding_model,
        });
        if (data.documents?.length > 0 && !selectedDoc) {
          selectDocument(data.documents[0].filename);
        }
      }
    } catch (err) {
      console.error('Failed to load documents:', err);
    }
  };

  const selectDocument = async (filename) => {
    setSelectedDoc(filename);
    setLoadingDoc(true);
    setDocContent('');
    try {
      const res = await fetch(`/api/v1/knowledge-base/documents/${encodeURIComponent(filename)}`);
      if (res.ok) {
        const data = await res.json();
        setDocContent(data.content || '');
      }
    } catch (err) {
      console.error('Failed to load doc content:', err);
    } finally {
      setLoadingDoc(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadMessage('Indexing in Qdrant Vector DB...');
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/v1/knowledge-base/documents/upload', {
        method: 'POST',
        body: fd,
      });
      if (res.ok) {
        const data = await res.json();
        setUploadMessage(`Indexed "${data.filename}" (${data.upserted_chunks} chunks)!`);
        await fetchDocuments();
        selectDocument(data.filename);
        setTimeout(() => setUploadMessage(''), 4000);
      } else {
        const err = await res.json();
        setUploadMessage(`Upload failed: ${err.detail || 'Unknown error'}`);
      }
    } catch (err) {
      setUploadMessage(`Upload error: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const copyContent = () => {
    if (!docContent) return;
    navigator.clipboard.writeText(docContent).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  if (!isOpen) return null;

  const currentDocMeta = documents.find((d) => d.filename === selectedDoc);

  const filteredDocs = documents.filter((doc) => {
    const matchesSearch =
      (doc.filename || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (doc.doc_id || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
      (doc.issuing_organization || '').toLowerCase().includes(searchQuery.toLowerCase());

    if (selectedCategory === 'ALL') return matchesSearch;
    if (selectedCategory === 'ACS') return matchesSearch && (doc.condition === 'ACS' || doc.filename.includes('acs'));
    if (selectedCategory === 'PE') return matchesSearch && (doc.condition === 'PE' || doc.filename.includes('pe'));
    if (selectedCategory === 'SEPSIS') return matchesSearch && (doc.condition === 'Sepsis' || doc.filename.includes('sepsis'));
    if (selectedCategory === 'SCORES') return matchesSearch && (doc.document_type === 'scoring_reference' || doc.filename.includes('score'));
    return matchesSearch;
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-slate-950/70 backdrop-blur-md animate-fadeIn">
      <div className="relative w-full max-w-5xl h-[88vh] max-h-[820px] rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col overflow-hidden transition-all">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/50">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900/60 flex items-center justify-center text-rose-700 dark:text-rose-400">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-black tracking-tight text-slate-900 dark:text-slate-100">
                  Medora Clinical Knowledge Base & Guidelines
                </h3>
                <span className="px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/60 text-[10px] font-bold text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-900 flex items-center gap-1">
                  <ShieldCheck className="w-3 h-3" />
                  <span>Approved Sources</span>
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Peer-reviewed clinical guidelines (ACC/AHA, SSC, NICE, ACR) indexed for deterministic & shared RAG retrieval
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={fetchDocuments}
              title="Refresh Knowledge Base"
              className="p-2 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
            <button
              onClick={onClose}
              className="p-2 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Category Filter Bar */}
        <div className="px-6 py-2 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 flex items-center justify-between gap-2 overflow-x-auto">
          <div className="flex items-center gap-1">
            {[
              { id: 'ALL', label: 'All Documents' },
              { id: 'ACS', label: 'ACS (ACC/AHA 2025)' },
              { id: 'PE', label: 'PE (AHA/ACC 2026)' },
              { id: 'SEPSIS', label: 'Sepsis (SSC 2026 / NICE)' },
              { id: 'SCORES', label: 'Clinical Scores' },
            ].map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setSelectedCategory(cat.id)}
                className={`px-3 py-1 rounded-lg text-xs font-bold transition-all whitespace-nowrap ${
                  selectedCategory === cat.id
                    ? 'bg-rose-700 text-white'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <div className="relative w-48 flex-shrink-0">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search guidelines..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-3 py-1 text-xs rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200 focus:outline-none focus:ring-1 focus:ring-rose-500"
            />
          </div>
        </div>

        {/* Body Split */}
        <div className="flex-1 grid grid-cols-1 md:grid-cols-[320px_1fr] overflow-hidden">
          {/* Left Sidebar: Document List */}
          <div className="border-r border-slate-200 dark:border-slate-800 flex flex-col bg-slate-50/40 dark:bg-slate-950/30">
            {/* Document List */}
            <div className="flex-1 overflow-y-auto p-3 space-y-2">
              <div className="px-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 flex justify-between">
                <span>Indexed Sources ({filteredDocs.length})</span>
                <span className="font-mono text-emerald-600 dark:text-emerald-400">Approved</span>
              </div>

              {filteredDocs.map((doc) => {
                const isSelected = selectedDoc === doc.filename;
                const sizeKb = (doc.size_bytes / 1024).toFixed(1);
                return (
                  <button
                    key={doc.filename}
                    type="button"
                    onClick={() => selectDocument(doc.filename)}
                    className={`w-full text-left p-3 rounded-xl border transition-all ${
                      isSelected
                        ? 'bg-rose-50 dark:bg-rose-950/40 border-rose-500 dark:border-rose-600 shadow-xs'
                        : 'bg-white dark:bg-slate-900/70 border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-[10px] font-mono font-bold px-1.5 py-0.2 rounded bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300">
                        {doc.doc_id || 'DOC'}
                      </span>
                      <span className="text-[9px] font-black uppercase px-1.5 py-0.2 rounded bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300">
                        {doc.governance_status?.toUpperCase() || 'APPROVED'}
                      </span>
                    </div>

                    <div className="text-xs font-bold text-slate-900 dark:text-slate-100 line-clamp-1 mb-1">
                      {doc.filename}
                    </div>

                    <div className="flex items-center justify-between text-[10px] text-slate-500 dark:text-slate-400 font-mono">
                      <span>{doc.issuing_organization || 'Authority'} ({doc.publication_year || 2026})</span>
                      <span>{sizeKb} KB</span>
                    </div>
                  </button>
                );
              })}

              {filteredDocs.length === 0 && (
                <div className="text-center py-8 text-xs text-slate-400">
                  No matching documents found.
                </div>
              )}
            </div>

            {/* Upload Zone */}
            <div className="p-3 border-t border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/50">
              <label className="flex items-center justify-center gap-2 p-2 rounded-xl border border-dashed border-rose-300 dark:border-rose-900/60 hover:border-rose-500 bg-rose-50/30 dark:bg-rose-950/20 cursor-pointer transition-all">
                <Upload className="w-3.5 h-3.5 text-rose-700 dark:text-rose-400" />
                <span className="text-xs font-bold text-slate-800 dark:text-slate-200">
                  {uploading ? 'Embedding…' : 'Ingest Clinical Guideline'}
                </span>
                <input
                  type="file"
                  accept=".md,.txt,.pdf"
                  onChange={handleFileUpload}
                  disabled={uploading}
                  className="hidden"
                />
              </label>
              {uploadMessage && (
                <div className="mt-1 text-[10px] font-semibold text-rose-700 dark:text-rose-400 text-center animate-pulse">
                  {uploadMessage}
                </div>
              )}
            </div>
          </div>

          {/* Right Main Panel: Document Details & Content */}
          <div className="flex flex-col overflow-hidden bg-white dark:bg-slate-900">
            {selectedDoc ? (
              <>
                {/* Document Top Bar */}
                <div className="p-4 border-b border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/40">
                  <div className="flex items-center justify-between mb-2 flex-wrap gap-2">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300">
                          {currentDocMeta?.doc_id || 'DOC'}
                        </span>
                        <h4 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                          {selectedDoc}
                        </h4>
                        <span className="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300">
                          {currentDocMeta?.governance_status?.toUpperCase() || 'APPROVED'}
                        </span>
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-3 font-mono text-[11px]">
                        <span>Issuing Org: <strong className="text-slate-700 dark:text-slate-300">{currentDocMeta?.issuing_organization || 'Medical Authority'}</strong></span>
                        <span>Version: <strong className="text-slate-700 dark:text-slate-300">v{currentDocMeta?.guideline_version || '1.0'} ({currentDocMeta?.publication_year || 2026})</strong></span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {currentDocMeta?.source_url && (
                        <a
                          href={currentDocMeta.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-rose-700 dark:text-rose-400 transition-all"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                          <span>Official Source</span>
                        </a>
                      )}
                      <button
                        type="button"
                        onClick={copyContent}
                        className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 transition-all"
                      >
                        {copied ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
                        <span>{copied ? 'Copied' : 'Copy'}</span>
                      </button>
                    </div>
                  </div>

                  {currentDocMeta?.sha256 && (
                    <div className="font-mono text-[10px] text-slate-400 dark:text-slate-500 truncate pt-1 border-t border-slate-200 dark:border-slate-800/60">
                      Document SHA-256: {currentDocMeta.sha256}
                    </div>
                  )}
                </div>

                {/* Content Viewer */}
                <div className="flex-1 p-6 overflow-y-auto">
                  {loadingDoc ? (
                    <div className="h-full flex items-center justify-center text-xs text-slate-400 animate-pulse">
                      Loading guideline content…
                    </div>
                  ) : (
                    <pre className="font-sans text-xs leading-relaxed text-slate-800 dark:text-slate-200 whitespace-pre-wrap select-text">
                      {docContent}
                    </pre>
                  )}
                </div>
              </>
            ) : (
              <div className="flex-1 flex flex-col items-center justify-center p-8 text-center text-slate-400">
                <FileText className="w-12 h-12 stroke-[1.5] mb-2 opacity-50" />
                <p className="text-xs">Select a guideline from the list to view its full text and evidence references.</p>
              </div>
            )}

            {/* Qdrant Infrastructure Bar */}
            <div className="px-6 py-2.5 border-t border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-950/60 flex items-center justify-between text-[11px] text-slate-500">
              <div className="flex items-center gap-2">
                <Database className="w-3.5 h-3.5 text-rose-700 dark:text-rose-400" />
                <span>Qdrant Collection:</span>
                <span className="font-mono font-bold text-slate-800 dark:text-slate-200">
                  {collectionInfo.collection || 'medical_knowledge'}
                </span>
                <span className="text-rose-700 dark:text-rose-400 font-bold ml-2">
                  ({totalChunks} Chunks)
                </span>
              </div>
              <div className="flex items-center gap-2 font-mono text-[10px]">
                <Layers className="w-3.5 h-3.5 text-slate-400" />
                <span>Governance: Approved Only</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
