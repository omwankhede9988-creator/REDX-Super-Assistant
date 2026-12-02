<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>REDX</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Noto+Sans+Devanagari:wght@400;500;600&display=swap" rel="stylesheet">

  <style>
    :root {
      --bg-main: #131314;
      --bg-surface: #1e1f20;
      --bg-surface-hover: #282a2c;
      --bg-user-bubble: #282a2c;
      --text-primary: #e3e3e3;
      --text-secondary: #a8abb0;
      --accent-red: #ff3b3b;
      --gemini-gradient: linear-gradient(90deg, #4285f4 0%, #9b72cb 45%, #d96570 75%, #ff6b6b 100%);
      --border-color: #333537;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      -webkit-tap-highlight-color: transparent;
      transform: none !important;
    }

    html, body {
      width: 100%;
      height: 100%;
      background-color: var(--bg-main);
      color: var(--text-primary);
      font-family: 'Noto Sans Devanagari', 'Inter', sans-serif;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }

    /* टॉप हेडर (Gemini जैसी स्टाइल में REDX) */
    .top-bar {
      height: 58px;
      padding: 0 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      background-color: var(--bg-main);
      border-bottom: 1px solid rgba(255, 255, 255, 0.05);
      flex-shrink: 0;
    }

    .brand-left {
      display: flex;
      align-items: center;
      gap: 8px;
    }

    .brand-name {
      font-size: 20px;
      font-weight: 600;
      letter-spacing: 0.4px;
      color: var(--text-primary);
    }

    .brand-tag {
      font-size: 11px;
      font-weight: 600;
      padding: 2px 7px;
      border-radius: 999px;
      background: rgba(255, 59, 59, 0.16);
      color: #ff6b6b;
      border: 1px solid rgba(255, 59, 59, 0.35);
    }

    .icon-btn {
      width: 38px;
      height: 38px;
      border-radius: 50%;
      border: none;
      background: transparent;
      color: var(--text-primary);
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
    }

    .icon-btn:active {
      background: var(--bg-surface-hover);
    }

    /* मुख्य चैट फ्रेम */
    .chat-frame {
      flex: 1;
      overflow-y: auto;
      padding: 18px 14px 24px;
      display: flex;
      flex-direction: column;
      gap: 22px;
      scroll-behavior: smooth;
    }

    /* वेलकम स्क्रीन */
    .welcome-box {
      margin: auto 0;
      padding: 8px 4px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }

    .welcome-title {
      font-size: 30px;
      font-weight: 600;
      line-height: 1.3;
      background: var(--gemini-gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    .welcome-sub {
      font-size: 20px;
      color: var(--text-secondary);
      margin-top: 4px;
      font-weight: 500;
    }

    .prompt-suggestions {
      display: flex;
      gap: 10px;
      overflow-x: auto;
      padding-bottom: 4px;
      scrollbar-width: none;
    }

    .prompt-suggestions::-webkit-scrollbar {
      display: none;
    }

    .suggestion-card {
      min-width: 150px;
      background: var(--bg-surface);
      border: 1px solid var(--border-color);
      border-radius: 16px;
      padding: 12px;
      font-size: 13px;
      line-height: 1.45;
      color: var(--text-primary);
      cursor: pointer;
      flex-shrink: 0;
    }

    .suggestion-card:active {
      background: var(--bg-surface-hover);
    }

    /* यूज़र मैसेज */
    .msg-user {
      align-self: flex-end;
      max-width: 85%;
      background: var(--bg-user-bubble);
      color: var(--text-primary);
      padding: 11px 16px;
      border-radius: 20px 20px 4px 20px;
      font-size: 15px;
      line-height: 1.55;
      white-space: pre-wrap;
      word-break: break-word;
    }

    /* REDX / AI मैसेज फ्रेम (Gemini जैसा लेआउट) */
    .msg-ai {
      align-self: flex-start;
      width: 100%;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .ai-top-row {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 600;
      color: var(--text-secondary);
    }

    .sparkle {
      font-size: 16px;
      background: var(--gemini-gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    .ai-content {
      font-size: 15.5px;
      line-height: 1.65;
      color: var(--text-primary);
      white-space: pre-wrap;
      word-break: break-word;
      padding-left: 2px;
    }

    /* हर रिस्पॉन्स के नीचे Gemini जैसे एक्शन बटन: Share, Copy, Speaker */
    .ai-toolbar {
      display: flex;
      align-items: center;
      gap: 6px;
      padding-left: 2px;
    }

    .action-chip {
      height: 32px;
      padding: 0 11px;
      border-radius: 999px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--text-secondary);
      font-family: inherit;
      font-size: 12.5px;
      font-weight: 500;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      cursor: pointer;
    }

    .action-chip:hover,
    .action-chip:active {
      background: var(--bg-surface);
      color: var(--text-primary);
      border-color: var(--border-color);
    }

    .action-chip.speaking {
      color: #ff6b6b;
      background: rgba(255, 59, 59, 0.14);
      border-color: rgba(255, 59, 59, 0.35);
    }

    /* निचला इनपुट पिल फ्रेम */
    .composer-wrap {
      padding: 8px 12px 14px;
      background: var(--bg-main);
      flex-shrink: 0;
    }

    .composer-pill {
      background: var(--bg-surface);
      border: 1px solid var(--border-color);
      border-radius: 28px;
      padding: 8px 10px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .attached-bar {
      display: none;
      align-items: center;
      justify-content: space-between;
      background: #131314;
      padding: 6px 12px;
      border-radius: 14px;
      font-size: 12.5px;
      color: var(--text-secondary);
    }

    .attached-bar.visible {
      display: flex;
    }

    .composer-row {
      display: flex;
      align-items: center;
      gap: 4px;
    }

    #promptBox {
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text-primary);
      font-family: inherit;
      font-size: 15px;
      line-height: 1.45;
      padding: 6px 8px;
      resize: none;
      max-height: 110px;
    }

    #promptBox::placeholder {
      color: var(--text-secondary);
    }

    .tool-btn {
      width: 38px;
      height: 38px;
      border-radius: 50%;
      border: none;
      background: transparent;
      color: var(--text-primary);
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      flex-shrink: 0;
    }

    .tool-btn:active {
      background: var(--bg-surface-hover);
    }

    .tool-btn.listening {
      background: rgba(255, 59, 59, 0.2);
      color: #ff6b6b;
    }

    .btn-send {
      background: var(--text-primary);
      color: #131314;
    }

    .btn-stop {
      background: var(--accent-red);
      color: #ffffff;
      display: none;
    }
  </style>
</head>
<body>

  <!-- टॉप बार -->
  <header class="top-bar">
    <div class="brand-left">
      <span class="brand-name">REDX</span>
      <span class="brand-tag">LIVE</span>
    </div>
    <button class="icon-btn" onclick="newChat()" title="नई चैट">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M12 5v14M5 12h14"/>
      </svg>
    </button>
  </header>

  <!-- चैट एरिया -->
  <main class="chat-frame" id="chatFrame">
    <div class="welcome-box" id="welcomeBox">
      <div>
        <div class="welcome-title">नमस्ते ओम,</div>
        <div class="welcome-sub">आज किस कहानी या काम पर आगे बढ़ना है?</div>
      </div>

      <div class="prompt-suggestions">
        <div class="suggestion-card" onclick="useSuggestion('मेरी कहानी की स्क्रिप्ट से सीन तैयार करो')">
          मेरी कहानी की स्क्रिप्ट से सीन तैयार करो
        </div>
        <div class="suggestion-card" onclick="useSuggestion('मेन कैरेक्टर की आवाज़ और लुक लॉक करने का नियम बनाओ')">
          मेन कैरेक्टर की आवाज़ और लुक लॉक करो
        </div>
        <div class="suggestion-card" onclick="useSuggestion('वीडियो और थंबनेल प्लान तैयार करो')">
          वीडियो और थंबनेल प्लान तैयार करो
        </div>
      </div>
    </div>
  </main>

  <!-- निचला इनपुट बार -->
  <footer class="composer-wrap">
    <div class="composer-pill">
      <div class="attached-bar" id="attachedBar">
        <span id="attachedName">कोई फ़ाइल नहीं</span>
        <span onclick="clearAttachment()" style="color:#ff6b6b; cursor:pointer; font-weight:600;">हटाएं</span>
      </div>

      <div class="composer-row">
        <input type="file" id="filePicker" accept="video/*,image/*,audio/*" style="display:none" onchange="onFilePicked(event)">

        <button class="tool-btn" onclick="document.getElementById('filePicker').click()" title="फ़ाइल जोड़ें">
          <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 5v14M5 12h14"/>
          </svg>
        </button>

        <textarea id="promptBox" rows="1" placeholder="REDX से पूछें या बोलें..." oninput="resizeBox(this)"></textarea>

        <button class="tool-btn" id="micButton" onclick="toggleVoiceInput()" title="बोलकर लिखें">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
            <path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v4M8 23h8"/>
          </svg>
        </button>

        <button class="tool-btn btn-send" id="sendButton" onclick="handleSend()" title="भेजें">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <path d="M5 12h14M12 5l7 7-7 7"/>
          </svg>
        </button>

        <button class="tool-btn btn-stop" id="stopButton" onclick="stopGenerating()" title="रोकें">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor">
            <rect x="6" y="6" width="12" height="12" rx="2"/>
          </svg>
        </button>
      </div>
    </div>
  </footer>

  <script>
    let currentFile = null;
    let replyTimer = null;
    let activeSpeakBtn = null;

    if (screen.orientation && screen.orientation.lock) {
      screen.orientation.lock('portrait').catch(() => {});
    }

    function resizeBox(el) {
      el.style.height = 'auto';
      el.style.height = Math.min(el.scrollHeight, 110) + 'px';
    }

    function onFilePicked(e) {
      const f = e.target.files[0];
      if (!f) return;
      currentFile = f;
      const mb = (f.size / (1024 * 1024)).toFixed(1);
      document.getElementById('attachedName').textContent = `${f.name} (${mb} MB)`;
      document.getElementById('attachedBar').classList.add('visible');
    }

    function clearAttachment() {
      currentFile = null;
      document.getElementById('filePicker').value = '';
      document.getElementById('attachedBar').classList.remove('visible');
    }

    function useSuggestion(text) {
      const box = document.getElementById('promptBox');
      box.value = text;
      resizeBox(box);
      handleSend();
    }

    function stopSpeech() {
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
      if (activeSpeakBtn) {
        activeSpeakBtn.classList.remove('speaking');
        activeSpeakBtn = null;
      }
    }

    function newChat() {
      stopGenerating();
      stopSpeech();
      clearAttachment();
      const frame = document.getElementById('chatFrame');
      const welcome = document.getElementById('welcomeBox');
      frame.innerHTML = '';
      welcome.style.display = 'flex';
      frame.appendChild(welcome);
    }

    function addUserBubble(text) {
      document.getElementById('welcomeBox').style.display = 'none';
      const frame = document.getElementById('chatFrame');
      const div = document.createElement('div');
      div.className = 'msg-user';
      div.textContent = text;
      frame.appendChild(div);
      frame.scrollTop = frame.scrollHeight;
    }

    function addAiFrame(text) {
      document.getElementById('welcomeBox').style.display = 'none';
      const frame = document.getElementById('chatFrame');
      const wrap = document.createElement('div');
      wrap.className = 'msg-ai';

      const textId = 'ai_txt_' + Date.now() + '_' + Math.floor(Math.random() * 1000);
      const speakId = 'spk_btn_' + textId;

      wrap.innerHTML = `
        <div class="ai-top-row">
          <span class="sparkle">✦</span>
          <span>REDX</span>
        </div>
        <div class="ai-content" id="${textId}">${escapeHtml(text)}</div>
        <div class="ai-toolbar">
          <button class="action-chip" onclick="copyReply('${textId}', this)" title="कॉपी करें">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="9" y="9" width="13" height="13" rx="2"/>
              <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
            </svg>
            <span>Copy</span>
          </button>

          <button class="action-chip" onclick="shareReply('${textId}')" title="शेयर करें">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="18" cy="5" r="3"/>
              <circle cx="6" cy="12" r="3"/>
              <circle cx="18" cy="19" r="3"/>
              <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/>
              <line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/>
            </svg>
            <span>Share</span>
          </button>

          <button class="action-chip" id="${speakId}" onclick="toggleSpeak('${textId}', this)" title="सुनाएं">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/>
              <path d="M15.54 8.46a5 5 0 0 1 0 7.07"/>
              <path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>
            </svg>
            <span>Listen</span>
          </button>
        </div>
      `;

      frame.appendChild(wrap);
      frame.scrollTop = frame.scrollHeight;
    }

    function escapeHtml(str) {
      return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');
    }

    function copyReply(id, btn) {
      const txt = document.getElementById(id).innerText;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).catch(() => {});
      }
      const label = btn.querySelector('span');
      const old = label.textContent;
      label.textContent = 'Copied';
      setTimeout(() => { label.textContent = old; }, 1200);
    }

    function shareReply(id) {
      const txt = document.getElementById(id).innerText;
      if (navigator.share) {
        navigator.share({ title: 'REDX', text: txt }).catch(() => {});
      } else if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).catch(() => {});
      }
    }

    function toggleSpeak(id, btn) {
      if (!('speechSynthesis' in window)) return;

      if (activeSpeakBtn === btn) {
        stopSpeech();
        return;
      }

      stopSpeech();
      const txt = document.getElementById(id).innerText;
      const utter = new SpeechSynthesisUtterance(txt);
      utter.lang = 'hi-IN';
      utter.onend = () => {
        btn.classList.remove('speaking');
        if (activeSpeakBtn === btn) activeSpeakBtn = null;
      };
      utter.onerror = () => {
        btn.classList.remove('speaking');
        if (activeSpeakBtn === btn) activeSpeakBtn = null;
      };

      activeSpeakBtn = btn;
      btn.classList.add('speaking');
      window.speechSynthesis.speak(utter);
    }

    function handleSend() {
      const box = document.getElementById('promptBox');
      const text = box.value.trim();
      if (!text && !currentFile) return;

      let shown = text;
      if (currentFile) {
        shown = `[फ़ाइल: ${currentFile.name}]\n${text}`;
      }

      addUserBubble(shown);
      box.value = '';
      box.style.height = 'auto';
      clearAttachment();

      document.getElementById('sendButton').style.display = 'none';
      document.getElementById('stopButton').style.display = 'flex';

      replyTimer = setTimeout(() => {
        addAiFrame('REDX का नया इन-चैट फ्रेम तैयार है—हर जवाब के नीचे Copy, Share और Listen बटन काम कर रहे हैं। अब आप बताएं कि अगला कौन-सा फीचर लॉजिक जोड़ना है?');
        stopGenerating();
      }, 700);
    }

    function stopGenerating() {
      clearTimeout(replyTimer);
      document.getElementById('sendButton').style.display = 'flex';
      document.getElementById('stopButton').style.display = 'none';
    }

    function toggleVoiceInput() {
      const micBtn = document.getElementById('micButton');
      const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SpeechRec) return;

      const rec = new SpeechRec();
      rec.lang = 'hi-IN';
      micBtn.classList.add('listening');

      rec.onresult = (event) => {
        const spoken = event.results[0][0].transcript;
        const box = document.getElementById('promptBox');
        box.value += (box.value ? ' ' : '') + spoken;
        resizeBox(box);
      };

      rec.onend = () => micBtn.classList.remove('listening');
      rec.onerror = () => micBtn.classList.remove('listening');
      rec.start();
    }
  </script>
</body>
</html>

