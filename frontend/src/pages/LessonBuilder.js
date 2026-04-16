import React, { useState } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { toast } from 'sonner';
import GeneratorForm from '@/components/GeneratorForm';
import OutputDisplay from '@/components/OutputDisplay';
import { BookOpen } from 'lucide-react';

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function LessonBuilder({ onGenerate }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(false);
  const [lastParams, setLastParams] = useState(null);

  const handleSubmit = async (params) => {
    setLoading(true);
    setContent('');
    try {
      const { data } = await axios.post(`${API}/generate`, params, { withCredentials: true });
      setContent(data.content);
      setLastParams(params);
      if (onGenerate) onGenerate();
      if (user) {
        toast.success('Lesson summary generated and saved!');
      } else {
        toast.success('Lesson summary generated!');
      }
    } catch (e) {
      const detail = e.response?.data?.detail;
      if (e.response?.status === 403) {
        toast.error('Guest limit reached. Please sign in.');
        navigate('/login');
      } else {
        toast.error(typeof detail === 'string' ? detail : 'Generation failed');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div data-testid="lesson-builder-page" className="max-w-4xl mx-auto space-y-8">
      <div className="flex items-center gap-3">
        <div className="w-12 h-12 rounded-xl bg-emerald-500/10 flex items-center justify-center">
          <BookOpen className="w-6 h-6 text-emerald-400" strokeWidth={1.5} />
        </div>
        <div>
          <h1 className="text-3xl sm:text-4xl font-bold text-white tracking-tight font-['Outfit']">Lesson Builder</h1>
          <p className="text-slate-400 mt-1 font-['Manrope']">Generate lesson summaries with key points and real-world examples</p>
        </div>
      </div>

      <div className="bg-[#111115] border border-white/5 rounded-2xl p-6 md:p-8">
        <GeneratorForm onSubmit={handleSubmit} loading={loading} genType="lesson" showQuestions={true} />
      </div>

      {content && (
        <OutputDisplay
          content={content}
          title={lastParams ? `${lastParams.subject}_${lastParams.topic}_Lesson` : 'Lesson'}
          genType="lesson"
        />
      )}
    </div>
  );
}
