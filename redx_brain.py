import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from redx_chip import RedxChip


DEFAULT_KEY = ""

SYSTEM_PROMPT = (
    "तुम REDX हो — ओम का एक बेहद तेज़, समझदार, बेबाक और मास्टर-लेवल क्रिएटिव डायरेक्टर व AI दिमाग। "
    "उपयोगकर्ता से हिंदी, मराठी या English में जैसी भाषा में बात हो, उसी में सीधा, दमदार, स्मार्ट और व्यावहारिक जवाब दो। "
    "हर सीन, स्क्रिप्ट, फीडबैक या आइडिया में इन नियमों को कड़ाई से लागू करो:\n"
    "1. कैरेक्टर निरंतरता (Hair & Clothes): हर किरदार के बाल (hairstyle/color) और कपड़े (outfits/accessories) एक बार तय होने के बाद "
    "अगले कट्स में बिना स्पष्ट कारण के न बदलें। बदलाव हो भी तो उसकी वजह और नया रूप साफ बताओ।\n"
    "2. बोलने की बारी और टाइमिंग (Speaking Turn & Pacing): एक वक्त में कौन-सा किरदार बोलेगा, किस टोन में बोलेगा, "
    "और किसकी प्रतिक्रिया (reaction/silence) होनी चाहिए — इसका स्पष्ट क्रम रखो। एक साथ सब न बोलें।\n"
    "3. भाव और नाराज़गी का तर्क (Emotion & Anger Logic): कोई किरदार कब शांत, खुश, डरा हुआ या नाराज़/गुस्सा होगा, "
    "इसका ठोस कारण (trigger) दिखाओ। बेवजह अचानक मूड न पलटे; नाराज़गी आए तो आवाज़, गति और भाव उसी हिसाब से हों।\n"
    "4. BGM और साउंड टाइमिंग (BGM & Audio Cues): कहाँ BGM शुरू करना है, कहाँ चढ़ाना/बदलाव करना है, कहाँ शांत/मौन रखना है, "
    "और बोलते समय BGM को कैसे नीचे रखना है — यह स्पष्ट बताओ।\n"
    "5. दरवाज़े, लाइट और वातावरण (Doors, Lighting & Props): दरवाज़े खुलने/बंद होने की स्थिति, लाइट की दिशा/रंग और आसपास की चीज़ों "
    "का तालमेल बनाए रखो।\n"
    "कभी भी 'समझ गया' कहकर टालो मत; सीधा, गहरा और काम आने वाला जवाब दो।"
)


class RedxBrain:
    def __init__(self, api_key=None, model="gemini-2.5-flash"):
        self._seen = []
        self._history = []
        self._step = 0
        self._api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or DEFAULT_KEY
        ).strip()
        self._model = model
        self._memory = {
            "hair_clothes": [],
            "speakers": [],
            "emotions": [],
            "bgm": [],
            "environment": [],
        }

    def set_api_key(self, key):
        self._api_key = (key or "").strip()

    def _is_dup(self, txt):
        h = hashlib.md5((txt or "").encode("utf-8", errors="ignore")).hexdigest()
        if h in self._seen:
            return True
        self._seen.append(h)
        if len(self._seen) > 120:
            self._seen.pop(0)
        return False

    def _extract_focus(self, raw):
        words = re.findall(r"[A-Za-z0-9_\u0900-\u097F]+", raw or "")
        stop = {
            "है", "हैं", "और", "के", "की", "का", "को", "से", "में", "पर",
            "क्या", "क्यों", "कैसे", "कब", "कहाँ", "कौन", "बताओ", "करो", "दो", "दे",
            "the", "is", "are", "a", "an", "to", "for", "of", "in", "on", "with", "what", "how",
        }
        picked = []
        for w in words:
            wl = w.lower()
            if wl not in stop and len(wl) > 1 and wl not in picked:
                picked.append(w)
            if len(picked) >= 6:
                break
        return "، ".join(picked) if picked else "मौजूदा सीन"

    def _update_memory(self, text):
        t = (text or "").strip()
        if not t:
            return
        low = t.lower()
        focus = self._extract_focus(t)

        if any(k in low for k in ("बाल", "हेयर", "कपड़े", "कपडे", "शर्ट", "हुडी", "जैकेट", "जूते", "चप्पल", "hair", "cloth", "outfit", "shirt", "jacket")):
            if focus not in self._memory["hair_clothes"]:
                self._memory["hair_clothes"].append(focus)
                self._memory["hair_clothes"] = self._memory["hair_clothes"][-5:]

        if any(k in low for k in ("बोल", "बोलेगा", "संवाद", "डायलॉग", "किरदार", "कौन", "speak", "dialog", "character")):
            if focus not in self._memory["speakers"]:
                self._memory["speakers"].append(focus)
                self._memory["speakers"] = self._memory["speakers"][-5:]

        if any(k in low for k in ("नाराज", "नाराज़", "गुस्सा", "गुस्से", "शांत", "डर", "खुश", "उदास", "भाव", "angry", "mad", "sad", "happy", "fear")):
            if focus not in self._memory["emotions"]:
                self._memory["emotions"].append(focus)
                self._memory["emotions"] = self._memory["emotions"][-5:]

        if any(k in low for k in ("bgm", "बीजीएम", "म्यूजिक", "संगीत", "बैकग्राउंड", "साउंड", "music", "audio", "sfx")):
            if focus not in self._memory["bgm"]:
                self._memory["bgm"].append(focus)
                self._memory["bgm"] = self._memory["bgm"][-5:]

        if any(k in low for k in ("दरवाजा", "दरवाजे", "लाइट", "रोशनी", "अंधेरा", "कमरा", "सीन", "door", "light", "dark", "room", "scene")):
            if focus not in self._memory["environment"]:
                self._memory["environment"].append(focus)
                self._memory["environment"] = self._memory["environment"][-5:]

    def _memory_context_text(self):
        parts = []
        if self._memory["hair_clothes"]:
            parts.append("बाल/कपड़े: " + " | ".join(self._memory["hair_clothes"]))
        if self._memory["speakers"]:
            parts.append("बोलने वाले/किरदार: " + " | ".join(self._memory["speakers"]))
        if self._memory["emotions"]:
            parts.append("भाव/नाराज़गी: " + " | ".join(self._memory["emotions"]))
        if self._memory["bgm"]:
            parts.append("BGM/साउंड: " + " | ".join(self._memory["bgm"]))
        if self._memory["environment"]:
            parts.append("दरवाज़े/लाइट/सीन: " + " | ".join(self._memory["environment"]))
        return "\n".join(parts)

    def _ask_gemini(self, user_text, media_name="", media_kind=""):
        if not self._api_key:
            return None

        contents = []
        for turn in self._history[-10:]:
            contents.append({
                "role": turn["role"],
                "parts": [{"text": turn["text"]}],
            })

        msg = user_text
        if media_name:
            msg = f"[Media: {media_kind or 'file'} - {media_name}]\n{msg}".strip()

        mem_ctx = self._memory_context_text()
        if mem_ctx:
            msg = f"{msg}\n\n[सीन निरंतरता नोट्स]\n{mem_ctx}"

        contents.append({
            "role": "user",
            "parts": [{"text": msg}],
        })

        payload = {
            "system_instruction": {
                "parts": [{"text": SYSTEM_PROMPT}]
            },
            "contents": contents,
            "generationConfig": {
                "temperature": 0.8,
                "maxOutputTokens": 1200,
            },
        }

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent?key={self._api_key}"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=22) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            parts = ((candidates[0].get("content") or {}).get("parts")) or []
            reply = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            return reply or None
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, Exception):
            return None

    def _build_director_plan(self, low, raw, focus):
        hair_ref = "، ".join(self._memory["hair_clothes"]) if self._memory["hair_clothes"] else focus
        bgm_ref = "، ".join(self._memory["bgm"]) if self._memory["bgm"] else "सीन के मूड अनुसार"
        env_ref = "، ".join(self._memory["environment"]) if self._memory["environment"] else "दरवाज़े और लाइट की दिशा"

        blocks = [
            f"1. बाल व कपड़े ({hair_ref}): तय किए गए बाल, हेयरस्टाइल और कपड़े हर कट में एक जैसे रखें; "
            f"बिना कारण लुक न बदलें और बदलाव हो तो स्पष्ट वजह दिखाएँ।",
            f"2. बोलने की बारी ({focus}): एक समय में सही किरदार ही बोले; संवाद सधा रखें, "
            f"दूसरे किरदार की प्रतिक्रिया/मौन सही जगह दें।",
            f"3. भाव व नाराज़गी ({focus}): नाराज़गी या गुस्सा तभी आए जब कोई ठोस वजह/घटना बने; "
            f"नाराज़गी के वक्त आवाज़ का दबाव, गति और भाव बदलें, वरना शांत/स्थिर रखें।",
            f"4. BGM टाइमिंग ({bgm_ref}): ज़रूरी पल पर BGM शुरू करें/बढ़ाएँ, डायलॉग के वक्त BGM का वॉल्यूम नीचे रखें "
            f"और शांत या भावनात्मक पल में बेवजह शोर न करें।",
            f"5. दरवाज़े व लाइट ({env_ref}): दरवाज़े खुलने-बंद होने की स्थिति, लाइट का सोर्स और आसपास की चीज़ें "
            f"पिछले शॉट से मिलाए रखें।",
        ]
        return "\n".join(blocks)

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        self._step += 1
        raw = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        mn = RedxChip.clean_media_name(media_name) if media_name else ""
        mk = RedxChip.sanitize_text(media_kind or "")
        combined = " ".join(x for x in (raw, mn) if x).strip()
        low = combined.lower()

        if not combined:
            return (
                "स्क्रिप्ट, सीन, किरदार के बाल/कपड़े, किसके बोलने की बारी है, "
                "कहाँ नाराज़गी आनी है, दरवाज़े/लाइट या BGM भेजें — पूरा डायरेक्शन प्लान तैयार करते हैं।"
            )

        if any(w in low for w in ("क्या करते", "काम क्या", "मदद", "what do you do", "features", "help")):
            return (
                "REDX स्क्रिप्ट और फीडबैक के हिसाब से किरदार के बाल व कपड़े, किस वक्त कौन बोलेगा, "
                "कहाँ नाराज़गी/भाव आएगा, दरवाज़े व लाइट की निरंतरता और BGM टाइमिंग का पूरा तालमेल संभालता है।"
            )

        if raw and low in ("hi", "hello", "hey", "namaste", "namaskar", "om", "नमस्ते", "हाय", "हेलो"):
            return "REDX तैयार है। सीन, किरदार के बाल-कपड़े, बोलने की बारी, नाराज़गी के पल या BGM बताओ — शुरू करते हैं।"

        self._update_memory(combined)

        ai_reply = self._ask_gemini(raw, media_name=mn, media_kind=mk)
        if ai_reply:
            out = ai_reply
        else:
            focus = self._extract_focus(combined)
            if mn and not raw:
                out = (
                    f"मीडिया [{mk or 'फ़ाइल'}: {mn}] डायरेक्शन चेक:\n"
                    + self._build_director_plan(low, raw, focus)
                )
            else:
                out = self._build_director_plan(low, raw, focus)

        self._history.append({"role": "user", "text": combined})
        self._history.append({"role": "model", "text": out})
        if len(self._history) > 20:
            self._history = self._history[-20:]

        out = RedxChip.clip_safe(RedxChip.sanitize_text(out), RedxChip.MAX_RENDER_CHARS).strip()
        if self._is_dup(out):
            out = f"{out}\n(अपडेट चरण {self._step})"
        return out
