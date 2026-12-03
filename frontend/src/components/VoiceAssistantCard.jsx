import React, { useState, useEffect, useRef } from 'react';
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Send,
  RotateCcw,
  Sparkles,
  Bot,
  User,
  AlertCircle,
  Store,
  Calendar,
  Loader2,
  Search,
  RefreshCw,
  HelpCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import { useLocation } from '../context/LocationContext';

export default function VoiceAssistantCard({ isModal = false, onClose = null }) {
  const { t, language, formatDate, formatCurrency } = useLanguage();
  const { location } = useLocation();

  const [sessionId, setSessionId] = useState(() => `sess_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`);
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [isListening, setIsListening] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [micError, setMicError] = useState(null);
  const [interimTranscript, setInterimTranscript] = useState('');
  const [suggestionSetIndex, setSuggestionSetIndex] = useState(0);

  const recognitionRef = useRef(null);
  const synthRef = useRef(null);

  // Check Web Speech API support
  const speechRecognitionSupported = typeof window !== 'undefined' &&
    ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window);
  const speechSynthesisSupported = typeof window !== 'undefined' && ('speechSynthesis' in window);

  // Initialize SpeechSynthesis reference
  useEffect(() => {
    if (speechSynthesisSupported) {
      synthRef.current = window.speechSynthesis;
    }
    return () => {
      if (synthRef.current) {
        synthRef.current.cancel();
      }
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
    };
  }, [speechSynthesisSupported]);

  // Handle Speech Synthesis Speak
  const speakText = (text, lang = 'hi') => {
    if (!speechSynthesisSupported || !synthRef.current) return;

    synthRef.current.cancel();
    setIsSpeaking(true);

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === 'hi' ? 'hi-IN' : 'en-IN';
    utterance.rate = 0.95;

    const voices = synthRef.current.getVoices();
    if (voices.length > 0) {
      const preferred = voices.find((v) =>
        lang === 'hi'
          ? v.lang.startsWith('hi') || v.name.toLowerCase().includes('hindi')
          : (v.lang.startsWith('en-IN') || v.lang.startsWith('en-GB') || v.lang.startsWith('en'))
      );
      if (preferred) utterance.voice = preferred;
    }

    utterance.onend = () => setIsSpeaking(false);
    utterance.onerror = () => setIsSpeaking(false);

    synthRef.current.speak(utterance);
  };

  const stopSpeaking = () => {
    if (synthRef.current) {
      synthRef.current.cancel();
      setIsSpeaking(false);
    }
  };

  // Stop active listening & clear stale recognition error if UI language changes
  useEffect(() => {
    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
    }
  }, [language]);

  const resolveMicErrorText = (errObj) => {
    if (!errObj) return null;
    if (errObj.type === 'notSupported') return t.voice.micNotSupported;
    if (errObj.type === 'permission') return t.voice.micPermissionDenied;
    if (errObj.type === 'noSpeech') return t.voice.noSpeechDetected;
    if (errObj.type === 'generic') {
      return errObj.detail
        ? `${t.voice.voiceInputError} (${errObj.detail})`
        : t.voice.voiceInputError;
    }
    return errObj;
  };
  const micErrorText = resolveMicErrorText(micError);

  // Toggle Microphone Listening
  const toggleListening = () => {
    if (!speechRecognitionSupported) {
      setMicError({ type: 'notSupported' });
      return;
    }

    if (isListening) {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setIsListening(false);
      return;
    }

    setMicError(null);
    stopSpeaking();

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognitionRef.current = recognition;

    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = language === 'hi' ? 'hi-IN' : 'en-IN';

    recognition.onstart = () => {
      setIsListening(true);
      setInterimTranscript('');
    };

    recognition.onresult = (event) => {
      let interim = '';
      let final = '';

      for (let i = event.resultIndex; i < event.results.length; ++i) {
        if (event.results[i].isFinal) {
          final += event.results[i][0].transcript;
        } else {
          interim += event.results[i][0].transcript;
        }
      }

      if (final) {
        setInterimTranscript('');
        handleSendMessage(final);
      } else {
        setInterimTranscript(interim);
      }
    };

    recognition.onerror = (event) => {
      setIsListening(false);
      setInterimTranscript('');
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        setMicError({ type: 'permission' });
      } else if (event.error === 'no-speech') {
        setMicError({ type: 'noSpeech' });
      } else {
        setMicError({ type: 'generic', detail: event.error });
      }
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    try {
      recognition.start();
    } catch (err) {
      console.warn('Speech recognition start failed:', err);
      setIsListening(false);
    }
  };

  // Send Query to Backend Assistant API
  const handleSendMessage = async (textToSend) => {
    const queryText = (textToSend || inputValue).trim();
    if (!queryText) return;

    setInputValue('');
    setMicError(null);
    stopSpeaking();

    const userMsg = {
      id: `usr_${Date.now()}`,
      sender: 'user',
      text: queryText,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsProcessing(true);

    try {
      const response = await api.queryAssistant({
        question: queryText,
        language_hint: language,
        session_id: sessionId,
        context: location ? { location } : {},
      });

      const assistantMsg = {
        id: `ast_${Date.now()}`,
        sender: 'assistant',
        text: response.answer,
        data: response.data || {},
        intent: response.intent,
        responseLanguage: response.response_language || language,
        clarificationNeeded: response.clarification_needed,
        timestamp: new Date(),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      speakText(response.answer, response.response_language || language);
    } catch (err) {
      console.error('Assistant API query error:', err);
      const errorMsg = {
        id: `err_${Date.now()}`,
        sender: 'assistant',
        text: t.voice.queryError,
        isError: true,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleClearSession = () => {
    stopSpeaking();
    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
    }
    setSessionId(`sess_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`);
    setMessages([]);
    setInputValue('');
    setMicError(null);
    setInterimTranscript('');
  };

  // Dynamic suggested question pools based on language
  const suggestionsPoolEn = [
    [
      'What is the price of Wheat today?',
      'Which crop is offering the best market return?',
      'Which mandi has the best price for my selected crop?',
      'Have prices changed recently?',
    ],
    [
      'What is the price of Mustard in Jaipur?',
      'Where should I sell 20 quintals of Wheat for best return?',
      'Which mandi has the highest Tomato price?',
      'What is the modal rate of Potato in Agra?',
    ],
    [
      'What is the price of Gram in Indore?',
      'Are Onion prices rising or falling in Lasalgaon?',
      'What is the price of Paddy in Karnal?',
      'Which market offers highest profit for Maize?',
    ],
  ];

  const suggestionsPoolHi = [
    [
      'आज गेहूँ का भाव क्या है?',
      'किस फसल का मंडी भाव सबसे अच्छा है?',
      'मेरी फसल के लिए सबसे अच्छी मंडी कौन-सी है?',
      'हाल में फसल के भाव में क्या बदलाव आया है?',
    ],
    [
      'जयपुर में सरसों का क्या भाव है?',
      '20 क्विंटल गेहूँ कहाँ बेचने पर ज़्यादा कमाई होगी?',
      'टमाटर का सबसे ऊंचा भाव किस मंडी में है?',
      'आगरा मंडी में आलू का मोडल भाव क्या है?',
    ],
    [
      'इंदौर में चना का ताजा भाव क्या है?',
      'लासलगांव में प्याज के भाव बढ़ रहे हैं या घट रहे हैं?',
      'करनाल में धान का क्या भाव है?',
      'मक्का बेचने के लिए सबसे अच्छी मंडी कौन-सी है?',
    ],
  ];

  const currentPool = language === 'hi' ? suggestionsPoolHi : suggestionsPoolEn;
  const activeSuggestions = currentPool[suggestionSetIndex % currentPool.length];

  const handleRotateSuggestions = () => {
    setSuggestionSetIndex((prev) => (prev + 1) % currentPool.length);
  };

  const latestAssistantMessage = [...messages].reverse().find((m) => m.sender === 'assistant');
  const latestUserMessage = [...messages].reverse().find((m) => m.sender === 'user');

  return (
    <div className="bg-white border border-slate-200/90 rounded-3xl shadow-xs p-4 sm:p-5 transition space-y-3">
      {/* 1. Header Bar: Assistant Title & Action Controls */}
      <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-slate-100">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-xl bg-emerald-800 text-white flex items-center justify-center shadow-xs shrink-0">
            <Bot className="w-4 h-4 text-emerald-300" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-sm sm:text-base font-black text-slate-900 tracking-tight truncate">
                {t.voice.modalTitle}
              </h2>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 border border-emerald-200 text-emerald-800 shrink-0">
                <Sparkles className="w-3 h-3 text-emerald-600" />
                {t.voice.groundedBadge}
              </span>
            </div>
            <p className="text-[11px] text-slate-500 truncate hidden sm:block">
              {t.voice.subtitle}
            </p>
          </div>
        </div>

        {/* Right Quick Controls */}
        <div className="flex items-center gap-1.5 shrink-0">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleClearSession}
              className="flex items-center gap-1 px-2.5 py-1 text-xs font-semibold text-slate-500 hover:text-slate-800 hover:bg-slate-100 rounded-xl transition min-h-[32px]"
              title={t.voice.clearConversation}
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span className="hidden md:inline">{t.voice.clearConversation}</span>
            </button>
          )}

          {isSpeaking && (
            <button
              type="button"
              onClick={stopSpeaking}
              className="flex items-center gap-1 px-2.5 py-1 text-xs font-bold bg-red-50 text-red-700 border border-red-200 rounded-xl hover:bg-red-100 transition animate-pulse min-h-[32px]"
              title={t.voice.stopSpeech}
            >
              <VolumeX className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">{t.voice.stopSpeech}</span>
            </button>
          )}

          {isModal && onClose && (
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-xl transition min-w-[32px] min-h-[32px] flex items-center justify-center font-bold"
              aria-label={t.voice.closeBtn || 'Close'}
            >
              ✕
            </button>
          )}
        </div>
      </div>

      {/* 2. Compact Horizontal Search Bar (Google AI Style) */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSendMessage();
        }}
        className="relative"
      >
        <div
          className={`flex items-center gap-2 bg-slate-50/90 hover:bg-slate-50 border rounded-2xl px-3 py-1.5 transition shadow-2xs ${
            isListening
              ? 'border-red-400 ring-2 ring-red-300/40 bg-red-50/20'
              : 'border-slate-300 focus-within:border-emerald-700 focus-within:ring-2 focus-within:ring-emerald-700/20'
          }`}
        >
          <Search className="w-4 h-4 text-slate-400 shrink-0 ml-1" />

          <input
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={t.voice.inputPlaceholder}
            disabled={isProcessing}
            className="flex-1 bg-transparent text-xs sm:text-sm text-slate-900 placeholder-slate-400 focus:outline-none min-h-[38px] px-1"
          />

          {/* Microphone Voice Button */}
          <button
            type="button"
            onClick={toggleListening}
            disabled={isProcessing}
            className={`p-2 rounded-xl transition flex items-center justify-center shrink-0 min-h-[36px] min-w-[36px] ${
              isListening
                ? 'bg-red-600 text-white animate-pulse shadow-md ring-2 ring-red-400'
                : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200/80 shadow-2xs'
            }`}
            title={isListening ? t.voice.stopListening : t.voice.speakBtn}
            aria-label={isListening ? t.voice.stopListening : t.voice.speakBtn}
          >
            {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>

          {/* Send / Query Submit Button */}
          <button
            type="submit"
            disabled={isProcessing || !inputValue.trim()}
            className="p-2 rounded-xl bg-emerald-800 hover:bg-emerald-900 disabled:opacity-40 text-white transition flex items-center justify-center shrink-0 min-h-[36px] min-w-[36px] shadow-xs"
            title={t.voice.askButton}
            aria-label={t.voice.askButton}
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </form>

      {/* 3. Live Listening Audio Feedback Banner */}
      {isListening && (
        <div className="flex items-center gap-2.5 p-3 rounded-2xl bg-red-50/80 border border-red-200 text-red-950 text-xs font-semibold animate-pulse">
          <div className="w-2.5 h-2.5 rounded-full bg-red-600 animate-ping" />
          <span>{t.voice.listening}</span>
          {interimTranscript && (
            <span className="italic text-slate-700 font-normal ml-1 truncate">
              "{interimTranscript}"
            </span>
          )}
        </div>
      )}

      {/* 4. Processing / Loading State */}
      {isProcessing && (
        <div className="flex items-center gap-2.5 p-3 rounded-2xl bg-emerald-50/70 border border-emerald-200 text-emerald-950 text-xs font-medium animate-pulse">
          <Loader2 className="w-4 h-4 animate-spin text-emerald-800 shrink-0" />
          <span>{t.voice.processing}</span>
        </div>
      )}

      {/* 5. Error Message Banner */}
      {micErrorText && (
        <div className="flex items-center justify-between gap-2 p-3 rounded-2xl bg-red-50 border border-red-200 text-red-900 text-xs">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
            <span>{micErrorText}</span>
          </div>
          <button
            type="button"
            onClick={() => setMicError(null)}
            className="text-red-500 hover:text-red-800 font-bold px-1"
          >
            ✕
          </button>
        </div>
      )}

      {/* 6. Dynamic Suggested Questions Row */}
      <div className="pt-1 flex flex-wrap items-center gap-1.5 text-xs">
        <div className="flex items-center gap-1 text-slate-500 font-bold shrink-0 mr-1">
          <HelpCircle className="w-3 h-3 text-emerald-700" />
          <span>{t.voice.suggestedHeading}</span>
        </div>

        {activeSuggestions.map((suggestion, idx) => (
          <button
            key={idx}
            type="button"
            onClick={() => handleSendMessage(suggestion)}
            disabled={isProcessing}
            className="px-2.5 py-1 rounded-xl bg-slate-100 hover:bg-emerald-50 hover:text-emerald-900 hover:border-emerald-300 border border-slate-200/80 text-slate-700 text-[11px] sm:text-xs font-medium transition shadow-2xs text-left"
          >
            {suggestion}
          </button>
        ))}

        <button
          type="button"
          onClick={handleRotateSuggestions}
          className="p-1 text-slate-400 hover:text-emerald-800 rounded-lg transition"
          title={language === 'hi' ? 'अन्य सुझाव देखें' : 'More suggestions'}
          aria-label="Rotate suggestions"
        >
          <RefreshCw className="w-3 h-3" />
        </button>
      </div>

      {/* 7. Latest Assistant Response Presentation Card */}
      {latestAssistantMessage && (
        <div className="pt-2 animate-fadeIn">
          <div
            className={`p-4 rounded-2xl border space-y-2.5 ${
              latestAssistantMessage.isError
                ? 'bg-red-50/80 border-red-200 text-red-900'
                : 'bg-emerald-50/50 border-emerald-200/90 text-slate-900'
            }`}
          >
            {/* User Prompt Echo */}
            {latestUserMessage && (
              <div className="flex items-center gap-1.5 text-[11px] font-bold text-slate-500 pb-1.5 border-b border-slate-200/60">
                <User className="w-3 h-3 text-slate-400" />
                <span className="text-slate-400">{t.voice.youSaid}</span>
                <span className="text-slate-800">{latestUserMessage.text}</span>
              </div>
            )}

            {/* Answer Text & Audio Replay Button */}
            <div className="flex items-start justify-between gap-3">
              <p className="text-xs sm:text-sm font-medium text-slate-800 leading-relaxed">
                {latestAssistantMessage.text}
              </p>

              {!latestAssistantMessage.isError && (
                <button
                  type="button"
                  onClick={() =>
                    speakText(
                      latestAssistantMessage.text,
                      latestAssistantMessage.responseLanguage || language
                    )
                  }
                  className="p-1.5 text-emerald-800 hover:text-emerald-950 hover:bg-emerald-100 rounded-xl transition shrink-0 min-h-[32px] min-w-[32px] flex items-center justify-center border border-emerald-200"
                  title={t.voice.replaySpeech}
                  aria-label={t.voice.replaySpeech}
                >
                  <Volume2 className="w-4 h-4 text-emerald-700" />
                </button>
              )}
            </div>

            {/* Grounded Agmarknet Data Chips */}
            {latestAssistantMessage.data && Object.keys(latestAssistantMessage.data).length > 0 && (
              <div className="pt-1.5 flex flex-wrap gap-1.5 text-[11px]">
                {latestAssistantMessage.data.crop && (
                  <span className="px-2 py-0.5 bg-white text-emerald-900 border border-emerald-200 rounded-lg font-bold">
                    {t.voice.cropLabel} {latestAssistantMessage.data.crop}
                  </span>
                )}
                {(latestAssistantMessage.data.market || latestAssistantMessage.data.best_market) && (
                  <span className="px-2 py-0.5 bg-white text-slate-700 border border-slate-200 rounded-lg font-semibold flex items-center gap-1">
                    <Store className="w-3 h-3 text-slate-400" />
                    {latestAssistantMessage.data.market || latestAssistantMessage.data.best_market}
                  </span>
                )}
                {(latestAssistantMessage.data.modal_price || latestAssistantMessage.data.predicted_price) && (
                  <span className="px-2 py-0.5 bg-amber-50 text-amber-950 border border-amber-200 rounded-lg font-black">
                    {formatCurrency(latestAssistantMessage.data.modal_price || latestAssistantMessage.data.predicted_price)} / {t.common.quintal}
                  </span>
                )}
                {(latestAssistantMessage.data.iso_date ||
                  latestAssistantMessage.data.observation_date ||
                  latestAssistantMessage.data.date ||
                  latestAssistantMessage.data.target_date) && (
                  <span className="px-2 py-0.5 bg-white text-slate-600 border border-slate-200 rounded-lg flex items-center gap-1">
                    <Calendar className="w-3 h-3 text-slate-400" />
                    {latestAssistantMessage.data.iso_date || latestAssistantMessage.data.observation_date
                      ? formatDate(latestAssistantMessage.data.iso_date || latestAssistantMessage.data.observation_date, language)
                      : (latestAssistantMessage.data.date || latestAssistantMessage.data.target_date)}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
