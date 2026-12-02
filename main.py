<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <title>REDX</title>
  <!-- हिंदी (Devanagari) के बॉक्स ☒ ठीक करने के लिए Google Font -->
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Noto+Sans+Devanagari:wght@400;500;600&display=swap" rel="stylesheet">
  
  <style>
    :root {
      --bg-main: #131314;
      --bg-surface: #1e1f20;
      --bg-surface-hover: #282a2c;
      --text-primary: #e3e3e3;
      --text-secondary: #9aa0a6;
      --accent-red: #ff3b3b;
      --accent-gradient: linear-gradient(135deg, #ff3b3b 0%, #ff8a8a 50%, #ffffff 100%);
      --border-color: #333537;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      -webkit-tap-highlight-color: transparent;
      /* रोटेशन या टेढ़ेपन को परमानेंट ब्लॉक करने के लिए */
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

    /* टॉप हेडर (बिल्कुल Gemini जैसा, ऊपर REDX लिखा हुआ) */
    .top-bar {
      height: 60px;
      padding: 0 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      background-color: var(--bg-main);
      z-index: 10;
    }

    .brand-dropdown {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 12px;
      border-radius: 12px;
      cursor: pointer;
    }

    .brand-title {
      font-size: 20px;
      font-weight: 600;
      letter-spacing: 0.5px;
      color: var(--text-primary);
    }

    .brand-badge {
      font-size: 11px;
      font-weight: 600;
      padding: 2px 7px;
      border-radius: 6px;
      background: rgba(255, 59, 59, 0.15);
      color: var(--accent-red);
      border: 1px solid rgba(255, 59, 59, 0.3);
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .icon-btn {
      width: 40px;
      height: 40px;
      border-radius: 50%;
      border: none;
      background: transparent;
      color: var(--text-primary);
      display: flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: background 0.2s;
    }

    .icon-btn:active {
      background: var(--bg-surface-hover);
    }

    /* बैकग्राउंड टास्क स्टेटस बार (जब ऐप बंद हो तब भी काम दिखे) */
    .bg-status-bar {
      display: none;
      margin: 0 16px 8px;
      padding: 8px 14px;
      background: var(--bg-surface);
      border-left: 3px solid var(--accent-red);
      border-radius: 8px;
      font-size: 13px;
      color: var(--text-secondary);
      align-items: center;
      justify-content: space-between;
    }

    .bg-status-bar.active {
      display: flex;
    }

    /* मुख्य चैट और वेलकम एरिया */
    .chat-container {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 20px;
      scroll-behavior: smooth;
    }

    /* Gemini जैसी वेलकम स्क्रीन */
    .welcome-screen {
      margin: auto 0;
      padding: 10px 8px;
      display: flex;
      flex-direction: column;
      gap: 24px;
    }

    .welcome-greeting h1 {
      font-size: 32px;
      font-weight: 600;
      line-height: 1.3;
      background: var(--accent-gradient);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    .welcome-greeting p {
      font-size: 22px;
      color: var(--text-secondary);
      margin-top: 4px;
      font-weight: 500;
    }

    /* फीचर चिप्स (आगे जोड़ने वाले सभी फीचर्स के लिए शॉर्टकट) */
    .chips-grid {
      display: flex;
      gap: 10px;
      overflow-x: auto;
      padding-bottom: 6px;
      scrollbar-width: none;
    }

    .chips-grid::-webkit-scrollbar {
      display: none;
    }

    .chip-card {
      min-width: 155px;
      background: var(--bg-surface);
      border: 1px solid var(--border-color);
      border-radius: 16px;
      padding: 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 12px;
      cursor: pointer;
    }

    .chip-card:active {
      background: var(--bg-surface-hover);
    }

    .chip-card span {
      font-size: 13.5px;
      line-height: 1.4;
      color: var(--text-primary);
    }

    .chip-icon {
      width: 32px;
      height: 32px;
      border-radius: 50%;
      background: #131314;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 16px;
    }

    /* चैट मैसेज बबल्स */
    .message {
      display: flex;
      flex-direction: column;
      max-width: 88%;
      line-height: 1.55;
      font-size: 15px;
    }

    .message.user {
      align-self: flex-end;
      background: var(--bg-surface-hover);
      color: var(--text-primary);
      padding: 12px 16px;
      border-radius: 20px 20px 4px 20px;
    }

    .message.ai {
      align-self: flex-start;
      gap: 8px;
      width: 100%;
      max-width: 100%;
    }

    .ai-header {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 600;
      color: var(--accent-red);
    }

    .ai-body {
      color: var(--text-primary);
      padding-left: 2px;
      white-space: pre-wrap;
    }

    .msg-actions {
      display: flex;
      gap: 8px;
      margin-top: 4px;
    }

    .mini-btn {
      background: transparent;
      border: 1px solid var(--border-color);
      color: var(--text-secondary);
      font-size: 12px;
      padding: 4px 10px;
      border-radius: 12px;
      cursor: pointer;
    }

    /* नीचे का पिल-शेप इनपुट बार (बिल्कुल Gemini जैसा) */
    .bottom-area {
      padding: 8px 14px 16px;
      background: var(--bg-main);
    }

    .input-pill {
      background: var(--bg-surface);
      border: 1px solid var(--border-color);
      border-radius: 28px;
      padding: 8px 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    .file-preview {
      display: none;
      padding: 6px 10px;
      background: #131314;
      border-radius: 12px;
      font-size: 12.5px;
      color: var(--text-secondary);
      align-items: center;
      justify-content: space-between;
    }

    .file-preview.show {
      display: flex;
    }

    .input-row {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    #promptInput {
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text-primary);
      font-family: inherit;
      font-size: 15px;
      padding: 6px 8px;
      resize: none;
      max-height: 110px;
    }

    #promptInput::placeholder {
      color: var(--text-secondary);
    }

    .pill-btn {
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

    .pill-btn:active {
      background: var(--bg-surface-hover);
    }

    .pill-btn.recording {
      background: rgba(255, 59, 59, 0.2);
      color: var(--accent-red);
    }

    .send-btn {
      background: var(--text-primary);
      color: #131314;
    }

    .stop-btn {
      background: var(--accent-red);
      color: #ffffff;
      display: none;
    }
  </style>
</head>
<body>

  <!-- टॉप बार -->
  <header class="top-bar">
    <div class="brand-dropdown">
      <span class="brand-title">REDX</span>
      <span class="brand-badge">PRO</span>
    </div>
    <div class="header-actions">
      <button class="icon-btn" onclick="resetChat()" title="नई चैट">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 5v14M5 12h14"/>
        </svg>
      </button>
    </div>
  </header>

  <!-- बैकग्राउंड रेंडरिंग/एडिटिंग स्टेटस -->
  <div class="bg-status-bar" id="bgStatusBar">
    <span id="bgStatusText">बैकग्राउंड प्रोसेस तैयार है...</span>
    <span style="color: #ff3b3b; font-weight: 600;">ACTIVE</span>
  </div>

  <!-- चैट एरिया -->
  <main class="chat-container" id="chatContainer">
    <div class="welcome-screen" id="welcomeScreen">
      <div class="welcome-greeting">
        <h1>नमस्ते ओम,</h1>
        <p>आज क्या बनाना या एडिट करना है?</p>
      </div>

      <!-- रेडीमेड फीचर शॉर्टकट्स -->
      <div class="chips-grid">
        <div class="chip-card" onclick="quickPrompt('नॉटी स्टाइल कॉमेडी एनिमेशन बनाओ (सेम कैरेक्टर वॉइस और कपड़ों के साथ)')">
          <div class="chip-icon">🎬</div>
          <span>नॉटी कॉमेडी एनिमेशन बनाओ</span>
        </div>
        <div class="chip-card" onclick="quickPrompt('गैलरी से 1-2 घंटे का लंबा वीडियो एडिट करो और बैकग्राउंड BGM लगाओ')">
          <div class="chip-icon">✂️</div>
          <span>लंबा वीडियो एडिट + BGM</span>
        </div>
        <div class="chip-card" onclick="quickPrompt('इस वीडियो के लिए हाई-क्लिक 3D कार्टून थंबनेल बनाओ')">
          <div class="chip-icon">🖼️</div>
          <span>3D कार्टून थंबनेल बनाओ</span>
        </div>
      </div>
    </div>
  </main>

  <!-- निचला पिल इनपुट बार -->
  <footer class="bottom-area">
    <div class="input-pill">
      <!-- चुनी गई फ़ाइल दिखाने के लिए -->
      <div class="file-preview" id="filePreview">
        <span id="fileName">कोई फ़ाइल नहीं</span>
        <span onclick="clearFile()" style="cursor:pointer; color:#ff3b3b;">✕ हटाएं</span>
      </div>

      <div class="input-row">
        <!-- छिपा हुआ फ़ाइल इनपुट (1-2 घंटे के वीडियो/ऑडियो के लिए) -->
        <input type="file" id="mediaInput" accept="video/*,image/*,audio/*" style="display:none" onchange="handleFileSelect(event)">
        
        <!-- + बटन -->
        <button class="pill-btn" onclick="document.getElementById('mediaInput').click()" title="वीडियो या फ़ोटो चुनें">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 5v14M5 12h14"/>
          </svg>
        </button>

        <!-- टेक्स्ट बॉक्स -->
        <textarea id="promptInput" rows="1" placeholder="REDX को निर्देश दें..." oninput="autoResize(this)"></textarea>

        <!-- MIC बटन -->
        <button class="pill-btn" id="micBtn" onclick="toggleMic()" title="बोलकर लिखें">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/>
            <path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v4M8 23h8"/>
          </svg>
        </button>

        <!-- SEND बटन -->
        <button class="pill-btn send-btn" id="sendBtn" onclick="sendMessage()" title="भेजें">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <path d="M5 12h14M12 5l7 7-7 7"/>
          </svg>
        </button>

        <!-- STOP बटन (प्रोसेसिंग के समय दिखेगा) -->
        <button class="pill-btn stop-btn" id="stopBtn" onclick="stopProcess()" title="रोकें">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
            <rect x="6" y="6" width="12" height="12" rx="2"/>
          </svg>
        </button>
      </div>
    </div>
  </footer>

  <script>
    let selectedFile = null;
    let isProcessing = false;
    let currentTimer = null;

    // स्क्रीन ओरिएंटेशन लॉक करने की कोशिश (ताकि स्क्रीन घूमे नहीं)
    if (screen.orientation && screen.orientation.lock) {
      screen.orientation.lock('portrait').catch(() => {});
    }

    function autoResize(el) {
      el.style.height = 'auto';
      el.style.height = Math.min(el.scrollHeight, 110) + 'px';
    }

    function handleFileSelect(event) {
      const file = event.target.files[0];
      if (!file) return;
      selectedFile = file;
      const sizeMB = (file.size / (1024 * 1024)).toFixed(1);
      document.getElementById('fileName').textContent = `📎 ${file.name} (${sizeMB} MB)`;
      document.getElementById('filePreview').classList.add('show');
    }

    function clearFile() {
      selectedFile = null;
      document.getElementById('mediaInput').value = '';
      document.getElementById('filePreview').classList.remove('show');
    }

    function quickPrompt(text) {
      const input = document.getElementById('promptInput');
      input.value = text;
      autoResize(input);
      sendMessage();
    }

    function resetChat() {
      stopProcess();
      const chat = document.getElementById('chatContainer');
      const welcome = document.getElementById('welcomeScreen');
      chat.innerHTML = '';
      welcome.style.display = 'flex';
      chat.appendChild(welcome);
      clearFile();
    }

    function appendMessage(role, text) {
      const welcome = document.getElementById('welcomeScreen');
      if (welcome) welcome.style.display = 'none';

      const chat = document.getElementById('chatContainer');
      const msgDiv = document.createElement('div');
      msgDiv.className = `message ${role}`;

      if (role === 'user') {
        msgDiv.textContent = text;
      } else {
        const id = 'msg_' + Date.now();
        msgDiv.innerHTML = `
          <div class="ai-header">✦ REDX</div>
          <div class="ai-body" id="${id}">${text}</div>
          <div class="msg-actions">
            <button class="mini-btn" onclick="copyText('${id}')">Copy</button>
          </div>
        `;
      }

      chat.appendChild(msgDiv);
      chat.scrollTop = chat.scrollHeight;
    }

    function copyText(elementId) {
      const text = document.getElementById(elementId).innerText;
      navigator.clipboard.writeText(text);
    }

    function sendMessage() {
      const input = document.getElementById('promptInput');
      const text = input.value.trim();
      if (!text && !selectedFile) return;

      let userDisplay = text;
      if (selectedFile) {
        userDisplay = `[फ़ाइल: ${selectedFile.name}]\n${text}`;
      }

      appendMessage('user', userDisplay);
      input.value = '';
      input.style.height = 'auto';

      // प्रोसेसिंग स्टेट चालू करें (Send छिपेगा, Stop दिखेगा)
      isProcessing = true;
      document.getElementById('sendBtn').style.display = 'none';
      document.getElementById('stopBtn').style.display = 'flex';

      // बैकग्राउंड स्टेटस बार दिखाएं
      const bgBar = document.getElementById('bgStatusBar');
      const bgText = document.getElementById('bgStatusText');
      bgBar.classList.add('active');
      bgText.textContent = selectedFile 
        ? `बैकग्राउंड में "${selectedFile.name}" प्रोसेस हो रहा है...` 
        : 'REDX कमांड तैयार कर रहा है...';

      clearFile();

      // डेमो रिस्पॉन्स (अगले स्टेप में यहाँ असली API/Engine जोड़ा जाएगा)
      currentTimer = setTimeout(() => {
        appendMessage('ai', 'REDX का मुख्य इंटरफ़ेस अब सेट है। आप बताएं कि सबसे पहले कौन-सा मॉड्यूल (एनिमेशन इंजन, बैकग्राउंड वीडियो एडिटर, या थंबनेल जेनरेटर) इसमें जोड़ना है?');
        stopProcess();
      }, 1000);
    }

    function stopProcess() {
      isProcessing = false;
      clearTimeout(currentTimer);
      document.getElementById('sendBtn').style.display = 'flex';
      document.getElementById('stopBtn').style.display = 'none';
      document.getElementById('bgStatusBar').classList.remove('active');
    }

    // वॉइस इनपुट (Mic)
    function toggleMic() {
      const micBtn = document.getElementById('micBtn');
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      
      if (!SpeechRecognition) {
        alert('इस ब्राउज़र/WebView में वॉइस टाइपिंग उपलब्ध नहीं है।');
        return;
      }

      const recognition = new SpeechRecognition();
      recognition.lang = 'hi-IN';
      micBtn.classList.add('recording');

      recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        const input = document.getElementById('promptInput');
        input.value += (input.value ? ' ' : '') + transcript;
        autoResize(input);
      };

      recognition.onend = () => micBtn.classList.remove('recording');
      recognition.onerror = () => micBtn.classList.remove('recording');
      recognition.start();
    }
  </script>
</body>
</html>

