import React, { useState, useRef } from 'react';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';
import { Copy, FileDown, FileText, Check, Loader2, Presentation } from 'lucide-react';
import axios from 'axios';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function OutputDisplay({ content, title, genType }) {
  const [copyDone, setCopyDone] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const [docxLoading, setDocxLoading] = useState(false);
  const [pptxLoading, setPptxLoading] = useState(false);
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
    const loadingMap = { pdf: setPdfLoading, docx: setDocxLoading, pptx: setPptxLoading };
    const setLoading = loadingMap[format];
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

  // Render math notation: handles remaining ^n → superscript, _n → subscript, fractions, radicals
  const renderMathLine = (text) => {
    if (!text) return text;

    const elements = [];
    // Regex to match math patterns:
    // 1. ^{...} or ^n  → superscript
    // 2. _{...} or _n  → subscript
    // 3. sqrt(...) or √(...)  → radical
    // 4. n/m fractions (word boundary)
    const mathPattern = /(\^(?:\{[^}]+\}|[0-9+\-n]))|(_(?:\{[^}]+\}|[0-9]))|(?:sqrt\(([^)]+)\))|(?:√\(([^)]+)\))|(?:∛\(([^)]+)\))|(?:(?<=\s|^)(\d+)\/(\d+)(?=\s|$|[,.\)]))/g;
    
    let lastIndex = 0;
    let match;
    let key = 0;
    
    // Use a simpler approach - process the string segment by segment
    const processed = text
      // Convert ^{n} and ^n to HTML-friendly markers
      .replace(/\^(\{[^}]+\})/g, (_, g) => `⟨sup⟩${g.slice(1, -1)}⟨/sup⟩`)
      .replace(/\^([0-9+\-n])/g, (_, g) => `⟨sup⟩${g}⟨/sup⟩`)
      // Convert _{n} and _n to subscript markers 
      .replace(/_(\{[^}]+\})/g, (_, g) => `⟨sub⟩${g.slice(1, -1)}⟨/sub⟩`)
      .replace(/_([0-9])/g, (_, g) => `⟨sub⟩${g}⟨/sub⟩`)
      // Convert sqrt() patterns
      .replace(/sqrt\(([^)]+)\)/gi, '⟨rad⟩$1⟨/rad⟩')
      .replace(/√\(([^)]+)\)/g, '⟨rad⟩$1⟨/rad⟩')
      .replace(/∛\(([^)]+)\)/g, '⟨crad⟩$1⟨/crad⟩');

    // Split by our markers and render
    const parts = processed.split(/(⟨sup⟩[^⟨]+⟨\/sup⟩|⟨sub⟩[^⟨]+⟨\/sub⟩|⟨rad⟩[^⟨]+⟨\/rad⟩|⟨crad⟩[^⟨]+⟨\/crad⟩)/g);
    
    return parts.map((part, idx) => {
      if (part.startsWith('⟨sup⟩')) {
        const inner = part.replace('⟨sup⟩', '').replace('⟨/sup⟩', '');
        return <sup key={idx} className="text-violet-300 text-[0.7em] align-super">{inner}</sup>;
      }
      if (part.startsWith('⟨sub⟩')) {
        const inner = part.replace('⟨sub⟩', '').replace('⟨/sub⟩', '');
        return <sub key={idx} className="text-blue-300 text-[0.7em] align-sub">{inner}</sub>;
      }
      if (part.startsWith('⟨rad⟩')) {
        const inner = part.replace('⟨rad⟩', '').replace('⟨/rad⟩', '');
        return (
          <span key={idx} className="inline-flex items-baseline">
            <span className="text-violet-300">√</span>
            <span className="border-t border-violet-400/60 px-0.5">{inner}</span>
          </span>
        );
      }
      if (part.startsWith('⟨crad⟩')) {
        const inner = part.replace('⟨crad⟩', '').replace('⟨/crad⟩', '');
        return (
          <span key={idx} className="inline-flex items-baseline">
            <span className="text-violet-300">∛</span>
            <span className="border-t border-violet-400/60 px-0.5">{inner}</span>
          </span>
        );
      }
      // Handle inline fractions: look for n⁄m (fraction slash) or remaining n/m 
      const fracParts = part.split(/(\d+⁄\d+)/g);
      if (fracParts.length > 1) {
        return fracParts.map((fp, fi) => {
          const fracMatch = fp.match(/^(\d+)⁄(\d+)$/);
          if (fracMatch) {
            return (
              <span key={`${idx}-${fi}`} className="inline-flex flex-col items-center mx-0.5 text-[0.85em] leading-none align-middle">
                <span className="border-b border-slate-400/50 pb-px px-0.5">{fracMatch[1]}</span>
                <span className="pt-px px-0.5">{fracMatch[2]}</span>
              </span>
            );
          }
          return fp;
        });
      }
      return part;
    });
  };

  const formatContent = (text) => {
    return text.split('\n').map((line, i) => {
      const trimmed = line.trim();
      if (!trimmed) return <br key={i} />;
      if (trimmed.startsWith('### ')) return <h3 key={i} className="text-lg font-semibold text-white mt-4 mb-2 font-['Outfit']">{renderMathLine(trimmed.slice(4))}</h3>;
      if (trimmed.startsWith('## ')) return <h2 key={i} className="text-xl font-semibold text-white mt-5 mb-2 font-['Outfit']">{renderMathLine(trimmed.slice(3))}</h2>;
      if (trimmed.startsWith('# ')) return <h1 key={i} className="text-2xl font-bold text-white mt-6 mb-3 font-['Outfit']">{renderMathLine(trimmed.slice(2))}</h1>;
      if (trimmed.startsWith('---')) return <hr key={i} className="border-white/10 my-4" />;
      
      // Bold text inline + math rendering
      const parts = trimmed.split(/(\*\*[^*]+\*\*)/g);
      const rendered = parts.map((part, j) => {
        if (part.startsWith('**') && part.endsWith('**')) {
          return <strong key={j} className="text-white font-semibold">{renderMathLine(part.slice(2, -2))}</strong>;
        }
        return <React.Fragment key={j}>{renderMathLine(part)}</React.Fragment>;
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
        <Button
          data-testid="download-pptx-button"
          onClick={() => handleExport('pptx')}
          disabled={pptxLoading}
          variant="secondary"
          size="sm"
          className="bg-[#1A1A22] border border-white/10 text-white hover:bg-[#252530] gap-2"
        >
          {pptxLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Presentation className="w-4 h-4" />}
          Download PowerPoint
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
