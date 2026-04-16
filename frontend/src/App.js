import React, { useState, useEffect, useCallback } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider, useAuth } from "@/contexts/AuthContext";
import { Toaster } from "sonner";
import axios from "axios";
import Layout from "@/components/Layout";
import DashboardPage from "@/pages/DashboardPage";
import WorksheetGenerator from "@/pages/WorksheetGenerator";
import QuizGenerator from "@/pages/QuizGenerator";
import LessonBuilder from "@/pages/LessonBuilder";
import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

function AppContent() {
  const { user, loading } = useAuth();
  const [guestRemaining, setGuestRemaining] = useState(3);

  const fetchGuestRemaining = useCallback(async () => {
    if (user) return;
    try {
      const { data } = await axios.get(`${API}/guest/remaining`, { withCredentials: true });
      setGuestRemaining(data.remaining);
    } catch {}
  }, [user]);

  useEffect(() => {
    if (!loading && !user) fetchGuestRemaining();
  }, [loading, user, fetchGuestRemaining]);

  const handleGenerate = () => {
    if (!user) {
      setGuestRemaining((prev) => Math.max(0, prev - 1));
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#09090B] flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-violet-500 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route
        path="/"
        element={
          <Layout guestRemaining={guestRemaining}>
            <DashboardPage />
          </Layout>
        }
      />
      <Route
        path="/worksheet"
        element={
          <Layout guestRemaining={guestRemaining}>
            <WorksheetGenerator onGenerate={handleGenerate} />
          </Layout>
        }
      />
      <Route
        path="/quiz"
        element={
          <Layout guestRemaining={guestRemaining}>
            <QuizGenerator onGenerate={handleGenerate} />
          </Layout>
        }
      />
      <Route
        path="/lesson"
        element={
          <Layout guestRemaining={guestRemaining}>
            <LessonBuilder onGenerate={handleGenerate} />
          </Layout>
        }
      />
    </Routes>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppContent />
        <Toaster
          theme="dark"
          position="top-right"
          toastOptions={{
            style: {
              background: '#1A1A22',
              border: '1px solid rgba(255,255,255,0.05)',
              color: '#e2e8f0',
            },
          }}
        />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
