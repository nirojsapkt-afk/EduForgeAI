import React from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Slider } from '@/components/ui/slider';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Loader2 } from 'lucide-react';

const gradeOptions = [
  'Kindergarten', '1st Grade', '2nd Grade', '3rd Grade', '4th Grade', '5th Grade',
  '6th Grade', '7th Grade', '8th Grade', '9th Grade', '10th Grade', '11th Grade',
  '12th Grade', 'College', 'Graduate',
];

const difficultyOptions = [
  { value: 'easy', label: 'Easy' },
  { value: 'medium', label: 'Medium' },
  { value: 'hard', label: 'Hard' },
];

export default function GeneratorForm({ onSubmit, loading, genType, showQuestions = true }) {
  const [subject, setSubject] = React.useState('');
  const [gradeLevel, setGradeLevel] = React.useState('');
  const [topic, setTopic] = React.useState('');
  const [difficulty, setDifficulty] = React.useState('medium');
  const [numQuestions, setNumQuestions] = React.useState(10);

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit({ subject, grade_level: gradeLevel, topic, difficulty, num_questions: numQuestions, gen_type: genType });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="space-y-2">
          <Label className="text-slate-300 font-['Manrope'] text-sm font-semibold tracking-wider uppercase">Subject</Label>
          <Input
            data-testid="input-subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="e.g., Mathematics, Science, English"
            required
            className="bg-[#111115] border-white/10 text-white placeholder:text-slate-500 focus:border-violet-500 focus:ring-1 focus:ring-violet-500 h-11"
          />
        </div>

        <div className="space-y-2" data-testid="select-grade-level">
          <Label className="text-slate-300 font-['Manrope'] text-sm font-semibold tracking-wider uppercase">Grade Level</Label>
          <Select value={gradeLevel} onValueChange={setGradeLevel}>
            <SelectTrigger className="bg-[#111115] border-white/10 text-white h-11 focus:ring-violet-500">
              <SelectValue placeholder="Select grade level" />
            </SelectTrigger>
            <SelectContent className="bg-[#1A1A22] border-white/10 z-[100]">
              {gradeOptions.map((grade) => (
                <SelectItem key={grade} value={grade} className="text-slate-300 focus:bg-white/5 focus:text-white cursor-pointer">
                  {grade}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="space-y-2">
        <Label className="text-slate-300 font-['Manrope'] text-sm font-semibold tracking-wider uppercase">Topic</Label>
        <Input
          data-testid="input-topic"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          placeholder="e.g., Fractions, Photosynthesis, Shakespeare"
          required
          className="bg-[#111115] border-white/10 text-white placeholder:text-slate-500 focus:border-violet-500 focus:ring-1 focus:ring-violet-500 h-11"
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="space-y-2" data-testid="select-difficulty">
          <Label className="text-slate-300 font-['Manrope'] text-sm font-semibold tracking-wider uppercase">Difficulty</Label>
          <Select value={difficulty} onValueChange={setDifficulty}>
            <SelectTrigger className="bg-[#111115] border-white/10 text-white h-11 focus:ring-violet-500">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="bg-[#1A1A22] border-white/10 z-[100]">
              {difficultyOptions.map((opt) => (
                <SelectItem key={opt.value} value={opt.value} className="text-slate-300 focus:bg-white/5 focus:text-white cursor-pointer">
                  {opt.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {showQuestions && (
          <div className="space-y-3">
            <Label className="text-slate-300 font-['Manrope'] text-sm font-semibold tracking-wider uppercase">
              Questions: <span className="text-violet-400">{numQuestions}</span>
            </Label>
            <Slider
              data-testid="slider-num-questions"
              value={[numQuestions]}
              onValueChange={(val) => setNumQuestions(val[0])}
              min={5}
              max={30}
              step={1}
              className="mt-2"
            />
            <div className="flex justify-between text-xs text-slate-500 font-['Manrope']">
              <span>5</span>
              <span>30</span>
            </div>
          </div>
        )}
      </div>

      <Button
        data-testid="generate-button"
        type="submit"
        disabled={loading || !subject || !gradeLevel || !topic}
        className="w-full md:w-auto h-11 px-8 bg-gradient-to-r from-violet-600 to-blue-500 text-white font-semibold tracking-wide rounded-lg hover:from-violet-500 hover:to-blue-400 transition-all duration-300 shadow-lg shadow-violet-500/25 disabled:opacity-50"
      >
        {loading ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin mr-2" />
            Generating...
          </>
        ) : (
          'Generate'
        )}
      </Button>
    </form>
  );
}
