import React, { useState, useRef } from 'react';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';
import { Copy, FileDown, FileText, Check, Loader2 } from 'lucide-react';
import axios from 'axios';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function OutputDisplay({ content, title, genType }) {
  const [copyDone, setCopyDone] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [docxLoading, setDocxLoading] = useState(false);
  const contentRef = useRef(null);

  if (!content) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopyDone(true);
      toast.success('Copied to clipboard');
      setTimeout(() => setCopyDone(false), 2000);
    } catch {
      toast.error('Failed to copy');
    }
  };

  const handleExport = async (format) => {
    const setLoading = format === 'pdf' ? setPdfLoading : setDocxLoading;
    setLoading(true);
    try {
      const response = await axios.post(`${API}/export/${format}`, {
        content,
        title: title || `EduForge_${genType}`,
        format,
      }, { responseType: 'blob', withCredentials: true });
      
      const blob = new Blob([response.data]);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${title || `EduForge_${genType}`}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      toast.success(`${format.toUpperCase()} downloaded`);
    } catch {
      toast.error(`Failed to export ${format.toUpperCase()}`);
    } finally {
      setLoading(false);
    }
  };

  const formatContent = (text) => {
    return text.split('\n').map((line, i) => {
      const trimmed = line.trim();
      if (!trimmed) return <br key={i} />;
      if (trimmed.startsWith('### ')) return <h3 key={i} className="text-lg font-semibold text-white mt-4 mb-2 font-['Outfit']">{trimmed.slice(4)}</h3>;
      if (trimmed.startsWith('## ')) return <h2 key={i} className="text-xl font-semibold text-white mt-5 mb-2 font-['Outfit']">{trimmed.slice(3)}</h2>;
      if (trimmed.startsWith('# ')) return <h1 key={i} className="text-2xl font-bold text-white mt-6 mb-3 font-['Outfit']">{trimmed.slice(2)}</h1>;
      if (trimmed.startsWith('---')) return <hr key={i} className="border-white/10 my-4" />;
      
      // Bold text inline
      const parts = trimmed.split(/(\*\*[^*]+\*\*)/g);
      const rendered = parts.map((part, j) => {
        if (part.startsWith('**') && part.endsWith('**')) {
          return <strong key={j} className="text-white font-semibold">{part.slice(2, -2)}</strong>;
        }
        return part;
      });
      
      return <p key={i} className="text-slate-300 leading-relaxed mb-1.5 font-['Manrope']">{rendered}</p>;
    });
  };

  return (
    <div className="animate-fade-in-up">
      {/* Action buttons */}
      <div className="flex flex-wrap gap-2 mb-4">
        <Button
          data-testid="copy-button"
          onClick={handleCopy}
          variant="secondary"
          size="sm"
          className="bg-[#1A1A22] border border-white/10 text-white hover:bg-[#252530] gap-2"
        >
          {copyDone ? <Check className="w-4 h-4 text-green-400" /> : <Copy className="w-4 h-4" />}
          {copyDone ? 'Copied' : 'Copy'}
        </Button>
        <Button
          data-testid="download-pdf-button"
          onClick={() => handleExport('pdf')}
          disabled={pdfLoading}
          variant="secondary"
          size="sm"
          className="bg-[#1A1A22] border border-white/10 text-white hover:bg-[#252530] gap-2"
        >
          {pdfLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileDown className="w-4 h-4" />}
          Download PDF
        </Button>
        <Button
          data-testid="download-docx-button"
          onClick={() => handleExport('docx')}
          disabled={docxLoading}
          variant="secondary"
          size="sm"
          className="bg-[#1A1A22] border border-white/10 text-white hover:bg-[#252530] gap-2"
        >
          {docxLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileText className="w-4 h-4" />}
          Download Word
        </Button>
      </div>

      {/* Content */}
      <div
        ref={contentRef}
        className="bg-[#111115] border border-white/5 rounded-2xl p-6 md:p-8 glow-border"
      >
        <div className="output-content">
          {formatContent(content)}
        </div>
      </div>
    </div>
  );
}
