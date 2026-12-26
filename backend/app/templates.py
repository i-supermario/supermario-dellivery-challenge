"""Every message the agent can send, in English, Hinglish (Roman), Hindi (Devanagari) and Tamil (Tamil script).

Replies only ever come from here, so the agent cannot invent a promise (refund, discount, free delivery).
"""

from datetime import date

LANGS = ("en", "hinglish", "hi", "ta")

SLOT_NAMES = {
    "en": {"morning": "morning (9am-12pm)", "afternoon": "afternoon (12-4pm)", "evening": "evening (4-8pm)"},
    "hinglish": {"morning": "subah (9-12)", "afternoon": "dopahar (12-4)", "evening": "shaam (4-8)"},
    "hi": {"morning": "सुबह (9-12)", "afternoon": "दोपहर (12-4)", "evening": "शाम (4-8)"},
    "ta": {"morning": "காலை (9-12)", "afternoon": "மதியம் (12-4)", "evening": "மாலை (4-8)"},
}

WEEKDAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "hinglish": ["Somvaar", "Mangalvaar", "Budhvaar", "Guruvaar", "Shukravaar", "Shanivaar", "Ravivaar"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "ta": ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"],
}

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "hinglish": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
}


def format_date(d: date, lang: str) -> str:
    return f"{WEEKDAYS[lang][d.weekday()]}, {d.day} {MONTHS[lang][d.month - 1]}"


T: dict[str, dict[str, str]] = {
    # ---- greeting (tone from brand config) --------------------------------
    "greet_friendly": {
        "en": "Hi {name}, this is Dellivery, delivering your {brand} order.",
        "hinglish": "Namaste {name}, main Dellivery se, aapke {brand} order ke baare mein.",
        "hi": "नमस्ते {name}! Dellivery से आपके {brand} ऑर्डर के बारे में मैसेज है।",
        "ta": "வணக்கம் {name}! நாங்கள் Dellivery-யிலிருந்து, உங்கள் {brand} ஆர்டர் பற்றி மெசேஜ் செய்கிறோம்.",
    },
    "greet_formal": {
        "en": "Hello {name}, this is Dellivery, writing about your {brand} order.",
        "hinglish": "Aadarniya {name}, Dellivery ki taraf se aapke {brand} order ke sambandh mein.",
        "hi": "नमस्ते {name} जी, हम Dellivery की ओर से आपके {brand} ऑर्डर के बारे में मैसेज कर रहे हैं।",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் குறித்து Dellivery-யிலிருந்து தொடர்பு கொள்கிறோம்.",
    },
    # ---- opening question per failure reason --------------------------------
    "q_CUSTOMER_NOT_REACHABLE": {
        "en": "Our courier could not reach you today. When should we deliver? You can pick today or up to 3 days ahead (not Sunday): morning, afternoon or evening.",
        "hinglish": "Hamara courier aaj aap tak nahi pahunch paaya. Kab deliver karein? Aaj se 3 din tak (Ravivaar nahi): subah, dopahar ya shaam.",
        "hi": "आज हमारा कूरियर आपसे मिल नहीं पाया। कब डिलीवर करें? आज या अगले 3 दिन में कभी भी (रविवार छोड़कर), सुबह, दोपहर या शाम।",
        "ta": "எங்கள் கூரியரால் இன்று உங்களைத் தொடர்பு கொள்ள முடியவில்லை. எப்போது டெலிவரி செய்யலாம்? இன்று அல்லது அடுத்த 3 நாட்களில் (ஞாயிறு தவிர) ஒரு நாளையும், காலை, மதியம் அல்லது மாலை நேரத்தையும் தேர்வு செய்யலாம்.",
    },
    "q_ADDRESS_ISSUE": {
        "en": "Our courier could not find your address. Please send your house/flat number and street, a nearby landmark, and the 6-digit pincode.",
        "hinglish": "Hamara courier aapka address nahi dhoondh paaya. Kripya ghar/flat number aur gali, paas ka landmark, aur 6 ankon ka pincode bhejiye.",
        "hi": "हमारा कूरियर आपका पता ढूँढ नहीं पाया। अपना मकान/फ़्लैट नंबर, गली, पास का कोई लैंडमार्क और 6 अंकों का पिनकोड भेज दीजिए।",
        "ta": "எங்கள் கூரியரால் உங்கள் முகவரியைக் கண்டுபிடிக்க முடியவில்லை. வீடு/பிளாட் எண், தெரு, அருகில் உள்ள லேண்ட்மார்க், 6 இலக்க பின்கோடு ஆகியவற்றை அனுப்புங்கள்.",
    },
    "q_FUTURE_DELIVERY_REQUESTED": {
        "en": "You asked us to deliver later. Which day and time suits you? Today to 3 days ahead (not Sunday): morning, afternoon or evening.",
        "hinglish": "Aapne baad mein delivery maangi thi. Kaunsa din aur samay theek rahega? Aaj se 3 din tak (Ravivaar nahi): subah, dopahar ya shaam.",
        "hi": "आपने बाद में डिलीवरी के लिए कहा था। कौन सा दिन और टाइम ठीक रहेगा? आज या अगले 3 दिन में (रविवार छोड़कर), सुबह, दोपहर या शाम।",
        "ta": "பின்னர் டெலிவரி செய்யச் சொன்னீர்கள். உங்களுக்கு எந்த நாள், எந்த நேரம் வசதி? இன்று அல்லது அடுத்த 3 நாட்களில் (ஞாயிறு தவிர): காலை, மதியம் அல்லது மாலை.",
    },
    "q_CUSTOMER_REFUSED": {
        "en": "Our courier noted that the order was not accepted. Do you still want it? We can deliver again on a day that suits you, or return it to the brand.",
        "hinglish": "Courier ne bataya ki order liya nahi gaya. Kya aapko abhi bhi chahiye? Hum aapke din par dobara deliver kar sakte hain, ya brand ko wapas bhej sakte hain.",
        "hi": "हमारे कूरियर ने बताया कि ऑर्डर लिया नहीं गया। क्या आपको ये अभी भी चाहिए? हम आपके बताए दिन फिर से डिलीवर कर सकते हैं, या ब्रांड को वापस भेज सकते हैं।",
        "ta": "ஆர்டர் ஏற்கப்படவில்லை என்று கூரியர் தெரிவித்தார். உங்களுக்கு இன்னும் வேண்டுமா? உங்களுக்கு வசதியான நாளில் மீண்டும் டெலிவரி செய்யலாம், அல்லது பிராண்டுக்குத் திருப்பி அனுப்பலாம்.",
    },
    "q_COD_NOT_READY": {
        "en": "Our courier could not collect the cash amount of Rs {amount}. You can pay online instead (we will send a secure payment link), or pick a new delivery day.",
        "hinglish": "Courier Rs {amount} cash collect nahi kar paaya. Aap online pay kar sakte hain (hum secure payment link bhejenge), ya delivery ka naya din chun sakte hain.",
        "hi": "हमारा कूरियर Rs {amount} का कैश नहीं ले पाया। आप चाहें तो ऑनलाइन पे कर सकते हैं (हम पेमेंट लिंक भेज देंगे), या डिलीवरी का कोई नया दिन चुन सकते हैं।",
        "ta": "எங்கள் கூரியரால் Rs {amount} ரொக்கத் தொகையைப் பெற முடியவில்லை. நீங்கள் ஆன்லைனில் பணம் செலுத்தலாம் (பாதுகாப்பான பேமென்ட் லிங்க் அனுப்புவோம்), அல்லது புதிய டெலிவரி நாளைத் தேர்வு செய்யலாம்.",
    },
    # ---- the opening question again, short (redirects, unclear replies, reminders) ----
    "reask_CUSTOMER_NOT_REACHABLE": {
        "en": "So, which day and time suit you? Any day from today up to 3 days ahead, except Sunday.",
        "hinglish": "Toh, kaunsa din aur time theek rahega? Aaj se 3 din tak koi bhi din, Ravivaar chhodkar.",
        "hi": "तो, कौन सा दिन और टाइम ठीक रहेगा? आज से 3 दिन तक कोई भी दिन, रविवार छोड़कर।",
        "ta": "சரி, உங்களுக்கு எந்த நாள், எந்த நேரம் வசதி? இன்று அல்லது அடுத்த 3 நாட்களில் ஏதாவது ஒரு நாள், ஞாயிறு தவிர.",
    },
    "reask_FUTURE_DELIVERY_REQUESTED": {
        "en": "So, which day and time suit you? Any day from today up to 3 days ahead, except Sunday.",
        "hinglish": "Toh, kaunsa din aur time theek rahega? Aaj se 3 din tak koi bhi din, Ravivaar chhodkar.",
        "hi": "तो, कौन सा दिन और टाइम ठीक रहेगा? आज से 3 दिन तक कोई भी दिन, रविवार छोड़कर।",
        "ta": "சரி, உங்களுக்கு எந்த நாள், எந்த நேரம் வசதி? இன்று அல்லது அடுத்த 3 நாட்களில் ஏதாவது ஒரு நாள், ஞாயிறு தவிர.",
    },
    "reask_ADDRESS_ISSUE": {
        "en": "Could you send your full address with a landmark and the 6-digit pincode?",
        "hinglish": "Apna poora address, landmark aur 6 ankon ka pincode bhej denge?",
        "hi": "अपना पूरा पता, लैंडमार्क और 6 अंकों का पिनकोड भेज देंगे?",
        "ta": "உங்கள் முழு முகவரி, அருகில் உள்ள லேண்ட்மார்க், 6 இலக்க பின்கோடு ஆகியவற்றை அனுப்ப முடியுமா?",
    },
    "reask_CUSTOMER_REFUSED": {
        "en": "Do you still want the order? We can bring it again, or send it back to the brand.",
        "hinglish": "Kya aapko order abhi bhi chahiye? Hum dobara la sakte hain, ya brand ko wapas bhej sakte hain.",
        "hi": "क्या आपको ऑर्डर अभी भी चाहिए? हम फिर से ला सकते हैं, या ब्रांड को वापस भेज सकते हैं।",
        "ta": "உங்களுக்கு இன்னும் ஆர்டர் வேண்டுமா? மீண்டும் கொண்டு வரலாம், அல்லது பிராண்டுக்குத் திருப்பி அனுப்பலாம்.",
    },
    "reask_COD_NOT_READY": {
        "en": "Would you like to pay online (we'll send a secure payment link), or pick a new delivery day?",
        "hinglish": "Online pay karna chahenge (hum secure payment link bhejenge), ya delivery ka naya din chunenge?",
        "hi": "ऑनलाइन पे करना चाहेंगे (हम पेमेंट लिंक भेज देंगे), या डिलीवरी का नया दिन चुनेंगे?",
        "ta": "ஆன்லைனில் பணம் செலுத்த விரும்புகிறீர்களா (பாதுகாப்பான பேமென்ட் லிங்க் அனுப்புவோம்), அல்லது புதிய டெலிவரி நாளைத் தேர்வு செய்ய விரும்புகிறீர்களா?",
    },
    # ---- collecting -------------------------------------------------------
    "ask_day": {
        "en": "Which day works for you? We can come on {options}.",
        "hinglish": "Kaunsa din theek rahega? Hum {options} ko aa sakte hain.",
        "hi": "कौन सा दिन ठीक रहेगा? हम {options} को आ सकते हैं।",
        "ta": "உங்களுக்கு எந்த நாள் வசதி? {options} ஆகிய நாட்களில் வர முடியும்.",
    },
    "ask_slot": {
        "en": "Okay, {date}. Morning, afternoon or evening?",
        "hinglish": "Theek hai, {date}. Kaunsa samay: subah, dopahar ya shaam?",
        "hi": "ठीक है, {date}। सुबह, दोपहर या शाम?",
        "ta": "சரி, {date}. எந்த நேரம்: காலை, மதியம் அல்லது மாலை?",
    },
    "invalid_date": {
        "en": "Sorry, we can only come in the next 3 days, and not on Sunday. Would {options} work?",
        "hinglish": "Maaf kijiye, hum sirf aaj se 3 din tak deliver kar sakte hain, Ravivaar ko nahi. In mein se chuniye: {options}.",
        "hi": "माफ़ कीजिए, हम सिर्फ़ अगले 3 दिन में आ सकते हैं, रविवार को नहीं। {options} में से कोई चलेगा?",
        "ta": "மன்னிக்கவும், அடுத்த 3 நாட்களுக்குள் மட்டுமே வர முடியும், ஞாயிற்றுக்கிழமை வர இயலாது. {options} உங்களுக்கு வசதியா?",
    },
    "slot_passed": {
        "en": "That time slot has already passed for today. Please pick a later slot or another day.",
        "hinglish": "Aaj ka yeh samay nikal chuka hai. Kripya baad ka samay ya koi aur din chuniye.",
        "hi": "आज का वो टाइम निकल चुका है। कोई बाद का टाइम या दूसरा दिन बता दीजिए।",
        "ta": "இன்றைக்கு அந்த நேரம் ஏற்கனவே முடிந்துவிட்டது. இதற்குப் பிறகு உள்ள நேரத்தையோ வேறு நாளையோ தேர்வு செய்யுங்கள்.",
    },
    "ask_address": {
        "en": "Please send the full address: house/flat number and street.",
        "hinglish": "Kripya poora address bhejiye: ghar/flat number aur gali.",
        "hi": "पूरा पता भेज दीजिए: मकान/फ़्लैट नंबर और गली।",
        "ta": "முழு முகவரியை அனுப்பவும்: வீடு/பிளாட் எண் மற்றும் தெரு.",
    },
    "ask_pincode": {
        "en": "Thanks. What is the 6-digit pincode?",
        "hinglish": "Dhanyavaad. 6 ankon ka pincode kya hai?",
        "hi": "शुक्रिया! 6 अंकों का पिनकोड क्या है?",
        "ta": "நன்றி. 6 இலக்க பின்கோடு என்ன?",
    },
    "pincode_invalid": {
        "en": "The pincode {pincode} does not look right; a pincode has 6 digits. Please send the correct pincode.",
        "hinglish": "Pincode {pincode} sahi nahi lag raha; pincode 6 ankon ka hota hai. Kripya sahi pincode bhejiye.",
        "hi": "पिनकोड {pincode} सही नहीं लग रहा, पिनकोड में 6 अंक होते हैं। सही पिनकोड भेज दीजिए।",
        "ta": "பின்கோடு {pincode} சரியாகத் தெரியவில்லை; பின்கோடு 6 இலக்கங்கள் கொண்டது. சரியான பின்கோடை அனுப்பவும்.",
    },
    "pincode_unserviceable": {
        "en": "Sorry, we do not deliver to pincode {pincode}. Please check it and send the correct pincode.",
        "hinglish": "Maaf kijiye, pincode {pincode} par hum deliver nahi karte. Kripya check karke sahi pincode bhejiye.",
        "hi": "माफ़ कीजिए, पिनकोड {pincode} पर हम डिलीवरी नहीं करते। एक बार चेक करके सही पिनकोड भेज दीजिए।",
        "ta": "மன்னிக்கவும், பின்கோடு {pincode}-க்கு நாங்கள் டெலிவரி செய்வதில்லை. சரிபார்த்து சரியான பின்கோடை அனுப்பவும்.",
    },
    "ask_landmark": {
        "en": "Is there a landmark near your house (a shop, temple, school)? It helps the courier find you.",
        "hinglish": "Aapke ghar ke paas koi landmark hai (dukaan, mandir, school)? Isse courier ko aasani hogi.",
        "hi": "घर के पास कोई लैंडमार्क है (दुकान, मंदिर, स्कूल)? इससे कूरियर को आपका घर ढूँढने में आसानी होगी।",
        "ta": "உங்கள் வீட்டருகே ஏதேனும் லேண்ட்மார்க் உள்ளதா (கடை, கோயில், பள்ளி)? கூரியர் உங்கள் வீட்டை எளிதாகக் கண்டுபிடிக்க உதவும்.",
    },
    # ---- confirming -------------------------------------------------------
    "confirm_reattempt": {
        "en": "So that's {date}, {slot}. Shall I book it?",
        "hinglish": "Toh {date}, {slot} deliver karein? Book kar doon?",
        "hi": "तो {date}, {slot} बुक कर दें?",
        "ta": "சரி, {date}, {slot} டெலிவரிக்கு புக் செய்யட்டுமா?",
    },
    "confirm_address": {
        "en": "To confirm, the new address is: {line1}{landmark_part}, {city} - {pincode}. Is that correct?",
        "hinglish": "Confirm kar dein, naya address: {line1}{landmark_part}, {city} - {pincode}. Sahi hai?",
        "hi": "नया पता ये है: {line1}{landmark_part}, {city} - {pincode}। सही है?",
        "ta": "உறுதிப்படுத்த, புதிய முகவரி: {line1}{landmark_part}, {city} - {pincode}. சரியா?",
    },
    "landmark_part": {
        "en": " (near {landmark})",
        "hinglish": " ({landmark} ke paas)",
        "hi": " ({landmark} के पास)",
        "ta": " ({landmark} அருகில்)",
    },
    "confirm_prepaid": {
        "en": "So I'll switch this order to online payment and send you a secure payment link. Shall I go ahead?",
        "hinglish": "Confirm kar dein: hum is order ko online payment par switch karenge aur aapko secure payment link milega. Kar dein?",
        "hi": "तो हम इस ऑर्डर को ऑनलाइन पेमेंट पर कर देते हैं और आपको पेमेंट लिंक भेज देते हैं। कर दें?",
        "ta": "சரி, இந்த ஆர்டரை ஆன்லைன் பேமென்ட்டுக்கு மாற்றி, பாதுகாப்பான பேமென்ட் லிங்க் அனுப்புகிறேன். தொடரலாமா?",
    },
    "confirm_rto": {
        "en": "Okay. So we cancel the delivery and send the order back to the brand. Is that right?",
        "hinglish": "Samajh gaye. Confirm kar dein: hum delivery cancel karke order brand ko wapas bhej denge. Sahi hai?",
        "hi": "ठीक है। तो डिलीवरी कैंसल करके ऑर्डर ब्रांड को वापस भेज दें?",
        "ta": "புரிந்தது. உறுதிப்படுத்த: டெலிவரியை ரத்து செய்து ஆர்டரை பிராண்டுக்குத் திருப்பி அனுப்புவோம். சரியா?",
    },
    "ask_correction": {
        "en": "No problem. What should I change?",
        "hinglish": "Koi baat nahi. Bataiye kya badalna hai.",
        "hi": "कोई बात नहीं। क्या बदलना है?",
        "ta": "பரவாயில்லை. என்ன மாற்ற வேண்டும் என்று சொல்லுங்கள்.",
    },
    # ---- done -------------------------------------------------------------
    "done_reattempt": {
        "en": "Done! Your delivery is booked for {date}, {slot}. Thank you!",
        "hinglish": "Ho gaya! Aapki delivery {date}, {slot} ke liye schedule hai. Dhanyavaad!",
        "hi": "हो गया! आपकी डिलीवरी {date}, {slot} के लिए बुक है। शुक्रिया!",
        "ta": "முடிந்தது! உங்கள் டெலிவரி {date}, {slot} நேரத்திற்கு புக் செய்யப்பட்டது. நன்றி!",
    },
    "done_address": {
        "en": "Done! Your address is updated and the courier will deliver on the next run. Thank you!",
        "hinglish": "Ho gaya! Aapka address update ho gaya hai, courier agli baar isi par deliver karega. Dhanyavaad!",
        "hi": "हो गया! आपका पता अपडेट हो गया है, अगली बार कूरियर इसी पते पर आएगा। शुक्रिया!",
        "ta": "முடிந்தது! உங்கள் முகவரி புதுப்பிக்கப்பட்டது, அடுத்த முறை கூரியர் இந்த முகவரிக்கு டெலிவரி செய்வார். நன்றி!",
    },
    "done_prepaid": {
        "en": "Done! The order is switched to online payment. You will receive the secure payment link shortly. Thank you!",
        "hinglish": "Ho gaya! Order online payment par switch ho gaya. Secure payment link aapko jaldi milega. Dhanyavaad!",
        "hi": "हो गया! ऑर्डर अब ऑनलाइन पेमेंट पर है, पेमेंट लिंक थोड़ी देर में आ जाएगा। शुक्रिया!",
        "ta": "முடிந்தது! ஆர்டர் ஆன்லைன் பேமென்ட்டுக்கு மாற்றப்பட்டது. பாதுகாப்பான பேமென்ட் லிங்க் விரைவில் வரும். நன்றி!",
    },
    "done_rto": {
        "en": "Done. The order will be returned to the brand. Thank you for letting us know.",
        "hinglish": "Theek hai. Order brand ko wapas bhej diya jayega. Batane ke liye dhanyavaad.",
        "hi": "ठीक है, ऑर्डर ब्रांड को वापस भेज दिया जाएगा। बताने के लिए शुक्रिया।",
        "ta": "சரி. ஆர்டர் பிராண்டுக்குத் திருப்பி அனுப்பப்படும். தெரிவித்ததற்கு நன்றி.",
    },
    "write_pending": {
        "en": "Thank you, we have noted this. Our system is slow right now; our team will confirm it shortly.",
        "hinglish": "Dhanyavaad, humne note kar liya hai. System abhi slow hai; hamari team jaldi confirm karegi.",
        "hi": "शुक्रिया, हमने नोट कर लिया है। सिस्टम अभी थोड़ा धीमा है, हमारी टीम जल्दी कन्फ़र्म कर देगी।",
        "ta": "நன்றி, குறித்துக்கொண்டோம். எங்கள் சிஸ்டம் இப்போது கொஞ்சம் மெதுவாக உள்ளது; எங்கள் குழு விரைவில் உறுதிப்படுத்தும்.",
    },
    "write_failed": {
        "en": "Sorry, I could not complete this automatically. Our team will contact you shortly. You can also call {ops}.",
        "hinglish": "Maaf kijiye, yeh automatically nahi ho paaya. Hamari team jaldi aapse sampark karegi. Aap {ops} par call bhi kar sakte hain.",
        "hi": "माफ़ कीजिए, ये अपने आप नहीं हो पाया। हमारी टीम जल्दी आपसे बात करेगी। आप {ops} पर कॉल भी कर सकते हैं।",
        "ta": "மன்னிக்கவும், இதைத் தானாக முடிக்க முடியவில்லை. எங்கள் குழு விரைவில் தொடர்பு கொள்ளும். நீங்கள் {ops} எண்ணையும் அழைக்கலாம்.",
    },
    # ---- guard rails ------------------------------------------------------
    "no_promise": {
        "en": "I'm sorry, I can't offer a refund or discount. I can book a new delivery for you, or send the order back to the brand. Which would you prefer?",
        "hinglish": "Maaf kijiye, refund ya discount hum nahi de sakte. Hum nayi delivery book kar sakte hain, ya order brand ko wapas bhej sakte hain. Aap kya chahenge?",
        "hi": "माफ़ कीजिए, रिफ़ंड या डिस्काउंट हम नहीं दे सकते। हम नई डिलीवरी बुक कर सकते हैं, या ऑर्डर ब्रांड को वापस भेज सकते हैं। आप क्या चाहेंगे?",
        "ta": "மன்னிக்கவும், ரீஃபண்ட் அல்லது தள்ளுபடி வழங்க முடியாது. புதிய டெலிவரியை புக் செய்யலாம், அல்லது ஆர்டரை பிராண்டுக்குத் திருப்பி அனுப்பலாம். உங்களுக்கு எது வசதி?",
    },
    "redirect": {
        "en": "I can only help with this delivery, sorry. {question}",
        "hinglish": "Main sirf aapki delivery mein madad kar sakta hoon. {question}",
        "hi": "माफ़ कीजिए, हम सिर्फ़ इस डिलीवरी से जुड़ी मदद कर सकते हैं। {question}",
        "ta": "மன்னிக்கவும், இந்த டெலிவரி தொடர்பாக மட்டுமே என்னால் உதவ முடியும். {question}",
    },
    "unclear": {
        "en": "Sorry, I didn't quite get that. {question}",
        "hinglish": "Maaf kijiye, samajh nahi aaya. {question}",
        "hi": "माफ़ कीजिए, ठीक से समझ नहीं आया। {question}",
        "ta": "மன்னிக்கவும், புரியவில்லை. {question}",
    },
    "close_polite": {
        "en": "I understand, and I am sorry for the trouble. I will not message you further about this. If you need help, please call our team at {ops}.",
        "hinglish": "Main samajhta hoon, takleef ke liye maafi. Is baare mein aage message nahi karunga. Madad chahiye to hamari team ko {ops} par call kijiye.",
        "hi": "हम समझते हैं, परेशानी के लिए माफ़ी चाहते हैं। इस बारे में हम आगे मैसेज नहीं करेंगे। मदद चाहिए तो हमारी टीम को {ops} पर कॉल कीजिए।",
        "ta": "புரிகிறது, சிரமத்திற்கு மன்னிக்கவும். இது குறித்து மேலும் செய்தி அனுப்ப மாட்டேன். உதவி தேவைப்பட்டால் எங்கள் குழுவை {ops} எண்ணில் அழைக்கவும்.",
    },
    "opt_out_confirm": {
        "en": "Done, you're unsubscribed. Sorry for the bother, we won't message you again.",
        "hinglish": "Theek hai, aap unsubscribe ho gaye. Pareshani ke liye maafi, hum dobara message nahi karenge.",
        "hi": "ठीक है, आप अनसब्सक्राइब हो गए हैं। परेशानी के लिए माफ़ी, हम आगे कोई मैसेज नहीं भेजेंगे।",
        "ta": "சரி, இனி உங்களுக்கு எங்களிடமிருந்து செய்திகள் வராது. தொந்தரவுக்கு மன்னிக்கவும்.",
    },
    "reminder": {
        "en": "Hi again, about your {brand} order. {question}",
        "hinglish": "Aapke {brand} order ke baare mein ek yaad dilana tha. {question}",
        "hi": "फिर से नमस्ते, आपके {brand} ऑर्डर के बारे में। {question}",
        "ta": "உங்கள் {brand} ஆர்டர் பற்றி ஒரு நினைவூட்டல். {question}",
    },
    "already_done": {
        "en": "This is already taken care of. For any change, please call our team at {ops}.",
        "hinglish": "Yeh ho chuka hai. Kisi badlaav ke liye hamari team ko {ops} par call kijiye.",
        "hi": "ये हो चुका है। कुछ बदलना हो तो हमारी टीम को {ops} पर कॉल कीजिए।",
        "ta": "இது ஏற்கனவே முடிந்துவிட்டது. மாற்றம் தேவைப்பட்டால் எங்கள் குழுவை {ops} எண்ணில் அழைக்கவும்.",
    },
    "action_not_allowed": {
        "en": "Sorry, that option is not available for this order. {question}",
        "hinglish": "Maaf kijiye, yeh option is order ke liye uplabdh nahi hai. {question}",
        "hi": "माफ़ कीजिए, इस ऑर्डर के लिए ये नहीं हो सकता। {question}",
        "ta": "மன்னிக்கவும், இந்த ஆர்டருக்கு அந்த வசதி இல்லை. {question}",
    },
    "handoff": {
        "en": "Let me get someone from our team to help you; they'll reach out shortly. You can also call {ops}.",
        "hinglish": "Main aapko hamari team se jod raha hoon; woh jaldi madad karenge. Aap {ops} par call bhi kar sakte hain.",
        "hi": "हमारी टीम से कोई जल्दी ही आपसे संपर्क करेगा और मदद करेगा। आप {ops} पर कॉल भी कर सकते हैं।",
        "ta": "உங்களை எங்கள் குழுவுடன் இணைக்கிறேன்; விரைவில் உதவுவார்கள். நீங்கள் {ops} எண்ணையும் அழைக்கலாம்.",
    },
}


def render(key: str, lang: str, **values: object) -> str:
    from app.config import get_settings

    lang = lang if lang in LANGS else "en"
    return T[key][lang].format(**{"ops": get_settings().ops_contact, **values})
