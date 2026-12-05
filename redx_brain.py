import hashlib
import re
from redx_chip import RedxChip


class RedxBrain:
    def __init__(self):
        self.brain_identity = {
            "name": "REDX_OMNI_DIRECTOR_BRAIN",
            "scope": [
                "character_selection_and_voice_lock",
                "eyes_lips_hands_feet_footwear_and_injury",
                "walls_colors_rooms_and_props_cables",
                "lighting_bulbs_and_atmosphere",
                "bgm_sfx_and_voice_pacing",
                "smart_cutting_hook_and_retention",
                "thumbnail_and_visual_punch",
                "zero_repetition_direct_answers",
            ],
        }
        self._seen = []
        self._step = 0

        # 1. कैरेक्टर चयन व आवाज़ नियम
        self._characters_and_voices = {
            "lead_narrator": {
                "when": "मुख्य कहानी, शुरुआत का हुक, या स्थिति को स्पष्ट करने वाले काम पर",
                "voice": "साफ़, आत्मविश्वासी और नपी-तुली आवाज़ — शुरुआत में स्थिर, मुख्य मोड़ पर मज़बूत",
            },
            "sharp_buddy": {
                "when": "दोस्ताना बातचीत, तेज़ प्रतिक्रिया, हल्का व्यंग्य या ज़मीनी टिप्पणी वाले सीन पर",
                "voice": "बेबाक, तेज़ और स्वाभाविक आवाज़ — बिना बनावटीपन के सीधी ऊर्जा",
            },
            "wise_elder": {
                "when": "गंभीर सलाह, अनुभव, जीवन/काम की सीख या भावनात्मक मोड़ वाले सीन पर",
                "voice": "गहरी, ठहरी और अनुभवी आवाज़ — कम शब्दों में भारी ठहराव",
            },
            "tense_observer": {
                "when": "सस्पेंस, खतरे, जांच या किसी चीज़ के बिगड़ने/टूटने के सीन पर",
                "voice": "कसी हुई, सतर्क और नियंत्रित आवाज़ — अनावश्यक शोर से दूर",
            },
        }

        # 2. शरीर, आँख, होंठ, हाथ, पैर, चप्पल, चोट/टूटा हिस्सा व तार/प्रॉप्स
        self._body_and_props = {
            "eyes": "नज़र का फोकस, पलक झपकना, साइड/ऊपर देखना और भाव के अनुसार आँखों का खुलना-सिमटना",
            "lips": "डायलॉग की लय के साथ साफ़ लिप-सिंक, बोलने-रुकने का तालमेल और भाव के अनुसार होंठों का आकार",
            "hands_and_arms": "हाथों की स्वाभाविक मुद्रा, इशारे, किसी चीज़ को पकड़ना/छूना या तनाव/बचाव की हरकत",
            "feet_and_footwear": "चलने-रुकने की चाल, नंगे पैर या चप्पल/जूते की स्थिति और ज़मीन पर कदमों की लय",
            "injury_or_damage": "चोट, खरोंच या टूटे हुए हिस्से को सीन के मूड व कहानी की ज़रूरत के हिसाब से स्पष्ट व सटीक दिखाना",
            "walls_and_colors": "दीवारों का रंग, टेक्सचर और बैकग्राउंड टोन (हल्का, गहरा, गर्म या ठंडा) सीन के भाव के अनुसार",
            "wires_and_objects": "तार/केबल, टूटे पार्ट्स, औज़ार, कमरे की चीज़ें और आसपास के प्रॉप्स को कहानी से जोड़कर रखना",
        }

        # 3. लाइटिंग, बल्ब, BGM/SFX, थंबनेल और स्मार्ट कटिंग
        self._production_rules = {
            "lighting_and_bulbs": "दीवार, बल्ब/लैंप, खिड़की या सीन लाइटिंग और परछाईं का मूड के अनुसार तालमेल",
            "bgm_and_sfx": "कहानी की लय के हिसाब से BGM, कदमों/तार/टूटने/प्रभाव के SFX, और बेकार शोर की कटौती",
            "smart_editing": "सुस्त शुरुआत, दोहराव और अनावश्यक खिंचाव को काटकर हुक और रिटेंशन को ऊँचा रखना",
            "thumbnail_craft": "कम शब्दों का बोल्ड हुक, साफ़ विज़ुअल फ़ोकस, मज़बूत कंट्रास्ट और तुरंत ध्यान खींचने वाला फ्रेम",
        }

    def _is_dup(self, txt):
        h = hashlib.md5((txt or "").encode("utf-8", errors="ignore")).hexdigest()
        if h in self._seen:
            return True
        self._seen.append(h)
        if len(self._seen) > 64:
            self._seen.pop(0)
        return False

    def _select_character_block(self, low):
        if any(k in low for k in ("दादा", "बुजुर्ग", "गुरु", "सलाह", "अनुभव", "सीख", "समझा")):
            c = self._characters_and_voices["wise_elder"]
            return f"पात्र/आवाज़ ({c['when']}): {c['voice']}"
        if any(k in low for k in ("दोस्त", "यार", "मज़ाक", "मजाक", "रोस्ट", "कॉमेडी", "बात")):
            c = self._characters_and_voices["sharp_buddy"]
            return f"पात्र/आवाज़ ({c['when']}): {c['voice']}"
        if any(k in low for k in ("टूटा", "चोट", "खतरा", "तार", "वायर", "अंधेरा", "सस्पेंस", "टेंशन")):
            c = self._characters_and_voices["tense_observer"]
            return f"पात्र/आवाज़ ({c['when']}): {c['voice']}"
        c = self._characters_and_voices["lead_narrator"]
        return f"पात्र/आवाज़ ({c['when']}): {c['voice']}"

    def _select_visual_details(self, low):
        picked = [
            self._body_and_props["eyes"],
            self._body_and_props["lips"],
            self._body_and_props["hands_and_arms"],
        ]
        if any(k in low for k in ("पैर", "चप्पल", "जूता", "चल", "खड़ा", "foot", "feet", "shoe")):
            picked.append(self._body_and_props["feet_and_footwear"])
        if any(k in low for k in ("टूटा", "चोट", "दर्द", "खरोंच", "injury", "broken", "hurt")):
            picked.append(self._body_and_props["injury_or_damage"])
        if any(k in low for k in ("दीवार", "रंग", "कलर", "color", "wall", "बैकग्राउंड", "कमरा")):
            picked.append(self._body_and_props["walls_and_colors"])
        if any(k in low for k in ("तार", "वायर", "wire", "cable", "नट", "सामान", "चीज़", "prop")):
            picked.append(self._body_and_props["wires_and_objects"])
        if len(picked) < 5:
            picked.append(self._body_and_props["walls_and_colors"])
            picked.append(self._body_and_props["wires_and_objects"])
        return " | ".join(picked[:5])

    def _build_director_response(self, clean_text, low, media_name="", media_kind=""):
        self._step += 1
        m_tag = f" [{media_kind or 'मीडिया'}]" if media_name else ""
        short_in = re.sub(r"\s+", " ", clean_text or "").strip()[:180]
        char_line = self._select_character_block(low)
        vis_line = self._select_visual_details(low)

        if any(w in low for w in ("नमस्ते", "hello", "hi ", "hey", "कैसे हो", "क्या हाल")):
            greets = [
                f"पूरी तैयारी के साथ हाज़िर हूँ ओम{m_tag}। पात्र, आवाज़, दीवार-रंग, हरकत, BGM, कटिंग या थंबनेल—क्या सेट करना है?",
                f"REDX दिमाग हर डिटेल के साथ तैयार है{m_tag}। सीधा काम या सीन बताओ, तुरंत प्लान बनाते हैं।",
            ]
            return greets[self._step % len(greets)]

        if any(w in low for w in ("क्या-क्या", "क्या कर सकते", "काम क्या", "capabilities", "what can you do")):
            return (
                f"सब कुछ एक साथ{m_tag}: "
                f"{char_line} | "
                f"दृश्य व हरकत: {vis_line} | "
                f"लाइट व ध्वनि: {self._production_rules['lighting_and_bulbs']}; {self._production_rules['bgm_and_sfx']} | "
                f"एडिट व थंबनेल: {self._production_rules['smart_editing']}; {self._production_rules['thumbnail_craft']}"
            )

        if any(w in low for w in ("ठीक", "सही", "बढ़िया", "मस्त", "ok", "okay", "अच्छा", "जबरदस्त")):
            acks = [
                f"बढ़िया ओम{m_tag}। अगला सीन, बदलाव या कट बताओ।",
                f"सेट है{m_tag}। अब किस हिस्से को आगे बढ़ाना है?",
            ]
            return acks[self._step % len(acks)]

        if any(w in low for w in ("थंबनेल", "thumbnail", "ctr", "क्लिक")):
            return (
                f"थंबनेल ({short_in}){m_tag}: {self._production_rules['thumbnail_craft']} | "
                f"पात्र व दृश्य: {char_line} | {self._production_rules['lighting_and_bulbs']}"
            )

        if len(clean_text or "") > 320:
            return (
                f"लंबी स्क्रिप्ट का डायरेक्शन{m_tag}: "
                f"{char_line} | "
                f"हरकत व सेट: {vis_line} | "
                f"लाइट व BGM: {self._production_rules['lighting_and_bulbs']}; {self._production_rules['bgm_and_sfx']} | "
                f"कटिंग: {self._production_rules['smart_editing']}"
            )

        return (
            f"{short_in}{m_tag} — "
            f"{char_line} | "
            f"दृश्य व हरकत: {vis_line} | "
            f"लाइट व BGM: {self._production_rules['lighting_and_bulbs']}; {self._production_rules['bgm_and_sfx']} | "
            f"कटिंग व थंबनेल: {self._production_rules['smart_editing']}; {self._production_rules['thumbnail_craft']}"
        )

    def think(self, prompt="", media_path="", media_name="", media_kind=""):
        clean_prompt = RedxChip.clip_safe(RedxChip.sanitize_text(prompt or ""), RedxChip.MAX_INPUT_CHARS).strip()
        safe_name = RedxChip.clean_media_name(media_name) if media_name else ""

        if not clean_prompt and not safe_name:
            return "कोई सीन, स्क्रिप्ट, कैरेक्टर, लाइट या कटिंग का आइडिया बताओ ओम।"

        effective = clean_prompt or safe_name
        reply = self._build_director_response(effective, effective.lower(), media_name=safe_name, media_kind=media_kind)
        reply = RedxChip.clip_safe(RedxChip.sanitize_text(reply), RedxChip.MAX_RENDER_CHARS).strip()

        if self._is_dup(reply):
            self._step += 1
            reply = f"{reply} [{self._step}]"
        return reply
