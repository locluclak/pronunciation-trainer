// ============================================================
// AI Pronunciation Trainer — callbacks.js
// ============================================================

// ===== STATE =====
const APP = {
    language: 'en',
    currentText: '',
    currentIpa: '',
    isRecording: false,
    activeTab: 'sentence',
    difficulty: 1,
    scoreMultiplier: 1,
    totalScore: 0,
    totalSessions: 0,
    serverReady: false,
    mediaRecorder: null,
    audioChunks: [],
    audioRecorded: null,
    audioBlob: null,
    stream: null,
    lastResult: null,
    // Word mode
    wordMode: false,
    // Playback
    isNativeForPlayback: true,
    startTime: '',
    endTime: '',
    realTranscriptsIpa: [],
    matchedTranscriptsIpa: [],
    wordCategories: [],
    // TTS
    synth: window.speechSynthesis,
    voice: null,
};

const API_KEY = 'rll5QsTiv83nti99BW6uCmvs9BDVxSB39SVFceYb';
const API_BASE = '';

// ===== AUDIO CONTEXT (for sound effects) =====
const ctx = new (window.AudioContext || window.webkitAudioContext)();
let soundGood = null, soundOkay = null, soundBad = null;
async function cacheSounds() {
    const load = async (url) => {
        const res = await fetch(url);
        const buf = await res.arrayBuffer();
        return ctx.decodeAudioData(buf);
    };
    soundGood = await load('/static/ASR_good.wav').catch(() => null);
    soundOkay = await load('/static/ASR_okay.wav').catch(() => null);
    soundBad = await load('/static/ASR_bad.wav').catch(() => null);
}

// ===== INITIALIZATION =====
document.addEventListener('DOMContentLoaded', () => {
    lucide.createIcons();
    initRecording();
    initTTS();
    loadWordLists();
    renderHistory();
    cacheSounds();
    warmUpServer();
});

// ===== TAB MANAGEMENT =====
function switchTab(tab) {
    APP.activeTab = tab;
    document.querySelectorAll('.tab-panel').forEach(el => el.classList.add('hidden'));
    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active'));
    document.getElementById('panel-' + tab).classList.remove('hidden');
    document.getElementById('tab-' + tab).classList.add('active');
    if (tab === 'history') renderHistory();
}

// ===== LANGUAGE =====
function toggleLangDropdown() {
    document.getElementById('langDropdown').classList.toggle('hidden');
}
function changeLanguage(lang) {
    APP.language = lang;
    document.getElementById('languageLabel').textContent = lang === 'de' ? 'German' : 'English';
    document.getElementById('langDropdown').classList.add('hidden');
    initTTS();
    if (APP.activeTab === 'sentence') getNextSample();
}
// Close dropdown on outside click
document.addEventListener('click', (e) => {
    const wrap = document.getElementById('lang-dropdown-wrap');
    if (wrap && !wrap.contains(e.target)) {
        document.getElementById('langDropdown').classList.add('hidden');
    }
});

// ===== DIFFICULTY =====
function setDifficulty(d) {
    APP.difficulty = d;
    const multipliers = [1.3, 1.0, 1.3, 1.6];
    APP.scoreMultiplier = multipliers[d] || 1.0;
    document.querySelectorAll('.diff-pill').forEach(el => {
        el.classList.toggle('active', parseInt(el.dataset.diff) === d);
    });
}

// ===== STATUS =====
function setStatus(text) {
    document.getElementById('statusText').textContent = text;
}

// ===== SERVER WARMUP =====
async function warmUpServer() {
    try {
        await fetch(API_BASE + '/GetAccuracyFromRecordedAudio', {
            method: 'POST',
            body: JSON.stringify({ title: '', base64Audio: '', language: APP.language }),
            headers: { 'X-Api-Key': API_KEY },
        });
        APP.serverReady = true;
    } catch {
        // Retry in 3s
        setTimeout(warmUpServer, 3000);
    }
}

// ============================================================
// SENTENCE PRACTICE
// ============================================================

async function getNextSample() {
    setStatus('Loading new sentence...');
    disableActions();

    // Save previous score
    const prevScore = document.getElementById('sentenceText')?.dataset.scored === 'true';
    if (prevScore) {
        const score = parseInt(document.getElementById('scoreBig')?.textContent || '0');
        if (!isNaN(score)) {
            APP.totalScore += score * APP.scoreMultiplier;
            APP.totalSessions++;
            updateScoreDisplay();
        }
    }

    try {
        const res = await fetch(API_BASE + '/getSample', {
            method: 'POST',
            body: JSON.stringify({ category: APP.difficulty.toString(), language: APP.language }),
            headers: { 'X-Api-Key': API_KEY },
        });
        const data = await res.json();

        APP.currentText = Array.isArray(data.real_transcript) ? data.real_transcript[0] : data.real_transcript;
        APP.currentIpa = data.ipa_transcript;

        document.getElementById('sentenceText').textContent = APP.currentText;
        document.getElementById('sentenceText').dataset.scored = 'false';
        document.getElementById('ipaText').textContent = '/ ' + APP.currentIpa + ' /';
        document.getElementById('statusText').textContent = 'Ready';

        resetScoreDisplay();
        enableActions();
    } catch {
        setStatus('Error loading sentence. Try again.');
        enableActions();
    }
}

async function useCustomText() {
    const input = document.getElementById('customTextInput');
    const text = input.value.trim();
    if (!text) return;

    APP.currentText = text;
    APP.currentIpa = '';
    document.getElementById('sentenceText').textContent = text;
    document.getElementById('sentenceText').dataset.scored = 'false';
    document.getElementById('statusText').textContent = 'Fetching IPA...';
    disableActions();

    try {
        const res = await fetch(API_BASE + '/getIPAForText', {
            method: 'POST',
            body: JSON.stringify({ text: text, language: APP.language }),
            headers: { 'X-Api-Key': API_KEY },
        });
        const data = await res.json();
        APP.currentIpa = data.ipa || '';
        document.getElementById('ipaText').textContent = APP.currentIpa ? '/ ' + APP.currentIpa + ' /' : '';
    } catch {
        document.getElementById('ipaText').textContent = '';
    }

    resetScoreDisplay();
    setStatus('Custom text ready. Click record to practice.');
    enableActions();
}

function toggleCustomText() {
    const panel = document.getElementById('customTextPanel');
    panel.classList.toggle('hidden');
    if (!panel.classList.contains('hidden')) {
        document.getElementById('customTextInput').focus();
    }
}

// ============================================================
// WORD PRACTICE
// ============================================================

async function loadWordIPA() {
    const input = document.getElementById('wordInput');
    const text = input.value.trim();
    if (!text) return;

    APP.currentText = text;
    document.getElementById('wordPracticeText').textContent = text;
    document.getElementById('wordPracticeCard').classList.remove('hidden');

    try {
        const res = await fetch(API_BASE + '/getIPAForText', {
            method: 'POST',
            body: JSON.stringify({ text: text, language: APP.language }),
            headers: { 'X-Api-Key': API_KEY },
        });
        const data = await res.json();
        document.getElementById('wordIPA').textContent = data.ipa ? '/ ' + data.ipa + ' /' : '';
        document.getElementById('wordIPADisplay').classList.remove('hidden');
        document.getElementById('wordPracticeIpa').textContent = data.ipa ? '/ ' + data.ipa + ' /' : '';
    } catch {
        document.getElementById('wordIPA').textContent = '';
        document.getElementById('wordPracticeIpa').textContent = '';
    }

    resetWordScoreDisplay();
    enableWordActions();
}

async function loadWordLists() {
    try {
        const res = await fetch('/static/data/word_lists.json');
        const data = await res.json();
        const container = document.getElementById('wordListCategories');
        container.innerHTML = '';

        data.categories.forEach((cat, i) => {
            const card = document.createElement('div');
            card.className = 'category-card';
            card.innerHTML = `
                <div class="category-header">
                    <h4 class="category-name">${cat.name}</h4>
                    <button onclick="toggleWordCategory(${i})" class="category-toggle">
                        <i data-lucide="chevron-down" id="wordCatChevron${i}" class="icon-xs" style="transition:transform 0.2s"></i>
                    </button>
                </div>
                <p class="category-desc">${cat.description}</p>
                <div id="wordCat${i}" class="category-words hidden">
                    ${cat.words.map(w => `<button onclick="selectWord('${w}')" class="word-btn">${w}</button>`).join('')}
                </div>
            `;
            container.appendChild(card);
        });
        lucide.createIcons();
    } catch {
        console.error('Failed to load word lists');
    }
}

function toggleWordCategory(i) {
    const el = document.getElementById('wordCat' + i);
    const chevron = document.getElementById('wordCatChevron' + i);
    el.classList.toggle('hidden');
    chevron.style.transform = el.classList.contains('hidden') ? '' : 'rotate(180deg)';
}

function selectWord(word) {
    document.getElementById('wordInput').value = word;
    loadWordIPA();
}

function playWordAudio() {
    if (APP.currentText) {
        speak(APP.currentText);
    }
}

function enableWordActions() {
    document.getElementById('btnPlayWordSample')?.removeAttribute('disabled');
    document.getElementById('btnRecordWord')?.removeAttribute('disabled');
}

function resetWordScoreDisplay() {
    document.getElementById('wordScoreSection')?.classList.add('hidden');
    document.getElementById('btnPlayWordRecording')?.setAttribute('disabled', 'true');
}

// ============================================================
// RECORDING
// ============================================================

function initRecording() {
    navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, sampleRate: 48000 } })
        .then(stream => {
            APP.stream = stream;
            APP.mediaRecorder = new MediaRecorder(stream);
            APP.mediaRecorder.ondataavailable = e => APP.audioChunks.push(e.data);
            APP.mediaRecorder.onstop = processRecording;
        })
        .catch(() => {
            setStatus('Microphone access denied. Please allow microphone access and refresh.');
        });
}

function toggleRecording() {
    if (APP.isRecording) {
        stopRecording();
    } else {
        startRecording();
    }
}

function startRecording() {
    APP.isRecording = true;
    APP.audioChunks = [];
    APP.mediaRecorder.start();

    // Update both mic buttons
    document.querySelectorAll('.record-btn').forEach(btn => btn.classList.add('recording'));
    document.getElementById('recordIcon')?.setAttribute('data-lucide', 'mic-off');
    document.getElementById('recordIconWord')?.setAttribute('data-lucide', 'mic-off');
    lucide.createIcons();

    setStatus('Recording... click again when done speaking');
    disableActions();
    document.querySelectorAll('.record-btn').forEach(btn => btn.removeAttribute('disabled'));
}

function stopRecording() {
    APP.isRecording = false;
    APP.mediaRecorder.stop();

    document.querySelectorAll('.record-btn').forEach(btn => btn.classList.remove('recording'));
    document.querySelectorAll('.record-btn').forEach(btn => btn.setAttribute('disabled', 'true'));
    document.getElementById('recordIcon')?.setAttribute('data-lucide', 'mic');
    document.getElementById('recordIconWord')?.setAttribute('data-lucide', 'mic');
    lucide.createIcons();

    setStatus('Processing audio...');
}

async function processRecording() {
    APP.audioBlob = new Blob(APP.audioChunks, { type: 'audio/ogg' });
    const audioUrl = URL.createObjectURL(APP.audioBlob);
    APP.audioRecorded = new Audio(audioUrl);

    const audioBase64 = await blobToBase64(APP.audioBlob);
    if (audioBase64.length < 6) {
        setStatus('Recording too short. Try again.');
        enableActions();
        return;
    }

    // Get text from active mode
    const text = APP.currentText;
    if (!text) {
        setStatus('No text to score. Load a sentence or word first.');
        enableActions();
        return;
    }

    try {
        const res = await fetch(API_BASE + '/GetAccuracyFromRecordedAudio', {
            method: 'POST',
            body: JSON.stringify({ title: text, base64Audio: audioBase64, language: APP.language }),
            headers: { 'X-Api-Key': API_KEY },
        });
        const data = await res.json();

        APP.lastResult = data;
        APP.startTime = data.start_time || '';
        APP.endTime = data.end_time || '';
        APP.realTranscriptsIpa = data.real_transcripts_ipa ? data.real_transcripts_ipa.split(' ') : [];
        APP.matchedTranscriptsIpa = data.matched_transcripts_ipa ? data.matched_transcripts_ipa.split(' ') : [];
        APP.wordCategories = data.pair_accuracy_category ? data.pair_accuracy_category.split(' ') : [];

        // Play accuracy sound
        playAccuracySound(parseFloat(data.pronunciation_accuracy));

        // Render results
        if (APP.activeTab === 'word' || APP.wordMode) {
            renderWordResults(data);
        } else {
            renderSentenceResults(data);
        }

        // Save to history
        saveToHistory(data, text);

        document.getElementById('sentenceText').dataset.scored = 'true';
        document.getElementById('btnPlayWordRecording')?.removeAttribute('disabled');
        setStatus('Done! Click a word to hear its playback.');
        enableActions();
        document.querySelectorAll('.record-btn').forEach(btn => btn.removeAttribute('disabled'));
    } catch {
        setStatus('Error processing audio. Try again.');
        enableActions();
    }
}

// ============================================================
// RENDER RESULTS — SENTENCE MODE
// ============================================================

function renderSentenceResults(data) {
    const score = parseInt(data.pronunciation_accuracy) || 0;

    // Main score
    document.getElementById('scoreBig').textContent = score;
    document.getElementById('scoreSection').classList.remove('hidden');

    // Overall metrics
    const overall = data.overall || {};
    document.getElementById('metricPronunciation').textContent = (overall.pronunciation ?? '-') + '%';
    document.getElementById('metricFluency').textContent = (overall.fluency ?? '-') + '%';
    document.getElementById('metricProsody').textContent = (overall.prosody ?? '-') + '%';
    document.getElementById('metricCompleteness').textContent = (overall.completeness ?? '-') + '%';

    // Color code metrics
    colorMetric('metricPronunciation', overall.pronunciation);
    colorMetric('metricFluency', overall.fluency);
    colorMetric('metricProsody', overall.prosody);
    colorMetric('metricCompleteness', overall.completeness);

    // Recorded IPA
    document.getElementById('recordedIpaLine').textContent = data.ipa_transcript ? '/ ' + data.ipa_transcript + ' /' : '';

    // Word breakdown
    renderWordBreakdown('wordBreakdown', data.word_scores, data.is_letter_correct_all_words);

    // Prosody detail
    renderProsodyDetail(data.prosody);

    // Feedback
    renderFeedback('feedbackList', 'feedbackSection', data.word_scores);

    // Color code score badge
    const badge = document.getElementById('scoreBig').closest('div');
    updateScoreBadgeColor(badge, score);
}

function renderWordBreakdown(containerId, wordScores, letterCorrect) {
    const container = document.getElementById(containerId);
    if (!container || !wordScores) return;

    const letterArr = letterCorrect ? letterCorrect.split(' ') : [];
    container.innerHTML = '';

    wordScores.forEach((ws, i) => {
        const cat = ws.category ?? 0;
        const catClass = cat === 0 ? 'cat-0' : cat === 1 ? 'cat-1' : 'cat-2';
        const letters = letterArr[i] || '';
        const wordText = ws.word || '';

        // Build colored word
        let coloredWord = '';
        for (let j = 0; j < wordText.length; j++) {
            const isCorrect = letters[j] === '1';
            const color = isCorrect ? 'color:#16a34a' : 'color:#ef4444';
            coloredWord += `<span style="${color}">${wordText[j]}</span>`;
        }

        const chip = document.createElement('div');
        chip.className = `word-chip ${catClass}`;
        chip.innerHTML = coloredWord;
        chip.onclick = () => playWordSegment(i);

        // Tooltip on hover
        chip.addEventListener('mouseenter', (e) => showWordTooltip(e, ws));
        chip.addEventListener('mouseleave', hideWordTooltip);

        container.appendChild(chip);
    });
}

function renderProsodyDetail(prosody) {
    if (!prosody || Object.keys(prosody).length === 0) return;

    // Update ring SVGs
    setRing('prosodySpeechRateRing', prosody.speech_rate_score);
    setRing('prosodyPauseRing', prosody.pause_score);
    setRing('prosodyPitchRing', prosody.pitch_score);
    setRing('prosodyRhythmRing', prosody.rhythm_score);

    // Update percentage labels
    setText('prosodySpeechRatePct', prosody.speech_rate_score != null ? Math.round(prosody.speech_rate_score) + '%' : '-');
    setText('prosodyPausePct', prosody.pause_score != null ? Math.round(prosody.pause_score) + '%' : '-');
    setText('prosodyPitchPct', prosody.pitch_score != null ? Math.round(prosody.pitch_score) + '%' : '-');
    setText('prosodyRhythmPct', prosody.rhythm_score != null ? Math.round(prosody.rhythm_score) + '%' : '-');

    // Update value labels
    setText('prosodySpeechRate', prosody.speech_rate ? prosody.speech_rate.toFixed(1) + ' w/s' : '-');
    setText('prosodyPauses', prosody.pause_count != null ? prosody.pause_count + ' pauses' : '-');
    setText('prosodyPitch', prosody.pitch_mean ? prosody.pitch_mean.toFixed(0) + ' Hz' : '-');
    setText('prosodyRhythm', prosody.rhythm_score != null ? Math.round(prosody.rhythm_score) + '/100' : '-');
}

function setRing(id, score) {
    const el = document.getElementById(id);
    if (el) {
        const val = score != null ? Math.min(100, Math.max(0, score)) : 0;
        el.setAttribute('stroke-dasharray', val + ', 100');
    }
}

function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
}

function renderFeedback(listId, sectionId, wordScores) {
    const list = document.getElementById(listId);
    const section = document.getElementById(sectionId);
    if (!list || !section || !wordScores) return;

    const tips = [];
    wordScores.forEach(ws => {
        if (ws.feedback && ws.errors && ws.errors.length > 0) {
            ws.errors.forEach(err => {
                if (err.feedback) tips.push(err.feedback);
            });
        }
    });

    if (tips.length === 0) {
        section.classList.add('hidden');
        return;
    }

    section.classList.remove('hidden');
    list.innerHTML = tips.slice(0, 5).map(tip =>
        `<div class="tip-card">${tip}</div>`
    ).join('');
}

// ============================================================
// RENDER RESULTS — WORD MODE
// ============================================================

function renderWordResults(data) {
    const score = parseInt(data.pronunciation_accuracy) || 0;

    document.getElementById('wordScoreBig').textContent = score;
    document.getElementById('wordScoreSection').classList.remove('hidden');

    const overall = data.overall || {};
    document.getElementById('wordMetricPronunciation').textContent = (overall.pronunciation ?? '-') + '%';
    document.getElementById('wordMetricFluency').textContent = (overall.fluency ?? '-') + '%';
    document.getElementById('wordMetricProsody').textContent = (overall.prosody ?? '-') + '%';
    document.getElementById('wordMetricCompleteness').textContent = (overall.completeness ?? '-') + '%';

    colorMetric('wordMetricPronunciation', overall.pronunciation);
    colorMetric('wordMetricFluency', overall.fluency);
    colorMetric('wordMetricProsody', overall.prosody);
    colorMetric('wordMetricCompleteness', overall.completeness);

    document.getElementById('wordRecordedIpaLine').textContent = data.ipa_transcript ? '/ ' + data.ipa_transcript + ' /' : '';

    renderWordBreakdown('wordBreakdown2', data.word_scores, data.is_letter_correct_all_words);

    renderFeedback('wordFeedbackList', 'wordFeedbackSection', data.word_scores);

    const badge = document.getElementById('wordScoreBig').closest('div');
    updateScoreBadgeColor(badge, score);
}

// ============================================================
// TOOLTIP
// ============================================================

function showWordTooltip(e, ws) {
    const tooltip = document.getElementById('wordTooltip');
    const catColors = { 0: '#16a34a', 1: '#f59e0b', 2: '#ef4444' };
    const catLabels = { 0: 'Good', 1: 'Okay', 2: 'Needs Work' };
    const cat = ws.category ?? 0;

    document.getElementById('tooltipIPA').innerHTML =
        `<span style="color:#64748b">Expected:</span> ${Array.isArray(ws.expected_phonemes) ? ws.expected_phonemes.join(' ') : (ws.expected_phonemes || '')}<br>` +
        `<span style="color:#64748b">Heard:</span> <span style="color:${catColors[cat]}">${Array.isArray(ws.actual_phonemes) ? ws.actual_phonemes.join(' ') : (ws.actual_phonemes || '')}</span>`;

    document.getElementById('tooltipScore').innerHTML =
        `Score: <strong>${ws.score}%</strong> — <span style="color:${catColors[cat]}">${catLabels[cat]}</span>`;

    document.getElementById('tooltipFeedback').textContent =
        ws.feedback || (ws.errors && ws.errors.length > 0 ? ws.errors.map(e => e.feedback).filter(Boolean).join('; ') : '');

    tooltip.style.left = (e.clientX + 12) + 'px';
    tooltip.style.top = (e.clientY - 10) + 'px';
    tooltip.classList.remove('hidden');
}

function hideWordTooltip() {
    document.getElementById('wordTooltip').classList.add('hidden');
}

// ============================================================
// PLAYBACK
// ============================================================

function initTTS() {
    const voices = APP.synth.getVoices();
    APP.voice = null;
    const langMap = { de: { id: 'de', name: 'Anna' }, en: { id: 'en', name: 'Daniel' } };
    const cfg = langMap[APP.language] || langMap.en;

    // Try specific voice first
    for (const v of voices) {
        if (v.lang.slice(0, 2) === cfg.id && v.name === cfg.name) {
            APP.voice = v;
            break;
        }
    }
    // Fallback to any voice for language
    if (!APP.voice) {
        for (const v of voices) {
            if (v.lang.slice(0, 2) === cfg.id) {
                APP.voice = v;
                break;
            }
        }
    }
}
if (APP.synth.onvoiceschanged !== undefined) {
    APP.synth.onvoiceschanged = initTTS;
}

function speak(text) {
    if (!APP.voice) { initTTS(); }
    if (!APP.voice) return;
    APP.synth.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.voice = APP.voice;
    utter.rate = 0.7;
    utter.onend = () => enableActions();
    APP.synth.speak(utter);
}

function playAudio() {
    if (APP.currentText) speak(APP.currentText);
}

function playRecording() {
    if (!APP.audioRecorded) return;
    disableActions();
    APP.audioRecorded.onended = () => {
        APP.audioRecorded.currentTime = 0;
        enableActions();
    };
    APP.audioRecorded.play();
}

function playWordSegment(idx) {
    if (!APP.audioRecorded || !APP.startTime || !APP.endTime) return;
    const starts = APP.startTime.split(' ');
    const ends = APP.endTime.split(' ');
    if (idx >= starts.length) return;

    const start = parseFloat(starts[idx]);
    const end = parseFloat(ends[idx]);
    const duration = (end - start) * 1000;

    APP.audioRecorded.currentTime = start;
    APP.audioRecorded.play();
    setTimeout(() => {
        APP.audioRecorded.pause();
        APP.audioRecorded.currentTime = 0;
    }, duration);
}

function playAccuracySound(accuracy) {
    let buffer = soundGood;
    if (accuracy < 30) buffer = soundBad;
    else if (accuracy < 70) buffer = soundOkay;

    if (buffer) {
        const gainNode = ctx.createGain();
        gainNode.gain.value = 0.3;
        const source = ctx.createBufferSource();
        source.buffer = buffer;
        source.connect(gainNode);
        gainNode.connect(ctx.destination);
        source.start(ctx.currentTime);
    }
}

// ============================================================
// PROSODY DETAIL TOGGLE
// ============================================================

function toggleProsodyDetail() {
    const detail = document.getElementById('prosodyDetail');
    const chevron = document.getElementById('prosodyChevron');
    detail.classList.toggle('hidden');
    chevron.style.transform = detail.classList.contains('hidden') ? '' : 'rotate(180deg)';
}

// ============================================================
// HISTORY (localStorage)
// ============================================================

const HISTORY_KEY = 'pronunciation_history';

function getHistory() {
    try {
        return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
    } catch {
        return [];
    }
}

function saveToHistory(data, text) {
    const history = getHistory();
    const entry = {
        id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        timestamp: Date.now(),
        text: text,
        language: APP.language,
        mode: APP.activeTab === 'word' ? 'word' : 'sentence',
        difficulty: APP.difficulty,
        overall: data.overall || {},
        word_scores: data.word_scores || [],
        prosody: data.prosody || {},
        feedback: collectFeedback(data.word_scores),
    };
    history.unshift(entry);
    // Keep last 200 entries
    if (history.length > 200) history.length = 200;
    localStorage.setItem(HISTORY_KEY, JSON.stringify(history));
}

function collectFeedback(wordScores) {
    if (!wordScores) return [];
    const tips = [];
    wordScores.forEach(ws => {
        if (ws.errors) {
            ws.errors.forEach(e => {
                if (e.feedback) tips.push(e.feedback);
            });
        }
    });
    return [...new Set(tips)].slice(0, 5);
}

function renderHistory() {
    const history = getHistory();
    const list = document.getElementById('historyList');
    const empty = document.getElementById('historyEmpty');
    const chartEmpty = document.getElementById('chartEmpty');

    // Stats
    const total = history.length;
    const scores = history.map(h => h.overall?.pronunciation || 0).filter(s => s > 0);
    const avg = scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) : 0;
    const best = scores.length ? Math.max(...scores) : 0;
    const streak = calculateStreak(history);

    document.getElementById('histTotalSessions').textContent = total;
    document.getElementById('histAvgScore').textContent = avg;
    document.getElementById('histBestScore').textContent = best;
    document.getElementById('histStreak').textContent = streak;

    // List
    if (history.length === 0) {
        list.classList.add('hidden');
        empty.classList.remove('hidden');
        chartEmpty.classList.remove('hidden');
        return;
    }

    list.classList.remove('hidden');
    empty.classList.add('hidden');
    chartEmpty.classList.add('hidden');

    list.innerHTML = history.slice(0, 50).map(entry => {
        const score = entry.overall?.pronunciation || 0;
        const cat = score >= 70 ? 'cat-0' : score >= 30 ? 'cat-1' : 'cat-2';
        const date = new Date(entry.timestamp);
        const timeStr = date.toLocaleDateString() + ' ' + date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        const textPreview = entry.text.length > 50 ? entry.text.substring(0, 50) + '...' : entry.text;
        const modeIcon = entry.mode === 'word' ? 'type' : 'message-square';
        const diffLabel = ['', 'Easy', 'Medium', 'Hard'][entry.difficulty] || 'Random';

        return `
            <div class="history-entry" onclick="toggleHistoryDetail('${entry.id}')">
                <div class="history-row">
                    <div class="history-icon">
                        <i data-lucide="${modeIcon}" class="icon-sm"></i>
                    </div>
                    <div class="history-text">
                        <p class="history-title">${textPreview}</p>
                        <p class="history-meta">${timeStr} · ${diffLabel}</p>
                    </div>
                    <span class="history-score ${cat}">${score}%</span>
                    <i data-lucide="chevron-down" class="icon-xxs" id="histChev${entry.id}" style="color:#cbd5e1;transition:transform 0.2s"></i>
                </div>
                <div id="histDetail${entry.id}" class="history-detail">
                    ${renderHistoryDetail(entry)}
                </div>
            </div>
        `;
    }).join('');

    lucide.createIcons();
    drawChart(history);
}

function renderHistoryDetail(entry) {
    const o = entry.overall || {};
    const p = entry.prosody || {};

    let wordHtml = '';
    if (entry.word_scores && entry.word_scores.length > 0) {
        wordHtml = `<div class="history-words">` + entry.word_scores.map(ws => {
            const cat = ws.category === 0 ? 'cat-0' : ws.category === 1 ? 'cat-1' : 'cat-2';
            return `<span class="history-word ${cat}">${ws.word} ${ws.score}%</span>`;
        }).join('') + `</div>`;
    }

    let feedbackHtml = '';
    if (entry.feedback && entry.feedback.length > 0) {
        feedbackHtml = `<ul class="history-feedback">` + entry.feedback.map(f => `<li>${f}</li>`).join('') + `</ul>`;
    }

    return `
        <div class="history-metrics">
            <div><p>Pronunciation</p><p>${o.pronunciation ?? '-'}%</p></div>
            <div><p>Fluency</p><p>${o.fluency ?? '-'}%</p></div>
            <div><p>Prosody</p><p>${o.prosody ?? '-'}%</p></div>
            <div><p>Completeness</p><p>${o.completeness ?? '-'}%</p></div>
        </div>
        ${wordHtml}
        ${feedbackHtml}
    `;
}

function toggleHistoryDetail(id) {
    const el = document.getElementById('histDetail' + id);
    const chev = document.getElementById('histChev' + id);
    el.classList.toggle('expanded');
    chev.style.transform = el.classList.contains('expanded') ? 'rotate(180deg)' : '';
}

function clearHistory() {
    if (!confirm('Clear all practice history?')) return;
    localStorage.removeItem(HISTORY_KEY);
    renderHistory();
}

function calculateStreak(history) {
    if (history.length === 0) return 0;
    let streak = 0;
    const now = new Date();
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());

    for (const entry of history) {
        const entryDate = new Date(entry.timestamp);
        const entryDay = new Date(entryDate.getFullYear(), entryDate.getMonth(), entryDate.getDate());
        const diffDays = Math.floor((today - entryDay) / (1000 * 60 * 60 * 24));
        if (diffDays === streak) {
            streak++;
        } else if (diffDays === streak + 1) {
            // Same day, continue
            streak++;
        } else {
            break;
        }
    }
    return streak;
}

// ===== Simple Canvas Chart =====
function drawChart(history) {
    const canvas = document.getElementById('historyChart');
    if (!canvas) return;
    const c = canvas.getContext('2d');
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width * 2;
    canvas.height = rect.height * 2;
    canvas.style.width = rect.width + 'px';
    canvas.style.height = rect.height + 'px';
    c.scale(2, 2);

    const w = rect.width;
    const h = rect.height;
    const padding = { top: 10, right: 10, bottom: 30, left: 35 };
    const plotW = w - padding.left - padding.right;
    const plotH = h - padding.top - padding.bottom;

    // Get last 20 scores
    const scores = history.slice(0, 20).reverse().map(e => e.overall?.pronunciation || 0);
    if (scores.length < 2) return;

    // Grid lines
    c.strokeStyle = '#e2e8f0';
    c.lineWidth = 0.5;
    for (let i = 0; i <= 4; i++) {
        const y = padding.top + (plotH * i / 4);
        c.beginPath();
        c.moveTo(padding.left, y);
        c.lineTo(w - padding.right, y);
        c.stroke();

        c.fillStyle = '#94a3b8';
        c.font = '9px Inter, sans-serif';
        c.textAlign = 'right';
        c.fillText((100 - i * 25) + '', padding.left - 5, y + 3);
    }

    // Data line
    c.beginPath();
    c.strokeStyle = '#22c55e';
    c.lineWidth = 2;
    c.lineJoin = 'round';
    c.lineCap = 'round';

    scores.forEach((s, i) => {
        const x = padding.left + (i / (scores.length - 1)) * plotW;
        const y = padding.top + (1 - s / 100) * plotH;
        if (i === 0) c.moveTo(x, y);
        else c.lineTo(x, y);
    });
    c.stroke();

    // Area fill
    c.lineTo(padding.left + plotW, padding.top + plotH);
    c.lineTo(padding.left, padding.top + plotH);
    c.closePath();
    const grad = c.createLinearGradient(0, padding.top, 0, padding.top + plotH);
    grad.addColorStop(0, 'rgba(34,197,94,0.15)');
    grad.addColorStop(1, 'rgba(34,197,94,0)');
    c.fillStyle = grad;
    c.fill();

    // Data points
    scores.forEach((s, i) => {
        const x = padding.left + (i / (scores.length - 1)) * plotW;
        const y = padding.top + (1 - s / 100) * plotH;
        c.beginPath();
        c.arc(x, y, 3, 0, Math.PI * 2);
        c.fillStyle = '#22c55e';
        c.fill();
        c.strokeStyle = '#fff';
        c.lineWidth = 1.5;
        c.stroke();
    });
}

// ============================================================
// UTILS
// ============================================================

function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.readAsDataURL(blob);
        reader.onload = () => resolve(reader.result);
        reader.onerror = error => reject(error);
    });
}

function disableActions() {
    document.getElementById('btnPlaySample')?.setAttribute('disabled', 'true');
    document.getElementById('btnPlayRecording')?.setAttribute('disabled', 'true');
    document.getElementById('btnPlayWordSample')?.setAttribute('disabled', 'true');
    document.getElementById('btnPlayWordRecording')?.setAttribute('disabled', 'true');
}

function enableActions() {
    document.querySelectorAll('.record-btn').forEach(btn => btn.removeAttribute('disabled'));
    document.getElementById('btnPlaySample')?.removeAttribute('disabled');
    if (APP.audioRecorded) {
        document.getElementById('btnPlayRecording')?.removeAttribute('disabled');
        document.getElementById('btnPlayWordRecording')?.removeAttribute('disabled');
    }
    if (APP.currentText) {
        document.getElementById('btnPlayWordSample')?.removeAttribute('disabled');
    }
}

function resetScoreDisplay() {
    document.getElementById('scoreSection')?.classList.add('hidden');
    document.getElementById('prosodyDetail')?.classList.add('hidden');
}

function updateScoreDisplay() {
    document.getElementById('scoreValue').textContent = Math.round(APP.totalScore);
    document.getElementById('sessionCount').textContent = APP.totalSessions;
}

function colorMetric(id, value) {
    const el = document.getElementById(id);
    if (!el || value == null) return;
    const v = parseFloat(value);
    if (v >= 70) el.style.color = '#16a34a';
    else if (v >= 30) el.style.color = '#f59e0b';
    else el.style.color = '#ef4444';
}

function updateScoreBadgeColor(el, score) {
    if (!el) return;
    el.classList.remove('score-good', 'score-okay', 'score-bad');
    if (score >= 70) el.classList.add('score-good');
    else if (score >= 30) el.classList.add('score-okay');
    else el.classList.add('score-bad');
}

// ============================================================
// INITIALIZATION
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
    lucide.createIcons();
    initRecording();
    initTTS();
    cacheSounds();
    loadWordLists();
    renderHistory();
    warmUpServer();
    getNextSample();
});
