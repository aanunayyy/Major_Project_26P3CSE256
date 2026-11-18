import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import Navbar from '../components/Navbar';
import Footer from '../components/Footer';
import VoiceAssistantModal from '../components/VoiceAssistantModal';

export default function MainLayout() {
  const [isVoiceModalOpen, setIsVoiceModalOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 antialiased selection:bg-emerald-100 selection:text-emerald-900">
      <Navbar onOpenVoice={() => setIsVoiceModalOpen(true)} />

      {/* Main Content Area - padded at bottom on mobile to accommodate bottom nav */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 pb-24 xl:pb-10">
        <Outlet context={{ openVoiceModal: () => setIsVoiceModalOpen(true) }} />
      </main>

      <Footer />

      <VoiceAssistantModal
        isOpen={isVoiceModalOpen}
        onClose={() => setIsVoiceModalOpen(false)}
      />
    </div>
  );
}