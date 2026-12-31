import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthModal } from './components/common/AuthModal';
import { AuthProvider } from './context/AuthContext';
import { AdminPage } from './pages/AdminPage';
import { AuthPage } from './pages/AuthPage';
import { NewAnalysisPage } from './pages/NewAnalysisPage';
import { SharePage } from './pages/SharePage';
import { WorkspacePage } from './pages/WorkspacePage';

export const App: React.FC = () => (
  <BrowserRouter>
    <AuthProvider>
      <Routes>
        <Route path="/" element={<WorkspacePage />} />
        <Route path="/projects/:projectId" element={<WorkspacePage />} />
        <Route path="/new" element={<NewAnalysisPage />} />
        <Route path="/share/:token" element={<SharePage />} />
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <AuthModal />
    </AuthProvider>
  </BrowserRouter>
);

export default App;
