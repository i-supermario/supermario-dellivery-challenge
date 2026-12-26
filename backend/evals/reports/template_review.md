# Template review (claude-opus-5-5)

One model reading as a native speaker; not a substitute for a human native reviewer.

## Hindi (Devanagari script): 9 of 42 flagged (42 reviewed)

### `handoff` (meaning)
- English: Let me get someone from our team to help you; they'll reach out shortly. You can also call {ops}.
- Now: हम आपको अपनी टीम से जोड़ रहे हैं, वो जल्दी मदद करेंगे। आप {ops} पर कॉल भी कर सकते हैं।
- Issue: 'आपको टीम से जोड़ रहे हैं' implies a live transfer right now. The English says the team will reach out shortly.
- Suggested: हमारी टीम से कोई जल्दी ही आपसे संपर्क करेगा और मदद करेगा। आप {ops} पर कॉल भी कर सकते हैं।

### `greet_formal` (grammar)
- English: Hello {name}, this is Dellivery, writing about your {brand} order.
- Now: नमस्ते {name} जी, Dellivery की ओर से आपके {brand} ऑर्डर के बारे में।
- Issue: Incomplete sentence fragment with no verb.
- Suggested: नमस्ते {name} जी, हम Dellivery की ओर से आपके {brand} ऑर्डर के बारे में मैसेज कर रहे हैं।

### `q_COD_NOT_READY` (grammar)
- English: Our courier could not collect the cash amount of Rs {amount}. You can pay online instead (we will send a secure payment link), or pick a new delivery day.
- Now: कूरियर Rs {amount} कैश नहीं ले पाया। आप चाहें तो ऑनलाइन पे कर सकते हैं (हम पेमेंट लिंक भेज देंगे), या डिलीवरी का कोई नया दिन चुन लीजिए।
- Issue: 'Rs {amount} कैश' needs 'का'. The two options are not parallel ('कर सकते हैं' vs 'चुन लीजिए'). 'Secure' is dropped.
- Suggested: हमारा कूरियर Rs {amount} का कैश नहीं ले पाया। आप चाहें तो ऑनलाइन पे कर सकते हैं (हम सुरक्षित पेमेंट लिंक भेज देंगे), या डिलीवरी का कोई नया दिन चुन सकते हैं।

### `greet_friendly` (style)
- English: Hi {name}, this is Dellivery, delivering your {brand} order.
- Now: नमस्ते {name}! Dellivery की तरफ़ से, आपके {brand} ऑर्डर के बारे में मैसेज है।
- Issue: The comma after 'की तरफ़ से' makes the sentence clunky. It also drops the 'delivering your order' idea and only says it's a message about the order.
- Suggested: नमस्ते {name}! हम Dellivery से हैं, आपका {brand} ऑर्डर हम डिलीवर कर रहे हैं।

### `q_CUSTOMER_REFUSED` (style)
- English: Our courier noted that the order was not accepted. Do you still want it? We can deliver again on a day that suits you, or return it to the brand.
- Now: कूरियर के हिसाब से ऑर्डर लिया नहीं गया। क्या आपको अभी भी चाहिए? आप जो दिन बताएँ उस दिन फिर से ले आएँ, या ब्रांड को वापस भेज दें?
- Issue: 'ले आएँ' has no clear subject and could read as asking the customer to bring it. 'कूरियर के हिसाब से' also sounds slightly off.
- Suggested: हमारे कूरियर ने बताया कि ऑर्डर लिया नहीं गया। क्या आपको ये अभी भी चाहिए? हम आपके बताए दिन फिर से डिलीवर कर सकते हैं, या ब्रांड को वापस भेज सकते हैं।

### `ask_landmark` (style)
- English: Is there a landmark near your house (a shop, temple, school)? It helps the courier find you.
- Now: घर के पास कोई लैंडमार्क है (दुकान, मंदिर, स्कूल)? कूरियर को ढूँढने में आसानी होगी।
- Issue: 'कूरियर को ढूँढने में' is ambiguous: it can read as 'easier to find the courier'. It needs an object.
- Suggested: घर के पास कोई लैंडमार्क है (दुकान, मंदिर, स्कूल)? इससे कूरियर को आपका घर ढूँढने में आसानी होगी।

### `confirm_reattempt` (style)
- English: So that's {date}, {slot}. Shall I book it?
- Now: तो {date}, {slot} डिलीवर कर दें? बुक कर दूँ?
- Issue: Asks two redundant questions and mixes 'we' (कर दें) with 'I' (कर दूँ).
- Suggested: तो {date}, {slot} — बुक कर दूँ?

### `redirect` (style)
- English: I can only help with this delivery, sorry. {question}
- Now: माफ़ कीजिए, हम सिर्फ़ इस डिलीवरी में मदद कर सकते हैं। {question}
- Issue: 'इस डिलीवरी में मदद' sounds slightly off. 'से जुड़ी' is more natural.
- Suggested: माफ़ कीजिए, हम सिर्फ़ इस डिलीवरी से जुड़ी मदद कर सकते हैं। {question}

### `close_polite` (style)
- English: I understand, and I am sorry for the trouble. I will not message you further about this. If you need help, please call our team at {ops}.
- Now: समझ सकते हैं, परेशानी के लिए माफ़ी चाहते हैं। इस बारे में आगे मैसेज नहीं करेंगे। मदद चाहिए तो हमारी टीम को {ops} पर कॉल कीजिए।
- Issue: The dropped subject in 'समझ सकते हैं' and 'आगे मैसेज नहीं करेंगे' reads abrupt. Adding 'हम' makes it warmer and clearer.
- Suggested: हम समझते हैं, परेशानी के लिए माफ़ी चाहते हैं। इस बारे में हम आगे मैसेज नहीं करेंगे। मदद चाहिए तो हमारी टीम को {ops} पर कॉल कीजिए।

## Tamil (Tamil script): 22 of 42 flagged (42 reviewed)

### `q_CUSTOMER_NOT_REACHABLE` (meaning)
- English: Our courier could not reach you today. When should we deliver? You can pick today or up to 3 days ahead (not Sunday): morning, afternoon or evening.
- Now: எங்கள் கூரியர் இன்று உங்களைத் தொடர்பு கொள்ள முடியவில்லை. எப்போது டெலிவரி செய்யலாம்? இன்று முதல் 3 நாட்களுக்குள் (ஞாயிறு தவிர்த்து): காலை, மதியம் அல்லது மாலை.
- Issue: 'இன்று முதல் 3 நாட்களுக்குள்' reads as today plus 2 days, but the English allows today plus up to 3 days. The subject should be 'கூரியரால்' with 'முடியவில்லை'. The last part is a fragment with no 'you can choose'.
- Suggested: எங்கள் கூரியரால் இன்று உங்களைத் தொடர்பு கொள்ள முடியவில்லை. எப்போது டெலிவரி செய்யலாம்? இன்று அல்லது அடுத்த 3 நாட்களில் (ஞாயிறு தவிர) ஒரு நாளையும், காலை, மதியம் அல்லது மாலை நேரத்தையும் தேர்வு செய்யலாம்.

### `q_FUTURE_DELIVERY_REQUESTED` (meaning)
- English: You asked us to deliver later. Which day and time suits you? Today to 3 days ahead (not Sunday): morning, afternoon or evening.
- Now: பின்னர் டெலிவரி செய்யச் சொன்னீர்கள். எந்த நாள், எந்த நேரம் வசதி? இன்று முதல் 3 நாட்களுக்குள் (ஞாயிறு தவிர்த்து): காலை, மதியம் அல்லது மாலை.
- Issue: 'இன்று முதல் 3 நாட்களுக்குள்' can be read as only 3 days including today, while the English means today to 3 days ahead. Adding 'உங்களுக்கு' sounds more natural.
- Suggested: பின்னர் டெலிவரி செய்யச் சொன்னீர்கள். உங்களுக்கு எந்த நாள், எந்த நேரம் வசதி? இன்று அல்லது அடுத்த 3 நாட்களில் (ஞாயிறு தவிர): காலை, மதியம் அல்லது மாலை.

### `reask_CUSTOMER_NOT_REACHABLE` (meaning)
- English: So, which day and time suit you? Any day from today up to 3 days ahead, except Sunday.
- Now: சரி, எந்த நாள், எந்த நேரம் வசதி? இன்று முதல் 3 நாட்களுக்குள், ஞாயிறு தவிர.
- Issue: Same day-range ambiguity: 'இன்று முதல் 3 நாட்களுக்குள்' vs 'today up to 3 days ahead'.
- Suggested: சரி, உங்களுக்கு எந்த நாள், எந்த நேரம் வசதி? இன்று அல்லது அடுத்த 3 நாட்களில் ஏதாவது ஒரு நாள், ஞாயிறு தவிர.

### `reask_FUTURE_DELIVERY_REQUESTED` (meaning)
- English: So, which day and time suit you? Any day from today up to 3 days ahead, except Sunday.
- Now: சரி, எந்த நாள், எந்த நேரம் வசதி? இன்று முதல் 3 நாட்களுக்குள், ஞாயிறு தவிர.
- Issue: Same day-range ambiguity: 'இன்று முதல் 3 நாட்களுக்குள்' vs 'today up to 3 days ahead'.
- Suggested: சரி, உங்களுக்கு எந்த நாள், எந்த நேரம் வசதி? இன்று அல்லது அடுத்த 3 நாட்களில் ஏதாவது ஒரு நாள், ஞாயிறு தவிர.

### `greet_friendly` (grammar)
- English: Hi {name}, this is Dellivery, delivering your {brand} order.
- Now: வணக்கம் {name}, நான் Dellivery-யிலிருந்து, உங்கள் {brand} ஆர்டர் பற்றி.
- Issue: Incomplete sentence: 'நான் Dellivery-யிலிருந்து, ... ஆர்டர் பற்றி' has no verb. It also drops 'delivering your order'.
- Suggested: வணக்கம் {name}, நாங்கள் Dellivery, உங்கள் {brand} ஆர்டரை டெலிவரி செய்கிறோம்.

### `greet_formal` (grammar)
- English: Hello {name}, this is Dellivery, writing about your {brand} order.
- Now: மதிப்பிற்குரிய {name}, உங்கள் {brand} ஆர்டர் குறித்து Dellivery-யிலிருந்து.
- Issue: Incomplete sentence with no verb. 'மதிப்பிற்குரிய' is a letter-style salutation and too stiff for WhatsApp.
- Suggested: வணக்கம் {name}, உங்கள் {brand} ஆர்டர் குறித்து Dellivery-யிலிருந்து தொடர்பு கொள்கிறோம்.

### `done_reattempt` (grammar)
- English: Done! Your delivery is booked for {date}, {slot}. Thank you!
- Now: முடிந்தது! உங்கள் டெலிவரி {date}, {slot} க்கு திட்டமிடப்பட்டுள்ளது. நன்றி!
- Issue: '{slot} க்கு' leaves the case suffix detached. 'திட்டமிடப்பட்டுள்ளது' is formal for 'booked'.
- Suggested: முடிந்தது! உங்கள் டெலிவரி {date} அன்று {slot} நேரத்திற்கு புக் செய்யப்பட்டது. நன்றி!

### `q_ADDRESS_ISSUE` (style)
- English: Our courier could not find your address. Please send your house/flat number and street, a nearby landmark, and the 6-digit pincode.
- Now: எங்கள் கூரியரால் உங்கள் முகவரியைக் கண்டுபிடிக்க முடியவில்லை. வீடு/பிளாட் எண் மற்றும் தெரு, அருகிலுள்ள அடையாளம், 6 இலக்க பின்கோடு ஆகியவற்றை அனுப்பவும்.
- Issue: 'அருகிலுள்ள அடையாளம்' is vague for 'landmark'. The loanword 'லேண்ட்மார்க்' is clearer and more natural. 'அனுப்புங்கள்' is friendlier than 'அனுப்பவும்'.
- Suggested: எங்கள் கூரியரால் உங்கள் முகவரியைக் கண்டுபிடிக்க முடியவில்லை. வீடு/பிளாட் எண், தெரு, அருகில் உள்ள லேண்ட்மார்க், 6 இலக்க பின்கோடு ஆகியவற்றை அனுப்புங்கள்.

### `q_COD_NOT_READY` (style)
- English: Our courier could not collect the cash amount of Rs {amount}. You can pay online instead (we will send a secure payment link), or pick a new delivery day.
- Now: கூரியரால் Rs {amount} பணத்தைப் பெற முடியவில்லை. நீங்கள் ஆன்லைனில் செலுத்தலாம் (பாதுகாப்பான கட்டண இணைப்பை அனுப்புவோம்), அல்லது புதிய டெலிவரி நாளைத் தேர்ந்தெடுக்கலாம்.
- Issue: 'கட்டண இணைப்பு' is a bookish rendering of 'payment link'; 'பேமென்ட் லிங்க்' is what people say. 'Cash' is not explicit in the Tamil.
- Suggested: எங்கள் கூரியரால் Rs {amount} ரொக்கத் தொகையைப் பெற முடியவில்லை. நீங்கள் ஆன்லைனில் பணம் செலுத்தலாம் (பாதுகாப்பான பேமென்ட் லிங்க் அனுப்புவோம்), அல்லது புதிய டெலிவரி நாளைத் தேர்வு செய்யலாம்.

### `reask_ADDRESS_ISSUE` (style)
- English: Could you send your full address with a landmark and the 6-digit pincode?
- Now: உங்கள் முழு முகவரி, அருகிலுள்ள அடையாளம், 6 இலக்க பின்கோடு அனுப்ப முடியுமா?
- Issue: 'அருகிலுள்ள அடையாளம்' is vague for 'landmark'; 'லேண்ட்மார்க்' is more natural.
- Suggested: உங்கள் முழு முகவரி, அருகில் உள்ள லேண்ட்மார்க், 6 இலக்க பின்கோடு ஆகியவற்றை அனுப்ப முடியுமா?

### `reask_COD_NOT_READY` (style)
- English: Would you like to pay online (we'll send a secure payment link), or pick a new delivery day?
- Now: ஆன்லைனில் செலுத்த விரும்புகிறீர்களா (பாதுகாப்பான கட்டண இணைப்பை அனுப்புவோம்), அல்லது புதிய டெலிவரி நாளைத் தேர்ந்தெடுக்கிறீர்களா?
- Issue: 'தேர்ந்தெடுக்கிறீர்களா' is awkward in an either/or question. 'கட்டண இணைப்பு' is bookish.
- Suggested: ஆன்லைனில் பணம் செலுத்த விரும்புகிறீர்களா (பாதுகாப்பான பேமென்ட் லிங்க் அனுப்புவோம்), அல்லது புதிய டெலிவரி நாளைத் தேர்வு செய்ய விரும்புகிறீர்களா?

### `ask_day` (style)
- English: Which day works for you? We can come on {options}.
- Now: எந்த நாளில் டெலிவரி செய்யலாம்? வாய்ப்புகள்: {options}.
- Issue: 'வாய்ப்புகள்' means 'opportunities' and sounds machine-translated here.
- Suggested: உங்களுக்கு எந்த நாள் வசதி? {options} ஆகிய நாட்களில் வர முடியும்.

### `invalid_date` (style)
- English: Sorry, we can only come in the next 3 days, and not on Sunday. Would {options} work?
- Now: மன்னிக்கவும், இன்று முதல் 3 நாட்களுக்குள் மட்டுமே டெலிவரி செய்ய முடியும், ஞாயிறு அன்று இல்லை. இவற்றில் ஒன்றைத் தேர்ந்தெடுக்கவும்: {options}.
- Issue: 'ஞாயிறு அன்று இல்லை' is clumsy. The English asks 'Would {options} work?' rather than giving a command.
- Suggested: மன்னிக்கவும், அடுத்த 3 நாட்களுக்குள் மட்டுமே வர முடியும், ஞாயிற்றுக்கிழமை வர இயலாது. {options} உங்களுக்கு வசதியா?

### `slot_passed` (style)
- English: That time slot has already passed for today. Please pick a later slot or another day.
- Now: இன்றைய அந்த நேரம் ஏற்கனவே கடந்துவிட்டது. பிந்தைய நேரத்தை அல்லது வேறு நாளைத் தேர்ந்தெடுக்கவும்.
- Issue: 'பிந்தைய நேரத்தை' is bookish.
- Suggested: இன்றைக்கு அந்த நேரம் ஏற்கனவே முடிந்துவிட்டது. இதற்குப் பிறகு உள்ள நேரத்தையோ வேறு நாளையோ தேர்வு செய்யுங்கள்.

### `ask_landmark` (style)
- English: Is there a landmark near your house (a shop, temple, school)? It helps the courier find you.
- Now: உங்கள் வீட்டருகே ஏதேனும் அடையாளம் உள்ளதா (கடை, கோயில், பள்ளி)? கூரியருக்கு உதவும்.
- Issue: 'கூரியருக்கு உதவும்' feels cut off; it drops 'to find you'.
- Suggested: உங்கள் வீட்டருகே ஏதேனும் அடையாளம் உள்ளதா (கடை, கோயில், பள்ளி)? கூரியர் உங்கள் வீட்டை எளிதாகக் கண்டுபிடிக்க உதவும்.

### `confirm_reattempt` (style)
- English: So that's {date}, {slot}. Shall I book it?
- Now: உறுதிப்படுத்த: {date}, {slot} டெலிவரி செய்வோம். சரியா?
- Issue: 'உறுதிப்படுத்த:' is a stiff literal rendering. The English asks 'Shall I book it?'.
- Suggested: சரி, {date} அன்று {slot} நேரத்தில் டெலிவரிக்கு புக் செய்யட்டுமா?

### `confirm_prepaid` (style)
- English: So I'll switch this order to online payment and send you a secure payment link. Shall I go ahead?
- Now: உறுதிப்படுத்த: இந்த ஆர்டரை ஆன்லைன் கட்டணத்திற்கு மாற்றுவோம், பாதுகாப்பான கட்டண இணைப்பு உங்களுக்கு வரும். தொடரலாமா?
- Issue: 'உறுதிப்படுத்த:' is stiff. 'ஆன்லைன் கட்டணம்' and 'கட்டண இணைப்பு' are bookish.
- Suggested: சரி, இந்த ஆர்டரை ஆன்லைன் பேமென்ட்டுக்கு மாற்றி, பாதுகாப்பான பேமென்ட் லிங்க் அனுப்புகிறேன். தொடரலாமா?

### `done_prepaid` (style)
- English: Done! The order is switched to online payment. You will receive the secure payment link shortly. Thank you!
- Now: முடிந்தது! ஆர்டர் ஆன்லைன் கட்டணத்திற்கு மாற்றப்பட்டது. பாதுகாப்பான கட்டண இணைப்பு விரைவில் வரும். நன்றி!
- Issue: 'ஆன்லைன் கட்டணம்' and 'கட்டண இணைப்பு' are bookish; loanwords are more natural.
- Suggested: முடிந்தது! ஆர்டர் ஆன்லைன் பேமென்ட்டுக்கு மாற்றப்பட்டது. பாதுகாப்பான பேமென்ட் லிங்க் விரைவில் வரும். நன்றி!

### `write_pending` (style)
- English: Thank you, we have noted this. Our system is slow right now; our team will confirm it shortly.
- Now: நன்றி, குறித்துக்கொண்டோம். எங்கள் அமைப்பு இப்போது மெதுவாக உள்ளது; எங்கள் குழு விரைவில் உறுதிப்படுத்தும்.
- Issue: 'அமைப்பு' usually means 'organisation', so it reads as 'our organisation is slow'. Use 'சிஸ்டம்'.
- Suggested: நன்றி, குறித்துக்கொண்டோம். எங்கள் சிஸ்டம் இப்போது கொஞ்சம் மெதுவாக உள்ளது; எங்கள் குழு விரைவில் உறுதிப்படுத்தும்.

### `no_promise` (style)
- English: I'm sorry, I can't offer a refund or discount. I can book a new delivery for you, or send the order back to the brand. Which would you prefer?
- Now: மன்னிக்கவும், எந்தத் தள்ளுபடியும் பணத்திருப்பமும் வழங்க இயலாது. புதிய டெலிவரியைத் திட்டமிடலாம், அல்லது ஆர்டரை பிராண்டுக்குத் திருப்பி அனுப்பலாம். என்ன செய்யலாம்?
- Issue: 'பணத்திருப்பம்' is bookish; 'ரீஃபண்ட்' is what people say. 'என்ன செய்யலாம்?' is weaker than 'which would you prefer'.
- Suggested: மன்னிக்கவும், ரீஃபண்ட் அல்லது தள்ளுபடி வழங்க முடியாது. புதிய டெலிவரியை புக் செய்யலாம், அல்லது ஆர்டரை பிராண்டுக்குத் திருப்பி அனுப்பலாம். உங்களுக்கு எது வசதி?

### `redirect` (style)
- English: I can only help with this delivery, sorry. {question}
- Now: உங்கள் டெலிவரி தொடர்பாக மட்டுமே என்னால் உதவ முடியும். {question}
- Issue: The apology ('sorry') is missing, so it sounds curt.
- Suggested: மன்னிக்கவும், இந்த டெலிவரி தொடர்பாக மட்டுமே என்னால் உதவ முடியும். {question}

### `opt_out_confirm` (style)
- English: Done, you're unsubscribed. Sorry for the bother, we won't message you again.
- Now: சரி, நீங்கள் விலக்கப்பட்டீர்கள். இனி உங்களுக்குச் செய்தி அனுப்ப மாட்டோம்.
- Issue: 'விலக்கப்பட்டீர்கள்' sounds like 'you have been expelled'. The apology is also missing.
- Suggested: சரி, இனி உங்களுக்கு எங்களிடமிருந்து செய்திகள் வராது. தொந்தரவுக்கு மன்னிக்கவும்.
