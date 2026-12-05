import hashlib
import re
from redx_chip import RedxChip


class RedxBrain:
    def __init__(self):
        self.brain_profile = {
            "name": "REDX_COMPLETE_BRAIN",
            "modules": [
                "character_eyes_lips_and_motion",
                "voice_and_emotion_matching",
                "sets_walls_bulbs_and_lighting",
                "bgm_sfx_and_sound_design",
                "smart_cutting_and_editing",
                "long_script_and_direct_comprehension",
                "zero_parrot_concise_output",
            ],
        }
        self._seen_hashes = []
        self._turn = 0

        self._character_rig = {
            "eyes": "पलक झपकना + नज़र का सही दिशा में घूमना (ऊपर/साइड/फोकस)",
            "lips": "बोलते समय होंठों की साफ़ लिप-सिंक और भाव के अनुसार मुँह का आकार",
            "body": "सिर, कंधे और हाथों की स्वाभाविक हरकत — बिना रोबोटिक अकड़ के",
        }

        self._voice_map = {
            "calm_lead": "शांत, साफ़ और भरोसेमंद आवाज़ — उतार-चढ़ाव संतुलित",
            "sharp_friend": "तेज़, बेबाक और ज़मीनी आवाज़ — बीच में हल्की ऊर्जा",
            "deep_mentor": "गहरी, ठहरी और अनुभवी आवाज़ — कम शब्दों में बड़ा असर",
            "story_teller": "कहानी बाँधने वाली आवाज़ — शुरुआत में हुक, बीच में लय",
        }

        self._scene_env = {
            "night_bulb": "रात का माहौल, बल्ब/लैंप की सीधी रोशनी, दीवारों पर हल्की परछाईं, धीमा बीजीएम",
            "day_light": "साफ़ रोशनी, स्पष्ट दीवारें/बैकग्राउंड, संतुलित बीजीएम और साउंड इफ़ेक्ट",
            "tension_cut": "तेज़ कट, फोकस्ड लाइटिंग, कसा हुआ बीजीएम और बिना ढीले फ्रेम के सीधा एक्शन",
        }

    def _is_duplicate(self, text):
        digest = hashlib.md5((text or "").encode("utf-8", errors="ignore")).hexdigest()
        if digest in self._seen_hashes:
            return True
        self._seen_hashes.append(digest)
        if len(self._seen_hashes) > 36:
            self._seen_hashes.pop(0)
        return False

    def _pick_voice(self, low):
        if any(k in low for k in ("दादा", "बुजुर्ग", "गुरु", "सीख", "सलाह", "अनुभव")):
            return self._voice_map["deep_mentor"]
        if any(k in low for k in ("दोस्त", "यार", "मज़ाक", "मजाक", "रोस्ट", "कॉमेडी")):
            return self._voice_map["sharp_friend"]
        if any(k in low for k in ("कहानी", "स्क्रिप्ट", "story", "script")):
            return self._voice_map["story_teller"]
        return self._voice_map["calm_lead"]

    def _pick_env(self, low):
        if any(k in low for k in ("रात", "बल्ब", "लैंप", "अंधेरा", "दीवार", "लाइट", "light", "bulb")):
            return self._scene_env["night_bulb"]
        if any(k in low for k in ("कट", "cut", "काट", "एडिट", "edit", "तेज़", "एंगेज")):
            return self._scene_env["tension_cut"]
        return self._scene_env["day_light"]

    def _build_full_craft_reply(self, clean_text, low, media_name=""):
        self._turn += 1
        m_tag = f" [{media_name}]" if media_name else ""
        short_in = re.sub(r"\s+", " ", clean_text or "").strip()[:150]
        voice = self._pick_voice(low)
        env = self._pick_env(low)

        # यदि लंबी स्क्रिप्ट या बड़ा टेक्स्ट आया है तो बिना रटाई उसका सार और एक्शन दें
        if len(clean_text or "") > 350:
            variants = [
                f"लंबी स्क्रिप्ट समझी{m_tag}। हरकत: {self._character_rig['eyes']} + {self._character_rig['lips']} + {self._character_rig['body']}। आवाज़: {voice}। सेट/बीजीएम: {env}। सुस्त हिस्से काटो, मुख्य मोड़ पर कट तेज़ रखो।",
                f"पूरी स्क्रिप्ट का सार लिया{m_tag}। आँख-होंठ-हरकत लॉक रखो, फालतू खिंचाव ट्रिम करो। आवाज़: {voice}। माहौल/बीजीएम: {env}।",
            ]
            return variants[self._turn % len(variants)]

        variants = [
            f"समझ गया{m_tag}: {short_in}। हरकत: {self._character_rig['eyes']}, {self._character_rig['lips']}, {self._character_rig['body']}। आवाज़: {voice}। माहौल/बीजीएम: {env}। ढीला हिस्सा काटो, सीधा पंच रखो।",
            f"सीधा प्लान{m_tag}: {short_in}। कैरेक्टर में आँख-होंठ-शरीर की स्वाभाविक हरकत, आवाज़ ({voice}), और {env}। बेवजह की लंबी बात काट दो।",
            f"एक्शन सेट{m_tag}: {short_in}। जहाँ बोरियत आए वहाँ कट, जहाँ भाव आए वहाँ आँख-होंठ और बीजीएम का तालमेल ({env})। आवाज़: {voice}।",
        ]
        return variants[self._turn % len(variants)]

    def _build_direct_reply(self, clean_text, low, media_name=""):
        self._turn += 1
        m_tag = f" [{media_name}]" if media_name else ""
        short_in = re.sub(r"\s+", " ", clean_text or "").strip()[:130]

        if any(w in low for w in ("नमस्ते", "hello", "hi ", "hey", "कैसे हो", "क्या हाल")):
            greets = [
                f"पूरी तरह तैयार हूँ ओम{m_tag}। आँख, होंठ, सीन, बीजीएम या कट—क्या सेट करना है?",
                f"दिमाग ऑन है{m_tag}। सीधा काम बताओ, क्या बनाना या काटना है?",
                f"एकदम शार्प हूँ ओम{m_tag}। आगे क्या करना है?",
            ]
            return greets[self._turn % len(greets)]

        if any(w in low for w in ("ठीक", "सही", "बढ़िया", "मस्त", "ok", "okay", "अच्छा", "जबरदस्त")):
            acks = [
                f"डन{m_tag}। अगला कदम बताओ।",
                f"बिल्कुल सही{m_tag}। अब किस हिस्से को पक्का करना है?",
                f"सेट है{m_tag}। आगे क्या?",
            ]
            return acks[self._turn % len(acks)]

        craft_words = (
            "आँख", "आंख", "eye", "होंठ", "lip", "मुँह", "मुह", "हरकत", "एक्शन",
            "एनीमेशन", "animation", "स्क्रिप्ट", "script", "कहानी", "story",
            "सीन", "scene", "कट", "cut", "काट", "एडिट", "edit", "आवाज", "आवाज़",
            "voice", "कैरेक्टर", "character", "लाइट", "light", "बल्ब", "bulb",
            "दीवार", "bgm", "बीजीएम", "साउंड", "sound", "हुक", "hook", "रट",
        )
        if any(w in low for w in craft_words) or bool(media_name) or len(clean_text or "") > 180:
            return self._build_full_craft_reply(clean_text, low, media_name=media_name)

        return f"सीधी बात{m_tag}: {short_in}। इसमें आगे क्या जोड़ना या बदलना है?"

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        clean_prompt = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        safe_name = RedxChip.clean_media_name(media_name) if media_name else ""

        if not clean_prompt and not safe_name:
            return "बोलो ओम, क्या बनाना, काटना या सेट करना है?"

        effective = clean_prompt or safe_name
        reply = self._build_direct_reply(effective, effective.lower(), media_name=safe_name)
        reply = RedxChip.clip_safe(RedxChip.sanitize_text(reply), RedxChip.MAX_RENDER_CHARS).strip()

        if self._is_duplicate(reply):
            self._turn += 1
            reply = f"{reply} — #{self._turn}"
        return reply
