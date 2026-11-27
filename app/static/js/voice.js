// // /* =====================================================================
// //    voice.js — Voice Assistant page using the browser Web Speech API.
// //    SpeechRecognition (speech-to-text) works in Chrome/Edge and needs an
// //    internet connection + microphone permission. SpeechSynthesis (text-to-
// //    speech) works in most modern browsers. Text input is always available.
// //    ===================================================================== */
// // App.page('voice-assistant', () => {
// //   const SR = window.SpeechRecognition || window.webkitSpeechRecognition, synth = window.speechSynthesis;
// //   const stage = $('#voiceStage'), orb = $('#orb'), startBtn = $('#startBtn'), stopBtn = $('#stopBtn'), langSel = $('#lang'), speakChk = $('#speakOn');
// //   const tEl = $('#transcript'), log = $('#voiceLog'), status = $('#voiceStatus');
// //   let rec = null, navTimer = null, lastError = '';
// //   const STATES = { idle: ['Ready', 'Tap the microphone and speak'], listening: ['Listening…', 'Say a command, e.g. “search for paracetamol”'], processing: ['Thinking…', 'Working out what you asked'], speaking: ['Speaking…', 'Tap Stop to interrupt'] };

// //   function setState(s, sub) {
// //     stage.dataset.state = s;
// //     $('#stateLabel').textContent = STATES[s][0]; $('#stateSub').textContent = sub || STATES[s][1];
// //     startBtn.disabled = !SR || s !== 'idle'; stopBtn.disabled = s === 'idle'; orb.disabled = !SR || (s !== 'idle' && s !== 'listening');
// //     orb.setAttribute('aria-label', s === 'listening' ? 'Stop listening' : 'Start listening');
// //     status.textContent = STATES[s][0];   // polite live region for screen readers
// //   }
// //   function showTranscript(final, interim) {
// //     tEl.innerHTML = `<small>You said</small>${final || interim ? `<span>${esc(final)}</span><span class="interim"> ${esc(interim)}</span>` : '<span class="text-muted">Your words will appear here…</span>'}`;
// //   }
// //   function addLog(role, html, plain) {
// //     const el = document.createElement('div'); el.className = 'msg ' + role;
// //     el.innerHTML = `<span class="avatar">${role === 'bot' ? '<i class="fa-solid fa-robot"></i>' : '<i class="fa-solid fa-user"></i>'}</span><div class="bubble">${plain ? `<p>${esc(plain)}</p>` : html}<time>${Util.time()}</time></div>`;
// //     log.appendChild(el); log.scrollTop = log.scrollHeight;
// //   }

// //   /* ---- speech output ---- */
// //   function speak(text, done) {
// //     if (!synth || !speakChk.checked || !text) { setState('idle'); done && setTimeout(done, 1200); return; }
// //     synth.cancel();
// //     const u = new SpeechSynthesisUtterance(text), lang = langSel.value.startsWith('en') ? langSel.value : 'en-IN';
// //     u.lang = lang; u.rate = 1; u.pitch = 1;
// //     const v = synth.getVoices().find(x => x.lang === lang) || synth.getVoices().find(x => x.lang.startsWith('en'));
// //     if (v) u.voice = v;
// //     u.onstart = () => setState('speaking');
// //     u.onend = u.onerror = () => { setState('idle'); done && done(); };
// //     synth.speak(u);
// //   }

// //   /* ---- process a finished command (spoken or typed) ---- */
// //   let commandInProgress = false;

// //   async function handle(text) {

// //     if (commandInProgress || rec) {

// //         Toast.show(
// //             "Please finish the current command first.",
// //             "warning"
// //         );

// //         return;
// //     }

// //     if (synth) {
// //         synth.cancel();
// //     }

// //     commandInProgress = true;

// //     try {

// //       showTranscript(text, '');

// //       addLog('user', '', text);

// //       setState('processing');

// //       const result = await Assistant.respond(
// //         text,
// //         { voice: true }
// //       );

// //       addLog('bot', result.html);

// //       speak(result.speech);

// //     } catch (error) {

// //       console.error(error);

// //       addLog(
// //         'bot',
// //         '<p>Unable to process your command.</p>'
// //       );

// //       setState('idle');

// //     } finally {

// //       commandInProgress = false;
// //     }
// //   }

// //   /* ---- speech input ---- */
// //   function startListening() {
// //     if (!SR) return;
// //     if (synth) synth.cancel(); clearTimeout(navTimer);
// //     rec = new SR(); rec.lang = langSel.value; rec.interimResults = true; rec.continuous = false; rec.maxAlternatives = 1;
// //     let finalText = ''; lastError = '';
// //     rec.onstart = () => { setState('listening'); showTranscript('', ''); };
// //     rec.onresult = (e) => {
// //       let interim = '';
// //       for (let i = e.resultIndex; i < e.results.length; i++) { const r = e.results[i]; if (r.isFinal) finalText += r[0].transcript; else interim += r[0].transcript; }
// //       showTranscript(finalText, interim);
// //     };
// //     rec.onerror = (e) => {
// //       lastError = e.error;
// //       const msg = { 'not-allowed': 'Microphone permission was blocked. Allow microphone access in the browser address bar, then try again.', 'service-not-allowed': 'Speech recognition is not allowed in this browser or context.', 'no-speech': 'I did not hear anything. Tap the microphone and try again.', 'audio-capture': 'No microphone was found. Connect one or use the text box below.', 'network': 'Speech recognition needs an internet connection in this browser.', 'language-not-supported': 'This language is not supported for speech input here.' }[e.error];
// //       if (msg) Toast.show(msg, e.error === 'no-speech' ? 'warning' : 'error', 5500);
// //     };
// //     rec.onend = () => { rec = null; if (finalText.trim()) handle(finalText.trim()); else setState('idle', lastError ? 'Nothing recognised — try again or type below' : undefined); };
// //     try { rec.start(); } catch (err) { console.warn(err); setState('idle'); }
// //   }
// //   function stopAll() {
// //     clearTimeout(navTimer);
// //     if (rec) { rec.stop(); return; }          // finish listening and process what was heard
// //     if (synth) synth.cancel(); setState('idle');
// //   }

// //   /* ---- wiring ---- */

// //   log.addEventListener("click", (event) => {

// //     const button = event.target.closest(
// //         "[data-agent-reply]"
// //     );

// //     if (!button || commandInProgress || rec) {
// //         return;
// //     }

// //     if (button.closest(".msg") !== log.lastElementChild) {
// //         return;
// //     }

// //     if (synth) {
// //         synth.cancel();
// //     }

// //     const options = button.closest(".agent-options");

// //     if (options) {

// //         options.querySelectorAll("button")
// //             .forEach(btn => {
// //                 btn.disabled = true;
// //             });

// //     }

// //     handle(button.dataset.agentReply);

// // });

// //   if (!SR) {
// //     $('#compat').hidden = false;
// //     $('#compat').innerHTML = '<i class="fa-solid fa-circle-info"></i><div><strong>Voice input is not supported in this browser.</strong> Use the latest Chrome or Edge on a normal (https or localhost) page. You can still type commands below — replies will be spoken if your browser supports speech output.</div>';
// //   } else if (location.protocol === 'file:') {
// //     $('#compat').hidden = false;
// //     $('#compat').innerHTML = '<i class="fa-solid fa-circle-info"></i><div>You opened this page as a file. Microphone access works best when served through <strong>VS Code Live Server</strong> (http://127.0.0.1).</div>';
// //   }
// //   if (!synth) { speakChk.checked = false; speakChk.disabled = true; $('#speakWrap').title = 'Speech output is not supported in this browser'; }
// //   else synth.onvoiceschanged = () => { };   // voices load lazily in Chrome; getVoices() is re-read on each speak()
// //   startBtn.addEventListener('click', startListening);
// //   stopBtn.addEventListener('click', stopAll);
// //   orb.addEventListener('click', () => (stage.dataset.state === 'listening' ? stopAll() : startListening()));
// //   $('#textForm').addEventListener('submit', (e) => { e.preventDefault(); const i = $('#textCmd'); const v = i.value.trim(); if (!v) { Toast.show('Type a command first.', 'warning'); return; } i.value = ''; if (synth) synth.cancel(); clearTimeout(navTimer); handle(v); });
// //   $('#cmdChips').addEventListener('click', (e) => { const b = e.target.closest('[data-cmd]'); if (b) { if (synth) synth.cancel(); clearTimeout(navTimer); handle(b.dataset.cmd); } });
// //   langSel.addEventListener('change', () => { if (!langSel.value.startsWith('en')) Toast.show('Speech input will be recognised in this language, English commands are recommended for reliable medicine identification.', 'info', 5500); });
// //   window.addEventListener('beforeunload', () => { if (synth) synth.cancel(); });
// //   setState('idle'); showTranscript('', '');
// //   addLog('bot', '<p>Hi! Try saying <strong>“Search for paracetamol”</strong>, <strong>“Show my orders”</strong>, <strong>“Open medicine search”</strong> or <strong>“Upload my prescription”</strong>.</p><p class="text-sm text-muted">I’m your AI pharmacy assistant, not a doctor.</p>');



// //   const resumeParams = new URLSearchParams(
// //     window.location.search
// // );

// // if (
// //     resumeParams.get("resume") === "prescription"
// // ) {

// //     history.replaceState(
// //         null,
// //         "",
// //         window.location.pathname
// //     );

// //     addLog(
// //         "bot",
// //         "<p>Checking your updated prescription " +
// //         "and checkout requirements...</p>"
// //     );

// //     setTimeout(() => {

// //         handle("Recheck checkout");

// //     }, 300);

// // }


// // });



// /* Local AI Voice Assistant — Faster Whisper + Agent Backend */

// App.page('voice-assistant', () => {

//     const synth = window.speechSynthesis;

//     const supported = Boolean(
//         window.MediaRecorder &&
//         navigator.mediaDevices &&
//         navigator.mediaDevices.getUserMedia
//     );

//     const stage = $('#voiceStage');
//     const orb = $('#orb');
//     const startBtn = $('#startBtn');
//     const stopBtn = $('#stopBtn');
//     const langSel = $('#lang');
//     const speakChk = $('#speakOn');
//     const tEl = $('#transcript');
//     const log = $('#voiceLog');
//     const status = $('#voiceStatus');
//     const textInput = $('#textCmd');

//     let recorder = null;
//     let stream = null;
//     let chunks = [];
//     let recordingTimer = null;
//     let commandInProgress = false;
//     let audioBusy = false;
//     let starting = false;
//     let speechVersion = 0;

//     const STATES = {

//         idle: [
//             'Ready',
//             'Tap the microphone and speak'
//         ],

//         listening: [
//             'Listening…',
//             'Speak your command and press Stop when finished'
//         ],

//         transcribing: [
//             'Recognising speech…',
//             'Local Whisper AI is processing your recording'
//         ],

//         processing: [
//             'Thinking…',
//             'The pharmacy agents are processing your command'
//         ],

//         speaking: [
//             'Speaking…',
//             'Tap Stop to interrupt'
//         ]
//     };

//     function setState(s, sub) {

//         stage.dataset.state = s;

//         $('#stateLabel').textContent = STATES[s][0];

//         $('#stateSub').textContent =
//             sub || STATES[s][1];

//         status.textContent = STATES[s][0];

//         startBtn.disabled =
//             !supported ||
//             starting ||
//             audioBusy ||
//             commandInProgress ||
//             s !== 'idle';

//         stopBtn.disabled =
//             !['listening', 'speaking'].includes(s);

//         orb.disabled =
//             !supported ||
//             starting ||
//             (
//                 s !== 'idle' &&
//                 s !== 'listening'
//             );

//         orb.setAttribute(
//             'aria-label',
//             s === 'listening'
//                 ? 'Stop listening'
//                 : 'Start listening'
//         );
//     }

//     function showTranscript(text) {

//         tEl.innerHTML = `
//             <small>You said</small>
//             <span>
//                 ${
//                     text
//                     ? esc(text)
//                     : 'Your words will appear here…'
//                 }
//             </span>
//         `;
//     }

//     function addLog(role, html, plain) {

//         const el = document.createElement('div');

//         el.className = 'msg ' + role;

//         el.innerHTML = `
//             <span class="avatar">
//                 ${
//                     role === 'bot'
//                     ? '<i class="fa-solid fa-robot"></i>'
//                     : '<i class="fa-solid fa-user"></i>'
//                 }
//             </span>

//             <div class="bubble">
//                 ${plain ? `<p>${esc(plain)}</p>` : html}
//                 <time>${Util.time()}</time>
//             </div>
//         `;

//         log.appendChild(el);

//         log.scrollTop = log.scrollHeight;
//     }

//     function cancelSpeech() {

//         speechVersion++;

//         if (synth) {
//             synth.cancel();
//         }
//     }

//     function speak(text) {

//         if (!synth || !speakChk.checked || !text) {

//             setState('idle');

//             return;
//         }

//         cancelSpeech();

//         const version = speechVersion;

//         const utterance =
//             new SpeechSynthesisUtterance(text);

//         utterance.lang = 'en-IN';

//         utterance.rate = 1;

//         const voices = synth.getVoices();

//         const voice =
//             voices.find(v => v.lang === 'en-IN') ||
//             voices.find(v => v.lang.startsWith('en'));

//         if (voice) {
//             utterance.voice = voice;
//         }

//         setState('speaking');

//         utterance.onend = utterance.onerror = () => {

//             if (version === speechVersion) {
//                 setState('idle');
//             }
//         };

//         synth.speak(utterance);
//     }

//     /* Shared pharmacy agent connection */

//     async function handle(text) {

//         text = String(text || '').trim();

//         if (
//             !text ||
//             commandInProgress ||
//             audioBusy ||
//             starting ||
//             recorder
//         ) {
//             return;
//         }

//         cancelSpeech();

//         commandInProgress = true;

//         let speech = '';

//         try {

//             showTranscript(text);

//             addLog('user', '', text);

//             setState('processing');

//             const result = await Assistant.respond(
//                 text,
//                 { voice: true }
//             );

//             addLog('bot', result.html);

//             speech = result.speech;

//         } catch (error) {

//             console.error(error);

//             addLog(
//                 'bot',
//                 '<p>Unable to process your command. ' +
//                 'Please check your cart before retrying.</p>'
//             );

//         } finally {

//             commandInProgress = false;
//         }

//         speak(speech);
//     }

//     /* Release microphone resources */

//     function releaseMicrophone() {

//         clearTimeout(recordingTimer);

//         recordingTimer = null;

//         if (stream) {

//             stream.getTracks().forEach(track => {
//                 track.stop();
//             });

//             stream = null;
//         }
//     }

//     /* Local Whisper transcription */

//     async function transcribe(blob) {

//         audioBusy = true;

//         setState('transcribing');

//         try {

//             if (!blob.size) {
//                 throw new Error('No audio was recorded.');
//             }

//             if (blob.size > 5 * 1024 * 1024) {

//                 throw new Error(
//                     'Recording exceeds the 5 MB limit.'
//                 );
//             }

//             const mime = blob.type.split(';')[0];

//             const extension =
//                 mime === 'audio/mp4' ? 'm4a' :
//                 mime === 'audio/ogg' ? 'ogg' :
//                 'webm';

//             const form = new FormData();

//             form.append(
//                 'audio',
//                 blob,
//                 `voice.${extension}`
//             );

//             form.append(
//                 'language',
//                 langSel.value.split('-')[0]
//             );

//             const response = await fetch(
//                 '/api/voice/transcribe',
//                 {
//                     method: 'POST',
//                     credentials: 'same-origin',
//                     body: form
//                 }
//             );

//             if (response.status === 401) {

//                 window.location.href = '/user/login';

//                 return;
//             }

//             const data = await response.json();

//             if (!response.ok) {

//                 throw new Error(
//                     typeof data.detail === 'string'
//                     ? data.detail
//                     : 'Speech recognition failed.'
//                 );
//             }

//             const text = String(
//                 data.text || ''
//             ).trim();

//             if (!text) {

//                 Toast.show(
//                     'No speech detected. Please try again.',
//                     'warning'
//                 );

//                 return;
//             }

//             showTranscript(text);

//             // Review recognised medicine names and quantities
//             // before sending a command to the pharmacy agents.

//             textInput.value = text;

//             addLog(
//                 'bot',
//                 '<p>Voice recognised successfully. ' +
//                 'Review the command in the text box and ' +
//                 'press Send to continue.</p>'
//             );

//             Toast.show(
//                 'Voice recognised. Review and send your command.',
//                 'success'
//             );

//             textInput.focus();

//         } catch (error) {

//             Toast.show(
//                 error.message || 'Unable to recognise speech.',
//                 'error'
//             );

//         } finally {

//             audioBusy = false;

//             setState(
//                 'idle',
//                 textInput.value
//                     ? 'Review the recognised command and press Send'
//                     : undefined
//             );
//         }
//     }

//     /* Browser microphone recording */

//     async function startListening() {

//         if (
//             !supported ||
//             starting ||
//             recorder ||
//             audioBusy ||
//             commandInProgress
//         ) {
//             return;
//         }

//         starting = true;

//         cancelSpeech();

//         setState('idle', 'Requesting microphone access…');

//         try {

//             stream = await navigator.mediaDevices.getUserMedia({

//                 audio: {
//                     echoCancellation: true,
//                     noiseSuppression: true,
//                     autoGainControl: true
//                 }
//             });

//             const formats = [
//                 'audio/webm;codecs=opus',
//                 'audio/webm',
//                 'audio/ogg;codecs=opus',
//                 'audio/mp4'
//             ];

//             const mimeType = formats.find(type =>
//                 MediaRecorder.isTypeSupported(type)
//             );

//             if (!mimeType) {

//                 throw new Error(
//                     'No supported recording format was found.'
//                 );
//             }

//             chunks = [];

//             recorder = new MediaRecorder(
//                 stream,
//                 { mimeType }
//             );

//             const currentRecorder = recorder;

//             let recordingFailed = false;

//             currentRecorder.ondataavailable = event => {

//                 if (event.data.size > 0) {
//                     chunks.push(event.data);
//                 }
//             };

//             currentRecorder.onstop = async () => {

//                 const blob = new Blob(
//                     chunks,
//                     { type: currentRecorder.mimeType }
//                 );

//                 chunks = [];

//                 recorder = null;

//                 releaseMicrophone();

//                 if (recordingFailed) {

//                     setState('idle');

//                     return;
//                 }

//                 await transcribe(blob);
//             };

//             currentRecorder.onerror = () => {

//                 recordingFailed = true;

//                 Toast.show(
//                     'Microphone recording failed.',
//                     'error'
//                 );

//                 releaseMicrophone();

//                 recorder = null;

//                 setState('idle');
//             };

//             currentRecorder.start(250);

//             starting = false;

//             showTranscript('');

//             setState('listening');

//             // Keep recordings below the backend's 30-second limit.

//             recordingTimer = setTimeout(() => {

//                 stopRecording();

//             }, 25000);

//         } catch (error) {

//             recorder = null;

//             releaseMicrophone();

//             starting = false;

//             setState('idle');

//             Toast.show(

//                 error.name === 'NotAllowedError'

//                     ? 'Please allow microphone access.'

//                     : error.message ||
//                       'Unable to access the microphone.',

//                 'error'
//             );
//         }
//     }

//     function stopRecording() {

//         clearTimeout(recordingTimer);

//         if (
//             recorder &&
//             recorder.state === 'recording'
//         ) {

//             recorder.stop();

//             setState('transcribing');
//         }
//     }

//     function stopAll() {

//         if (recorder) {

//             stopRecording();

//             return;
//         }

//         if (audioBusy || commandInProgress || starting) {
//             return;
//         }

//         cancelSpeech();

//         setState('idle');
//     }

//     /* Interactive agent buttons */

//     log.addEventListener('click', event => {

//         const button = event.target.closest(
//             '[data-agent-reply]'
//         );

//         if (
//             !button ||
//             commandInProgress ||
//             audioBusy ||
//             starting ||
//             recorder
//         ) {
//             return;
//         }

//         if (
//             button.closest('.msg') !== log.lastElementChild
//         ) {
//             return;
//         }

//         const options = button.closest('.agent-options');

//         if (options) {

//             options.querySelectorAll('button')
//                 .forEach(btn => {
//                     btn.disabled = true;
//                 });
//         }

//         handle(button.dataset.agentReply);
//     });

//     /* Interface controls */

//     startBtn.addEventListener(
//         'click',
//         startListening
//     );

//     stopBtn.addEventListener(
//         'click',
//         stopAll
//     );

//     orb.addEventListener('click', () => {

//         if (recorder) {

//             stopRecording();

//         } else {

//             startListening();
//         }
//     });

//     $('#textForm').addEventListener('submit', event => {

//         event.preventDefault();

//         if (
//             commandInProgress ||
//             audioBusy ||
//             starting ||
//             recorder
//         ) {
//             return;
//         }

//         const text = textInput.value.trim();

//         if (!text) {

//             Toast.show(
//                 'Enter or record a command first.',
//                 'warning'
//             );

//             return;
//         }

//         textInput.value = '';

//         handle(text);
//     });

//     $('#cmdChips').addEventListener('click', event => {

//         const button = event.target.closest('[data-cmd]');

//         if (button) {

//             handle(button.dataset.cmd);
//         }
//     });

//     if (!supported) {

//         $('#compat').hidden = false;

//         $('#compat').textContent =
//             'Microphone recording is unavailable. ' +
//             'Use localhost or HTTPS, or type your command.';
//     }

//     if (!synth) {

//         speakChk.checked = false;

//         speakChk.disabled = true;
//     }

//     window.addEventListener('beforeunload', () => {

//         if (recorder) {

//             recorder.onstop = null;

//             if (recorder.state === 'recording') {
//                 recorder.stop();
//             }
//         }

//         releaseMicrophone();

//         cancelSpeech();
//     });

//     setState('idle');

//     showTranscript('');

//     addLog(
//         'bot',
//         '<p>Hello! I am your local AI voice pharmacy assistant.</p>' +
//         '<p>Record a command, review the recognised text ' +
//         'and press Send.</p>' +
//         '<p>Try saying “Show my cart” or “Checkout”.</p>'
//     );

//     /* Resume checkout after prescription upload */

//     const resumeParams = new URLSearchParams(
//         window.location.search
//     );

//     if (
//         resumeParams.get('resume') === 'prescription'
//     ) {

//         history.replaceState(
//             null,
//             '',
//             window.location.pathname
//         );

//         addLog(
//             'bot',
//             '<p>Checking your updated prescription ' +
//             'and checkout requirements...</p>'
//         );

//         handle('Recheck checkout');
//     }
// });




/* Local Hands-Free AI Voice Assistant */

App.page('voice-assistant', () => {

    const stage = $('#voiceStage');
    const orb = $('#orb');
    const start = $('#startBtn');
    const stop = $('#stopBtn');
    const lang = $('#lang');
    const speakOn = $('#speakOn');
    const log = $('#voiceLog');
    const input = $('#textCmd');

    const AC =
        window.AudioContext ||
        window.webkitAudioContext;

    const synth = window.speechSynthesis;

    const supported = Boolean(
        AC && navigator.mediaDevices?.getUserMedia
    );

    let active = false;
    let busy = false;
    let session = 0;
    let capture = null;
    let speaking = false;
    let request = null;

    const meter = document.createElement('meter');

    meter.min = 0;
    meter.max = 1;
    meter.value = 0;
    meter.style.width = '160px';
    meter.style.margin = '10px auto';

    meter.setAttribute(
        'aria-label',
        'Microphone volume'
    );

    $('#transcript').before(meter);


    function state(s, label, sub = '') {

        stage.dataset.state = s;

        $('#stateLabel').textContent = label;
        $('#stateSub').textContent = sub;
        $('#voiceStatus').textContent = label;

        start.disabled =
            !supported || active || busy;

        stop.disabled =
            !active && !speaking;

        orb.disabled =
            !supported || (!active && busy);

        orb.setAttribute(
            'aria-label',
            active
                ? 'End conversation'
                : 'Start listening'
        );
    }


    function transcript(text, partial = false) {

        $('#transcript').innerHTML = `
            <small>
                ${
                    partial
                    ? 'Listening — provisional'
                    : 'You said'
                }
            </small>

            <span>
                ${esc(text || 'Your words will appear here…')}
            </span>
        `;
    }


    function add(role, html, plain) {

        const el = document.createElement('div');

        el.className = 'msg ' + role;

        el.innerHTML = `
            <span class="avatar">
                <i class="fa-solid fa-${
                    role === 'bot' ? 'robot' : 'user'
                }"></i>
            </span>

            <div class="bubble">
                ${plain ? `<p>${esc(plain)}</p>` : html}
                <time>${Util.time()}</time>
            </div>
        `;

        log.appendChild(el);

        log.scrollTop = log.scrollHeight;
    }


    function release(c) {

        if (!c) return;

        clearInterval(c.timer);

        c.node.onaudioprocess = null;

        c.stream.getTracks().forEach(track => {
            track.stop();
        });

        c.ctx.close().catch(() => {});

        meter.value = 0;

        if (capture === c) {
            capture = null;
        }
    }


    function end() {

        active = false;

        session++;


        release(capture);

        request?.abort();

        synth?.cancel();

        speaking = false;

        state(
            busy ? 'processing' : 'idle',
            busy
                ? 'Finishing submitted request…'
                : 'Ready',
            'Tap Start to begin a new conversation'
        );
    }


    function wav(c) {

        const n = c.blocks.reduce(
            (a, b) => a + b.length,
            0
        );

        const buf = new ArrayBuffer(44 + n * 2);

        const v = new DataView(buf);

        const str = (offset, text) => {

            for (let i = 0; i < text.length; i++) {

                v.setUint8(
                    offset + i,
                    text.charCodeAt(i)
                );
            }
        };

        str(0, 'RIFF');

        v.setUint32(4, 36 + n * 2, true);

        str(8, 'WAVE');
        str(12, 'fmt ');

        v.setUint32(16, 16, true);
        v.setUint16(20, 1, true);
        v.setUint16(22, 1, true);

        v.setUint32(24, c.ctx.sampleRate, true);
        v.setUint32(28, c.ctx.sampleRate * 2, true);

        v.setUint16(32, 2, true);
        v.setUint16(34, 16, true);

        str(36, 'data');

        v.setUint32(40, n * 2, true);

        let offset = 44;

        for (const block of c.blocks) {

            for (const x of block) {

                v.setInt16(
                    offset,
                    Math.round(
                        Math.max(-1, Math.min(1, x)) * 32767
                    ),
                    true
                );

                offset += 2;
            }
        }

        return new Blob(
            [buf],
            { type: 'audio/wav' }
        );
    }


    async function recognize(blob, language) {

        const controller = new AbortController();

        request = controller;

        const timeout = setTimeout(
            () => controller.abort(),
            60000
        );

        try {

            const form = new FormData();

            form.append('audio', blob, 'voice.wav');

            form.append('language', language);

            const response = await fetch(
                '/api/voice/transcribe',
                {
                    method: 'POST',
                    credentials: 'same-origin',
                    body: form,
                    signal: controller.signal
                }
            );

            if (response.status === 401) {

                location.href = '/user/login';

                throw Error('Please sign in again.');
            }

            const data = await response.json();

            if (!response.ok) {

                throw Error(
                    typeof data.detail === 'string'
                        ? data.detail
                        : 'Transcription failed.'
                );
            }

            return String(data.text || '').trim();

        } finally {

            clearTimeout(timeout);

            if (request === controller) {
                request = null;
            }
        }
    }


        function say(text, id) {

        if (id !== session) return;

        if (!synth || !speakOn.checked || !text) {

            resume(id);

            return;
        }

        speaking = true;

        state(
            'speaking',
            'Speaking…',
            'Microphone paused'
        );

        const spokenText = String(text)
            .replace(/\*\*/g, '')
            .replace(/₹/g, ' rupees ')
            .replace(/https?:\/\/\S+/g, '')
            .trim();

        const utterance =
            new SpeechSynthesisUtterance(spokenText);

        const selectedLanguage = lang.value;

        utterance.lang = selectedLanguage;

        utterance.rate = 1.05;

        utterance.pitch = 1;

        const voices = synth.getVoices();

        const selectedVoice =

            voices.find(
                voice =>
                    voice.lang.toLowerCase() ===
                    selectedLanguage.toLowerCase()
            )

            ||

            voices.find(
                voice =>
                    voice.lang.startsWith(
                        selectedLanguage.split('-')[0]
                    )
            );

        if (selectedVoice) {

            utterance.voice = selectedVoice;
        }

        let completed = false;

        let watchdog;

        const done = () => {

            if (completed) return;

            completed = true;

            clearTimeout(watchdog);

            if (id !== session) return;

            speaking = false;

            resume(id);
        };

        utterance.onend = done;

        utterance.onerror = done;

        watchdog = setTimeout(() => {

            if (
                completed ||
                id !== session
            ) return;

            synth.cancel();

            done();

        }, Math.max(
            15000,
            spokenText.length * 100
        ));

        synth.speak(utterance);
    }



    function resume(id) {

        if (id !== session) return;

        if (active) {

            state(
                'idle',
                'Ready',
                'Listening again shortly…'
            );

            setTimeout(() => {

                if (
                    active &&
                    id === session &&
                    !capture &&
                    !busy &&
                    !speaking
                ) {

                    listen(id);
                }

            }, 400);

        } else {

            state('idle', 'Ready');
        }
    }


    async function send(text, id = session) {

        if (
            busy ||
            !text ||
            id !== session
        ) return;

        busy = true;

        input.value = '';

        transcript(text);

        add('user', '', text);

        state(
            'processing',
            'Thinking…',
            'Pharmacy agents are processing your command'
        );

        let answer = '';

        try {

            const result = await Assistant.respond(
                text,
                { voice: true }
            );

            add('bot', result.html);

            answer = result.speech;

                        if (
                result.action?.type === 'INITIATE_PAYMENT' ||
                result.action?.type === 'UPLOAD_PRESCRIPTION'
            ) {

                active = false;
            }

        } catch (error) {

            console.error(error);

            active = false;

            add(
                'bot',
                '<p>Request failed. Check your cart before retrying.</p>'
            );

        } finally {

            busy = false;
        }

        if (id === session) {

            say(answer, id);

        } else {

            state('idle', 'Ready');
        }
    }


        function command(text, id) {

        if (
            !text ||
            !text.trim() ||
            id !== session ||
            busy
        ) return;

        const clean = text
            .toLowerCase()
            .replace(/[’‘]/g, "'")
            .replace(/[.,!?;:]/g, ' ')
            .replace(/\b(please|kindly)\b/g, '')
            .replace(/\s+/g, ' ')
            .trim();

                const stopCommands = new Set([

            'stop listening',
            'end conversation',
            'stop conversation',
            'stop',

            // Hindi
            'सुनना बंद करो',
            'बातचीत बंद करो',
            'रुक जाओ',

            // Marathi
            'ऐकणे बंद करा',
            'बोलणे बंद करा',
            'थांबा',
            'संवाद बंद करा'

        ]);

        const stopText = clean
            .replace(/[।॥]/g, '')
            .trim();

        if (stopCommands.has(stopText)) {

            end();

            return;
        }

        const readOnlyCommands = [

            {
                pattern: /^(show|view|display|open) (me )?(my |the )?(cart|card)$/,
                command: 'Show my cart'
            },

            {
                pattern: /^what is (in|inside) (my |the )?cart$/,
                command: 'Show my cart'
            },

            {
                pattern: /^(what is|what's|tell me|show me|how much is) (my |the )?total( price| cost| amount| bill)?$/,
                command: 'How much is my total'
            },

            {
                pattern: /^(cart total|total price|total amount|total cost|total bill)$/,
                command: 'How much is my total'
            },

            {
                pattern: /^(how much|what) (do i have to|should i|do i need to) pay$/,
                command: 'How much is my total'
            },

            {
                pattern: /^(show|view|display) (me )?(my )?(orders|order history)$/,
                command: 'Show my orders'
            }

        ];

        const matchedCommand = readOnlyCommands.find(
            item => item.pattern.test(clean)
        );

        if (matchedCommand) {

            send(matchedCommand.command, id);

            return;
        }

        // Let the Supervisor Agent handle intent,
        // clarification and confirmation.

        send(text.trim(), id);
    }



    async function finish(c) {

        if (c.finishing) return;

        c.finishing = true;

        const blob = wav(c);

        release(c);

        if (c.partial) {

            await c.partial;
        }

        if (
            !active ||
            c.id !== session
        ) return;

        state(
            'transcribing',
            'Recognising speech…',
            'Local Whisper is processing your command'
        );

        try {

            const text = await recognize(
                blob,
                c.language
            );

            if (
                !active ||
                c.id !== session
            ) return;

            if (!text) {

                resume(c.id);

                return;
            }

            transcript(text);

            command(text, c.id);

        } catch (error) {

            if (c.id === session) {

                end();

                Toast.show(
                    error.message,
                    'error'
                );
            }
        }
    }



    async function listen(id) {

        let stream;
        let ctx;

        try {

            stream =
                await navigator.mediaDevices.getUserMedia({

                    audio: {

                        echoCancellation: true,

                        noiseSuppression: true,

                        autoGainControl: true
                    }
                });

            if (
                !active ||
                id !== session
            ) {

                stream.getTracks().forEach(
                    track => track.stop()
                );

                return;
            }

            ctx = new AC({
                sampleRate: 16000
            });

            await ctx.resume();

            if (
                !active ||
                id !== session
            ) {

                stream.getTracks().forEach(
                    track => track.stop()
                );

                await ctx.close();

                return;
            }

            const source =
                ctx.createMediaStreamSource(stream);

            const node =
                ctx.createScriptProcessor(2048, 1, 1);

            const mute = ctx.createGain();

            mute.gain.value = 0;

            const c = {

                id,

                stream,

                ctx,

                node,

                blocks: [],

                started: performance.now(),

                lastVoice: 0,

voiced: 0,

noiseFloor: 0.004,

speechStarted: false,

speechStartedAt: 0,
                partial: null,

                lastPartial: 0,

                finishing: false,

                language: lang.value.split('-')[0]
            };

            capture = c;


            // Capture microphone samples

            node.onaudioprocess = event => {

                if (c.finishing) return;

                const block = new Float32Array(
                    event.inputBuffer.getChannelData(0)
                );

                c.blocks.push(block);

                const rms = Math.sqrt(

                    block.reduce(
                        (sum, x) => sum + x * x,
                        0
                    ) / block.length
                );

                meter.value = Math.min(
                    1,
                    rms * 8
                );

                                // Adaptive speech activity detection

                const now = performance.now();

                const threshold = Math.min(
                    0.045,
                    Math.max(
                        0.012,
                        c.noiseFloor * 3
                    )
                );

                if (rms > threshold) {

                    if (!c.speechStarted) {

                        c.speechStarted = true;

                        c.speechStartedAt = now;
                    }

                    c.lastVoice = now;

                    c.voiced +=
                        block.length / ctx.sampleRate;

                } else if (!c.speechStarted) {

                    c.noiseFloor =
                        c.noiseFloor * 0.95 +
                        rms * 0.05;
                }
            };

            source.connect(node);

            node.connect(mute);

            mute.connect(ctx.destination);

            transcript('');

            state(
                'listening',
                'Listening…',
                'Speak naturally; pause to send'
            );


                        // Automatic end-of-speech detection

            c.timer = setInterval(() => {

                if (c.finishing) return;

                const now = performance.now();

                const age = now - c.started;

                const silenceDuration =
                    now - c.lastVoice;

                const speechDuration =
                    c.speechStarted
                        ? now - c.speechStartedAt
                        : 0;

                // Submit after a natural speaking pause.

                if (
                    c.speechStarted &&
                    c.voiced >= 0.25 &&
                    silenceDuration >= 1200
                ) {

                    finish(c);

                    return;
                }

                // Limit long utterances.

                if (
                    c.speechStarted &&
                    speechDuration >= 15000
                ) {

                    finish(c);

                    return;
                }

                // Stop if the user does not speak.

                if (
                    !c.speechStarted &&
                    age >= 20000
                ) {

                    end();

                    return;
                }

                // Ignore prolonged accidental noise.

                if (age >= 25000) {

                    if (c.voiced >= 0.25) {

                        finish(c);

                    } else {

                        end();
                    }
                }

            }, 100);

        } catch (error) {

            stream?.getTracks().forEach(
                track => track.stop()
            );

            ctx?.close().catch(() => {});

            if (id === session) {

                end();

                Toast.show(
                    error.message,
                    'error'
                );
            }
        }
    }


    function begin() {

        if (
            active ||
            busy ||
            !supported
        ) return;

        active = true;

        const id = ++session;

        state(
            'listening',
            'Opening microphone…'
        );

        listen(id);
    }


    function manual(text) {

        if (busy) return;

        end();

        send(
            String(text || '').trim()
        );
    }


    // Microphone controls

    start.onclick = begin;

    stop.onclick = end;

    orb.onclick = () => {

        if (active) {

            end();

        } else {

            begin();
        }
    };


    // Manual text input

    $('#textForm').addEventListener(
        'submit',
        event => {

            event.preventDefault();

            manual(input.value);
        }
    );


    // Suggested commands

    $('#cmdChips').addEventListener(
        'click',
        event => {

            const button =
                event.target.closest('[data-cmd]');

            if (button) {

                manual(button.dataset.cmd);
            }
        }
    );


    // Interactive agent buttons

    log.addEventListener(
        'click',
        event => {

            const button =
                event.target.closest('[data-agent-reply]');

            if (
                button &&
                !busy &&
                button.closest('.msg') === log.lastElementChild
            ) {

                manual(button.dataset.agentReply);
            }
        }
    );


    // Release microphone when leaving the page

    window.addEventListener(
        'pagehide',
        end
    );


    // Browser compatibility

    if (!supported) {

        $('#compat').hidden = false;

        $('#compat').textContent =
            'Microphone unavailable. Use the text input.';
    }


    if (!synth) {

        speakOn.checked = false;

        speakOn.disabled = true;
    }





        async function restoreVoiceHistory() {

        try {

            const response = await fetch(
                '/api/chat/history',
                {
                    credentials: 'same-origin',
                    cache: 'no-store'
                }
            );

            if (!response.ok) {

                return false;
            }

            const data = await response.json();

            const messages = data.messages || [];

            if (!messages.length) {

                return false;
            }

            log.innerHTML = '';

            for (const message of messages) {

                if (
                    message.role === 'user' ||
                    message.role === 'bot'
                ) {

                    add(
                        message.role,
                        '',
                        message.content
                    );
                }
            }

            log.scrollTop = log.scrollHeight;

            return true;

        } catch (error) {

            console.error(
                'Voice history error:',
                error
            );

            return false;
        }
    }

        // Initial interface

    async function initializeVoice() {

    busy = true;

    state(
        'processing',
        'Loading conversation...'
    );

    transcript('');

    const resumeParams = new URLSearchParams(
        window.location.search
    );

    let paymentResumeFailed = false;

    if (resumeParams.get("resume") === "payment") {

        try {

            const orderId = Number(
                resumeParams.get("order_id")
            );

            if (
                !Number.isSafeInteger(orderId) ||
                orderId <= 0
            ) {
                throw new Error("Invalid order ID.");
            }

            const response = await fetch(
                "/api/chat/payment/resume",
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        order_id: orderId
                    })
                }
            );

            const result = await response.json();

            if (!response.ok) {

                throw new Error(
                    typeof result.detail === "string"
                        ? result.detail
                        : "Unable to confirm payment."
                );
            }

            history.replaceState(
                null,
                "",
                window.location.pathname
            );

        } catch (error) {

            console.error(
                "Voice payment resume error:",
                error
            );

            paymentResumeFailed = true;
        }
    }

    const restored = await restoreVoiceHistory();

    if (!restored) {

        add(
            'bot',
            '<p>Hello! I am your AI pharmacy assistant.</p>' +
            '<p>Tell me which medicines you need.</p>' +
            '<p>I will ask whenever clarification is required.</p>' +
            '<p>Say "Stop listening" to end the conversation.</p>'
        );
    }

    if (paymentResumeFailed) {

        add(
            'bot',
            '<p>Unable to restore payment confirmation. ' +
            'Please check My Orders or refresh this page.</p>'
        );
    }

    busy = false;

    state(
        'idle',
        'Ready',
        'Tap Start to begin hands-free conversation'
    );

    if (resumeParams.get("resume") === "prescription") {

        history.replaceState(
            null,
            "",
            window.location.pathname
        );

        manual('Recheck checkout');
    }
}
    initializeVoice();

});