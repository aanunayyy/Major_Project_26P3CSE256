import React from 'react';
import VoiceAssistantCard from './VoiceAssistantCard';

export default function VoiceAssistantModal({ isOpen, onClose }) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-slate-900/60 backdrop-blur-xs animate-fadeIn">
      <div className="w-full max-w-2xl relative">
        <VoiceAssistantCard isModal={true} onClose={onClose} />
      </div>
    </div>
  );
}
