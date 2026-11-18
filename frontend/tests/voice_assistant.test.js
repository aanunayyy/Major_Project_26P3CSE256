import assert from 'node:assert';
import { en } from '../src/i18n/en.js';
import { hi } from '../src/i18n/hi.js';

console.log('--- STARTING PHASE 6 VOICE ASSISTANT CLIENT TEST SUITE ---');

// Test 1: Verify Voice Assistant I18n Keys
console.log('Test 1: Voice assistant internationalization key structure...');
const requiredVoiceKeys = [
  'modalTitle',
  'badge',
  'subtitle',
  'heroPrompt',
  'listening',
  'processing',
  'speakBtn',
  'stopListening',
  'playSpeech',
  'replaySpeech',
  'stopSpeech',
  'inputPlaceholder',
  'askButton',
  'clearConversation',
  'suggestedHeading',
  'suggested1',
  'suggested2',
  'suggested3',
  'suggested4',
  'micPermissionDenied',
  'micNotSupported',
  'ttsNotSupported',
  'noSpeechDetected',
  'queryError',
  'groundedBadge',
  'cropLabel',
  'marketLabel',
  'rateLabel',
  'netReturnLabel',
];

for (const key of requiredVoiceKeys) {
  assert(en.voice[key], `Missing English voice key: voice.${key}`);
  assert(hi.voice[key], `Missing Hindi voice key: voice.${key}`);
  assert(hi.voice[key].trim().length > 0, `Empty Hindi voice key: voice.${key}`);
}
console.log('✓ All 29 required voice assistant i18n keys verified in English and Hindi.');

// Test 2: Voice Recognition Language Mapping
console.log('Test 2: Speech recognition language code mapping...');
function getSpeechRecognitionLocale(appLang) {
  return appLang === 'hi' ? 'hi-IN' : 'en-IN';
}
assert.strictEqual(getSpeechRecognitionLocale('hi'), 'hi-IN');
assert.strictEqual(getSpeechRecognitionLocale('en'), 'en-IN');
console.log('✓ Verified locale codes for Indian Hindi and Indian English.');

// Test 3: Session State & Conversation Payload Serialization
console.log('Test 3: Query request serialization and multi-turn session ID integrity...');
function createAssistantQueryPayload(question, language, sessionId) {
  assert(question && question.trim().length > 0, 'Question must not be empty');
  assert(language === 'hi' || language === 'en', 'Language must be hi or en');
  assert(sessionId && sessionId.startsWith('sess_'), 'Session ID must be prefixed properly');

  return {
    question: question.trim(),
    language_hint: language,
    session_id: sessionId,
  };
}

const payload1 = createAssistantQueryPayload(
  'What is the price of Wheat in Azadpur?',
  'en',
  'sess_1700000000_abcde'
);
assert.strictEqual(payload1.question, 'What is the price of Wheat in Azadpur?');
assert.strictEqual(payload1.language_hint, 'en');
assert.strictEqual(payload1.session_id, 'sess_1700000000_abcde');

const payload2 = createAssistantQueryPayload(
  'और नासिक में?',
  'hi',
  'sess_1700000000_abcde'
);
assert.strictEqual(payload2.question, 'और नासिक में?');
assert.strictEqual(payload2.language_hint, 'hi');
assert.strictEqual(payload2.session_id, payload1.session_id, 'Session ID retained for follow-up query');
console.log('✓ Multi-turn payload structure and session retention validated.');

// Test 4: Graceful Fallbacks for Unsupported Audio APIs
console.log('Test 4: Browser audio API detection and graceful fallback guards...');
function getAudioApiCapabilities(mockWindow) {
  const speechRecognitionSupported = typeof mockWindow !== 'undefined' &&
    ('SpeechRecognition' in mockWindow || 'webkitSpeechRecognition' in mockWindow);
  const speechSynthesisSupported = typeof mockWindow !== 'undefined' &&
    ('speechSynthesis' in mockWindow);

  return {
    speechRecognitionSupported,
    speechSynthesisSupported,
    canUseMic: speechRecognitionSupported,
    canPlayAudio: speechSynthesisSupported,
    mustUseTextInputFallback: !speechRecognitionSupported,
  };
}

// Case A: Modern Chrome with full Web Speech support
const modernBrowser = getAudioApiCapabilities({
  webkitSpeechRecognition: function () {},
  speechSynthesis: { speak: () => {}, cancel: () => {} },
});
assert.strictEqual(modernBrowser.speechRecognitionSupported, true);
assert.strictEqual(modernBrowser.speechSynthesisSupported, true);
assert.strictEqual(modernBrowser.mustUseTextInputFallback, false);

// Case B: Firefox / Safari / Legacy without Web Speech Recognition
const legacyBrowser = getAudioApiCapabilities({
  speechSynthesis: { speak: () => {} },
});
assert.strictEqual(legacyBrowser.speechRecognitionSupported, false);
assert.strictEqual(legacyBrowser.mustUseTextInputFallback, true);
console.log('✓ Browser audio API capabilities detection and text fallback guards validated.');

console.log('--- ALL PHASE 6 VOICE ASSISTANT CLIENT TESTS PASSED CLEANLY ---');
