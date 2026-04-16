import React, { useState, useEffect } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import OutputDisplay from '@/components/OutputDisplay';
import {
  FileText,
  ClipboardList,
  BookOpen,
  Trash2,
  ChevronRight,
  Sparkles,
  Loader2,
  Eye,
} from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const typeConfig = {
  worksheet: { icon: FileText, label: 'Worksheet', color: 'text-violet-400', bg: 'bg-violet-500/10' },
  quiz: { icon: ClipboardList, label: 'Quiz', color: 'text-blue-400', bg: 'bg-blue-500/10' },
  lesson: { icon: BookOpen, label: 'Lesson', color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
};

export default function DashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [generations, setGenerations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedGen, setSelectedGen] = useState(null);
  const [deleting, setDeleting] = useState(null);

  useEffect(() => {
    if (user) fetchGenerations();
    else setLoading(false);
  }, [user]);

  const fetchGenerations = async () => {
    try {
      const { data } = await axios.get(`${API}/generations`, { withCredentials: true });
      setGenerations(data);
    } catch {
      toast.error('Failed to load generations');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id) => {
    setDeleting(id);
    try {
      await axios.delete(`${API}/generations/${id}`, { withCredentials: true });
      setGenerations((prev) => prev.filter((g) => g.id !== id));
      if (selectedGen?.id === id) setSelectedGen(null);
      toast.success('Generation deleted');
    } catch {
      toast.error('Failed to delete');
    } finally {
      setDeleting(null);
    }
  };

  if (selectedGen) {
    return (
      <div data-testid="generation-detail-view" className="max-w-4xl mx-auto space-y-6 animate-fade-in-up">
        <button
          data-testid="back-to-dashboard"
          onClick={() => setSelectedGen(null)}
          className="text-slate-400 hover:text-white text-sm flex items-center gap-1 transition-colors font-['Manrope']"
        >
          &larr; Back to Dashboard
        </button>
        <div className="flex items-center gap-3">
          {(() => {
            const cfg = typeConfig[selectedGen.gen_type] || typeConfig.worksheet;
            const Icon = cfg.icon;
            return <div className={`w-10 h-10 rounded-lg ${cfg.bg} flex items-center justify-center`}><Icon className={`w-5 h-5 ${cfg.color}`} strokeWidth={1.5} /></div>;
          })()}
          <div>
            <h2 className="text-2xl font-bold text-white font-['Outfit'] tracking-tight">{selectedGen.topic}</h2>
            <p className="text-slate-400 text-sm font-['Manrope']">{selectedGen.subject} &middot; {selectedGen.grade_level} &middot; {selectedGen.difficulty}</p>
          </div>
        </div>
        <OutputDisplay content={selectedGen.content} title={`${selectedGen.subject}_${selectedGen.topic}`} genType={selectedGen.gen_type} />
      </div>
    );
  }

  return (
    <div data-testid="dashboard-page" className="max-w-6xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl sm:text-4xl font-bold text-white tracking-tight font-['Outfit']">Dashboard</h1>
        <p className="text-slate-400 mt-2 font-['Manrope']">
          {user ? 'Your saved generations' : 'Sign in to save and access your generations'}
        </p>
      </div>

      {!user ? (
        <div className="bg-[#111115] border border-white/5 rounded-2xl p-12 text-center">
          <Sparkles className="w-12 h-12 text-violet-400 mx-auto mb-4" strokeWidth={1.5} />
          <h3 className="text-xl font-semibold text-white mb-2 font-['Outfit']">Welcome to EduForge AI</h3>
          <p className="text-slate-400 mb-6 max-w-md mx-auto font-['Manrope']">
            Create worksheets, quizzes, and lesson summaries in seconds. Sign in to save your work.
          </p>
          <div className="flex flex-wrap gap-3 justify-center">
            <Button
              data-testid="dashboard-sign-in-button"
              onClick={() => navigate('/login')}
              className="bg-gradient-to-r from-violet-600 to-blue-500 text-white font-semibold rounded-lg hover:from-violet-500 hover:to-blue-400 shadow-lg shadow-violet-500/25"
            >
              Sign In
            </Button>
            <Button
              data-testid="dashboard-try-worksheet"
              onClick={() => navigate('/worksheet')}
              variant="secondary"
              className="bg-[#1A1A22] border border-white/10 text-white hover:bg-[#252530]"
            >
              Try Worksheet Generator
            </Button>
          </div>
        </div>
      ) : loading ? (
        <div className="flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 animate-spin text-violet-400" />
        </div>
      ) : generations.length === 0 ? (
        <div className="bg-[#111115] border border-white/5 rounded-2xl p-12 text-center">
          <Sparkles className="w-12 h-12 text-violet-400 mx-auto mb-4" strokeWidth={1.5} />
          <h3 className="text-xl font-semibold text-white mb-2 font-['Outfit']">No generations yet</h3>
          <p className="text-slate-400 mb-6 font-['Manrope']">Start creating educational content with our AI generators.</p>
          <div className="flex flex-wrap gap-3 justify-center">
            <Button
              data-testid="empty-try-worksheet"
              onClick={() => navigate('/worksheet')}
              className="bg-gradient-to-r from-violet-600 to-blue-500 text-white font-semibold rounded-lg"
            >
              <FileText className="w-4 h-4 mr-2" /> Create Worksheet
            </Button>
            <Button
              data-testid="empty-try-quiz"
              onClick={() => navigate('/quiz')}
              variant="secondary"
              className="bg-[#1A1A22] border border-white/10 text-white hover:bg-[#252530]"
            >
              <ClipboardList className="w-4 h-4 mr-2" /> Create Quiz
            </Button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {generations.map((gen, idx) => {
            const cfg = typeConfig[gen.gen_type] || typeConfig.worksheet;
            const Icon = cfg.icon;
            return (
              <div
                key={gen.id}
                className={`bg-[#111115] border border-white/5 rounded-2xl p-6 hover:border-violet-500/30 hover:shadow-[0_8px_30px_rgba(124,58,237,0.1)] transition-all duration-300 animate-fade-in-up stagger-${(idx % 4) + 1}`}
                style={{ opacity: 0 }}
              >
                <div className="flex items-start justify-between mb-4">
                  <div className={`w-10 h-10 rounded-lg ${cfg.bg} flex items-center justify-center`}>
                    <Icon className={`w-5 h-5 ${cfg.color}`} strokeWidth={1.5} />
                  </div>
                  <span className="text-xs text-slate-500 font-['Manrope']">
                    {gen.created_at ? new Date(gen.created_at).toLocaleDateString() : ''}
                  </span>
                </div>
                <h3 className="text-white font-semibold mb-1 font-['Outfit'] truncate">{gen.topic}</h3>
                <p className="text-slate-400 text-sm mb-4 font-['Manrope']">
                  {gen.subject} &middot; {gen.grade_level} &middot; {cfg.label}
                </p>
                <div className="flex items-center gap-2">
                  <Button
                    data-testid={`view-gen-${gen.id}`}
                    onClick={() => setSelectedGen(gen)}
                    size="sm"
                    variant="ghost"
                    className="text-violet-400 hover:text-violet-300 hover:bg-violet-500/10 gap-1"
                  >
                    <Eye className="w-3.5 h-3.5" /> View
                  </Button>
                  <Button
                    data-testid={`delete-gen-${gen.id}`}
                    onClick={() => handleDelete(gen.id)}
                    disabled={deleting === gen.id}
                    size="sm"
                    variant="ghost"
                    className="text-slate-500 hover:text-red-400 hover:bg-red-500/10"
                  >
                    {deleting === gen.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Quick access cards */}
      {user && generations.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-white mb-4 font-['Outfit']">Quick Create</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {[
              { path: '/worksheet', label: 'New Worksheet', icon: FileText, color: 'violet' },
              { path: '/quiz', label: 'New Quiz', icon: ClipboardList, color: 'blue' },
              { path: '/lesson', label: 'New Lesson', icon: BookOpen, color: 'emerald' },
            ].map((item) => (
              <button
                key={item.path}
                data-testid={`quick-${item.label.toLowerCase().replace(/\s+/g, '-')}`}
                onClick={() => navigate(item.path)}
                className="bg-[#111115] border border-white/5 rounded-xl p-5 text-left hover:border-violet-500/30 transition-all duration-300 group"
              >
                <item.icon className={`w-5 h-5 text-${item.color}-400 mb-3`} strokeWidth={1.5} />
                <p className="text-white font-medium font-['Manrope'] text-sm group-hover:text-violet-300 transition-colors flex items-center gap-2">
                  {item.label} <ChevronRight className="w-3.5 h-3.5 opacity-0 group-hover:opacity-100 transition-opacity" />
                </p>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
