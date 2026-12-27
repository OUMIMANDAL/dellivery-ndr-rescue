"""All customer-facing text. The LLM never writes replies, so it can never promise a refund,
discount or free delivery: every sentence below is reviewed and fixed."""
import datetime as dt

LANGS = ("en", "hinglish", "hi", "ta")
SLOTW = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}


def fmt_date(d):
    return d.strftime("%a %d %b") if isinstance(d, dt.date) else str(d)


T = {
 "greet_NOT_REACHABLE": {
  "en": "Hi {name}, this is Dellivery. We tried to deliver your {brand} order (AWB {awb}) but could not reach you. Do you still want it? Please tell us a day (today to {max_day}) and a time: morning, afternoon or evening.",
  "hinglish": "Namaste {name}, Dellivery se message hai. Aapke {brand} order (AWB {awb}) ki delivery ke time hum aap tak nahi pahunch paaye. Kya aapko abhi bhi chahiye? Din (aaj se {max_day} tak) aur time batayein: subah, dopahar ya shaam.",
  "hi": "नमस्ते {name}, यह Dellivery की ओर से संदेश है। आपके {brand} ऑर्डर (AWB {awb}) की डिलीवरी के समय हम आप तक नहीं पहुँच पाए। क्या आपको अब भी चाहिए? कृपया दिन (आज से {max_day} तक) और समय बताएँ: सुबह, दोपहर या शाम।",
  "ta": "வணக்கம் {name}, இது Dellivery. உங்கள் {brand} ஆர்டர் (AWB {awb}) டெலிவரியின்போது உங்களைத் தொடர்பு கொள்ள முடியவில்லை. இன்னும் வேண்டுமா? நாள் (இன்று முதல் {max_day} வரை) மற்றும் நேரம் சொல்லுங்கள்: காலை, மதியம் அல்லது மாலை."},
 "greet_FUTURE": {
  "en": "Hi {name}, this is Dellivery. You asked us to deliver your {brand} order (AWB {awb}) later. Which day (today to {max_day}) and time suits you: morning, afternoon or evening?",
  "hinglish": "Namaste {name}, Dellivery se message hai. Aapne apne {brand} order (AWB {awb}) ko baad mein deliver karne ko kaha tha. Kaun sa din (aaj se {max_day} tak) aur time theek rahega: subah, dopahar ya shaam?",
  "hi": "नमस्ते {name}, यह Dellivery की ओर से संदेश है। आपने अपने {brand} ऑर्डर (AWB {awb}) को बाद में डिलीवर करने को कहा था। कौन सा दिन (आज से {max_day} तक) और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
  "ta": "வணக்கம் {name}, இது Dellivery. உங்கள் {brand} ஆர்டர் (AWB {awb}) ஐ பின்னர் டெலிவரி செய்யச் சொன்னீர்கள். எந்த நாள் (இன்று முதல் {max_day} வரை), எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை?"},
 "greet_ADDRESS": {
  "en": "Hi {name}, this is Dellivery. We could not deliver your {brand} order (AWB {awb}) because of an address problem. Please send the full address with house number, a nearby landmark and the 6-digit pincode.",
  "hinglish": "Namaste {name}, Dellivery se message hai. Aapke {brand} order (AWB {awb}) ke address mein problem ki wajah se delivery nahi ho payi. Kripya ghar ka number, paas ka landmark aur 6 digit pincode ke saath poora address bhejein.",
  "hi": "नमस्ते {name}, यह Dellivery की ओर से संदेश है। आपके {brand} ऑर्डर (AWB {awb}) के पते में समस्या के कारण डिलीवरी नहीं हो पाई। कृपया मकान नंबर, पास का लैंडमार्क और 6 अंकों के पिनकोड के साथ पूरा पता भेजें।",
  "ta": "வணக்கம் {name}, இது Dellivery. உங்கள் {brand} ஆர்டர் (AWB {awb}) முகவரி சிக்கலால் டெலிவரி செய்ய முடியவில்லை. வீட்டு எண், அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடுடன் முழு முகவரியை அனுப்பவும்."},
 "greet_REFUSED": {
  "en": "Hi {name}, this is Dellivery. Your {brand} order (AWB {awb}) was refused at the door. Is something wrong? We can deliver it again on a day and time you choose, or return it to the seller if you do not want it.",
  "hinglish": "Namaste {name}, Dellivery se message hai. Aapka {brand} order (AWB {awb}) darwaze par mana kar diya gaya tha. Kya koi dikkat hai? Aap din aur time batayein to dobara deliver kar sakte hain, ya nahi chahiye to seller ko wapas bhej denge.",
  "hi": "नमस्ते {name}, यह Dellivery की ओर से संदेश है। आपका {brand} ऑर्डर (AWB {awb}) दरवाज़े पर मना कर दिया गया था। क्या कोई समस्या है? आप दिन और समय बताएँ तो दोबारा डिलीवर कर सकते हैं, या नहीं चाहिए तो विक्रेता को वापस भेज देंगे।",
  "ta": "வணக்கம் {name}, இது Dellivery. உங்கள் {brand} ஆர்டர் (AWB {awb}) வாசலில் மறுக்கப்பட்டது. ஏதாவது பிரச்சனையா? நீங்கள் சொல்லும் நாள், நேரத்தில் மீண்டும் டெலிவரி செய்யலாம், வேண்டாம் என்றால் விற்பனையாளருக்குத் திருப்பி அனுப்புவோம்."},
 "greet_COD": {
  "en": "Hi {name}, this is Dellivery. Your {brand} order (AWB {awb}) could not be delivered because cash was not ready. You can pay online (prepaid) instead, or pick a new day (today to {max_day}) and time to pay cash. What would you like?",
  "hinglish": "Namaste {name}, Dellivery se message hai. Aapka {brand} order (AWB {awb}) cash ready na hone ki wajah se deliver nahi ho paya. Aap online (prepaid) pay kar sakte hain, ya naya din (aaj se {max_day} tak) aur time chunein. Kya karna chahenge?",
  "hi": "नमस्ते {name}, यह Dellivery की ओर से संदेश है। आपका {brand} ऑर्डर (AWB {awb}) नकद तैयार न होने के कारण डिलीवर नहीं हो पाया। आप ऑनलाइन (प्रीपेड) भुगतान कर सकते हैं, या नया दिन (आज से {max_day} तक) और समय चुनें। आप क्या चाहेंगे?",
  "ta": "வணக்கம் {name}, இது Dellivery. உங்கள் {brand} ஆர்டர் (AWB {awb}) பணம் தயாராக இல்லாததால் டெலிவரி ஆகவில்லை. ஆன்லைனில் (ப்ரீபெய்ட்) செலுத்தலாம், அல்லது புதிய நாள் (இன்று முதல் {max_day} வரை), நேரம் தேர்வு செய்யலாம். என்ன செய்யலாம்?"},
 "ask_slot": {
  "en": "Which day and time suits you? Days: today to {max_day} (no Sundays). Times: morning, afternoon or evening.",
  "hinglish": "Aapko kaun sa din aur time theek rahega? Din: aaj se {max_day} tak (Sunday nahi). Time: subah, dopahar ya shaam.",
  "hi": "आपको कौन सा दिन और समय ठीक रहेगा? दिन: आज से {max_day} तक (रविवार नहीं)। समय: सुबह, दोपहर या शाम।",
  "ta": "எந்த நாள், எந்த நேரம் உங்களுக்கு வசதி? நாள்: இன்று முதல் {max_day} வரை (ஞாயிறு தவிர). நேரம்: காலை, மதியம் அல்லது மாலை."},
 "ask_time": {
  "en": "Got it, {date}. Which time: morning, afternoon or evening?",
  "hinglish": "Theek hai, {date}. Kis time: subah, dopahar ya shaam?",
  "hi": "ठीक है, {date}। किस समय: सुबह, दोपहर या शाम?",
  "ta": "சரி, {date}. எந்த நேரம்: காலை, மதியம் அல்லது மாலை?"},
 "bad_date": {
  "en": "We can only deliver on {opts} (no Sundays). Which of these days works for you?",
  "hinglish": "Hum sirf {opts} ko deliver kar sakte hain (Sunday nahi). Inmein se kaun sa din theek hai?",
  "hi": "हम केवल {opts} को डिलीवर कर सकते हैं (रविवार नहीं)। इनमें से कौन सा दिन ठीक है?",
  "ta": "நாங்கள் {opts} அன்று மட்டுமே டெலிவரி செய்ய முடியும் (ஞாயிறு இல்லை). இவற்றில் எந்த நாள் வசதி?"},
 "ask_address": {
  "en": "Please send the full address with house number, a nearby landmark and the 6-digit pincode.",
  "hinglish": "Kripya ghar ka number, paas ka landmark aur 6 digit pincode ke saath poora address bhejein.",
  "hi": "कृपया मकान नंबर, पास का लैंडमार्क और 6 अंकों के पिनकोड के साथ पूरा पता भेजें।",
  "ta": "வீட்டு எண், அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடுடன் முழு முகவரியை அனுப்பவும்."},
 "ask_pincode": {
  "en": "Thanks. What is the 6-digit pincode for this address?",
  "hinglish": "Shukriya. Is address ka 6 digit pincode kya hai?",
  "hi": "धन्यवाद। इस पते का 6 अंकों का पिनकोड क्या है?",
  "ta": "நன்றி. இந்த முகவரியின் 6 இலக்க பின்கோடு என்ன?"},
 "ask_landmark": {
  "en": "Thanks. Please also share a nearby landmark so our rider can find you.",
  "hinglish": "Shukriya. Kripya paas ka koi landmark bhi batayein taaki rider aap tak pahunch sake.",
  "hi": "धन्यवाद। कृपया पास का कोई लैंडमार्क भी बताएँ ताकि राइडर आप तक पहुँच सके।",
  "ta": "நன்றி. டெலிவரி ஊழியர் கண்டுபிடிக்க அருகிலுள்ள அடையாளத்தையும் சொல்லுங்கள்."},
 "ask_house": {
  "en": "Thanks. Please include your house or flat number in the address.",
  "hinglish": "Shukriya. Kripya address mein ghar ya flat ka number bhi likhein.",
  "hi": "धन्यवाद। कृपया पते में मकान या फ्लैट नंबर भी लिखें।",
  "ta": "நன்றி. முகவரியில் வீடு அல்லது பிளாட் எண்ணையும் குறிப்பிடவும்."},
 "bad_pin": {
  "en": "The pincode {pin} is not a valid 6-digit pincode, so I have not saved it. Please send the correct 6-digit pincode.",
  "hinglish": "Pincode {pin} sahi 6 digit pincode nahi hai, isliye maine save nahi kiya. Kripya sahi 6 digit pincode bhejein.",
  "hi": "पिनकोड {pin} सही 6 अंकों का पिनकोड नहीं है, इसलिए मैंने सेव नहीं किया। कृपया सही 6 अंकों का पिनकोड भेजें।",
  "ta": "பின்கோடு {pin} சரியான 6 இலக்க பின்கோடு இல்லை, அதனால் சேமிக்கவில்லை. சரியான 6 இலக்க பின்கோடை அனுப்பவும்."},
 "pin_unserviceable": {
  "en": "Sorry, we cannot deliver to pincode {pin}. Please check it or share another pincode we can deliver to.",
  "hinglish": "Maaf kijiye, pincode {pin} par hum deliver nahi kar sakte. Kripya check karein ya koi aur pincode bhejein.",
  "hi": "क्षमा करें, पिनकोड {pin} पर हम डिलीवर नहीं कर सकते। कृपया जाँचें या कोई और पिनकोड भेजें।",
  "ta": "மன்னிக்கவும், பின்கோடு {pin} க்கு டெலிவரி செய்ய முடியாது. சரிபார்க்கவும் அல்லது வேறு பின்கோடு அனுப்பவும்."},
 "confirm_reattempt": {
  "en": "Just to confirm: we will re-deliver on {date}, {slot}. Is that correct? Reply yes to confirm.",
  "hinglish": "Confirm kar lein: hum {date}, {slot} ko dobara deliver karenge. Kya ye sahi hai? Confirm karne ke liye haan likhein.",
  "hi": "पुष्टि के लिए: हम {date}, {slot} को दोबारा डिलीवर करेंगे। क्या यह सही है? पुष्टि के लिए हाँ लिखें।",
  "ta": "உறுதிப்படுத்த: {date}, {slot} அன்று மீண்டும் டெலிவரி செய்வோம். இது சரியா? உறுதிப்படுத்த ஆம் என எழுதவும்."},
 "confirm_address": {
  "en": "Just to confirm, your address: {line1}, near {landmark}, pincode {pin}. Is that correct? Reply yes to confirm.",
  "hinglish": "Confirm kar lein, aapka address: {line1}, {landmark} ke paas, pincode {pin}. Kya ye sahi hai? Confirm karne ke liye haan likhein.",
  "hi": "पुष्टि के लिए, आपका पता: {line1}, {landmark} के पास, पिनकोड {pin}। क्या यह सही है? पुष्टि के लिए हाँ लिखें।",
  "ta": "உறுதிப்படுத்த, உங்கள் முகவரி: {line1}, {landmark} அருகில், பின்கோடு {pin}. இது சரியா? உறுதிப்படுத்த ஆம் என எழுதவும்."},
 "confirm_prepaid": {
  "en": "Just to confirm: switch this order to prepaid (online payment). A payment link will be sent. Is that correct? Reply yes to confirm.",
  "hinglish": "Confirm kar lein: is order ko prepaid (online payment) mein badal denge. Payment link bheja jayega. Kya ye sahi hai? Confirm karne ke liye haan likhein.",
  "hi": "पुष्टि के लिए: इस ऑर्डर को प्रीपेड (ऑनलाइन भुगतान) में बदल देंगे। पेमेंट लिंक भेजा जाएगा। क्या यह सही है? पुष्टि के लिए हाँ लिखें।",
  "ta": "உறுதிப்படுத்த: இந்த ஆர்டரை ப்ரீபெய்டுக்கு (ஆன்லைன் கட்டணம்) மாற்றுவோம். கட்டண இணைப்பு அனுப்பப்படும். இது சரியா? உறுதிப்படுத்த ஆம் என எழுதவும்."},
 "confirm_rto": {
  "en": "Just to confirm: you do not want this order, so we will return it to the seller. Is that correct? Reply yes to confirm.",
  "hinglish": "Confirm kar lein: aapko ye order nahi chahiye, isliye hum ise seller ko wapas bhej denge. Kya ye sahi hai? Confirm karne ke liye haan likhein.",
  "hi": "पुष्टि के लिए: आपको यह ऑर्डर नहीं चाहिए, इसलिए हम इसे विक्रेता को वापस भेज देंगे। क्या यह सही है? पुष्टि के लिए हाँ लिखें।",
  "ta": "உறுதிப்படுத்த: இந்த ஆர்டர் வேண்டாம், எனவே விற்பனையாளருக்குத் திருப்பி அனுப்புவோம். இது சரியா? உறுதிப்படுத்த ஆம் என எழுதவும்."},
 "done_reattempt": {
  "en": "Done. Your delivery is scheduled for {date}, {slot}. Thank you!",
  "hinglish": "Ho gaya. Aapki delivery {date}, {slot} ke liye schedule ho gayi hai. Shukriya!",
  "hi": "हो गया। आपकी डिलीवरी {date}, {slot} के लिए तय हो गई है। धन्यवाद!",
  "ta": "முடிந்தது. உங்கள் டெலிவரி {date}, {slot} க்கு திட்டமிடப்பட்டது. நன்றி!"},
 "done_address": {
  "en": "Done. Your address is updated. Thank you!",
  "hinglish": "Ho gaya. Aapka address update ho gaya hai. Shukriya!",
  "hi": "हो गया। आपका पता अपडेट हो गया है। धन्यवाद!",
  "ta": "முடிந்தது. உங்கள் முகவரி புதுப்பிக்கப்பட்டது. நன்றி!"},
 "done_prepaid": {
  "en": "Done. This order is now prepaid and the payment link will be sent to you. Thank you!",
  "hinglish": "Ho gaya. Ye order ab prepaid hai aur payment link aapko bhej diya jayega. Shukriya!",
  "hi": "हो गया। यह ऑर्डर अब प्रीपेड है और पेमेंट लिंक आपको भेज दिया जाएगा। धन्यवाद!",
  "ta": "முடிந்தது. இந்த ஆர்டர் இப்போது ப்ரீபெய்ட், கட்டண இணைப்பு உங்களுக்கு அனுப்பப்படும். நன்றி!"},
 "done_rto": {
  "en": "Understood, sorry for the trouble. We will return this order to the seller. Thank you for your time.",
  "hinglish": "Samajh gaye, takleef ke liye maaf kijiye. Hum ye order seller ko wapas bhej denge. Aapke samay ke liye shukriya.",
  "hi": "समझ गए, परेशानी के लिए क्षमा करें। हम यह ऑर्डर विक्रेता को वापस भेज देंगे। आपके समय के लिए धन्यवाद।",
  "ta": "புரிகிறது, சிரமத்திற்கு மன்னிக்கவும். இந்த ஆர்டரை விற்பனையாளருக்குத் திருப்பி அனுப்புவோம். உங்கள் நேரத்திற்கு நன்றி."},
 "declined": {
  "en": "No problem, nothing has been changed. Tell me what you would like: a new day and time, an address correction, prepaid, or return to the seller.",
  "hinglish": "Koi baat nahi, kuch change nahi kiya gaya. Bataiye kya chahiye: naya din aur time, address sudhaar, prepaid, ya seller ko wapas.",
  "hi": "कोई बात नहीं, कुछ बदला नहीं गया है। बताइए क्या चाहिए: नया दिन और समय, पता सुधार, प्रीपेड, या विक्रेता को वापस।",
  "ta": "பரவாயில்லை, எதுவும் மாற்றப்படவில்லை. என்ன வேண்டும் என்று சொல்லுங்கள்: புதிய நாள், நேரம், முகவரி திருத்தம், ப்ரீபெய்ட் அல்லது விற்பனையாளருக்குத் திரும்ப."},
 "reminder": {
  "en": "Hi {name}, a quick reminder about your {brand} order (AWB {awb}). Please reply so we can sort out your delivery.",
  "hinglish": "Namaste {name}, aapke {brand} order (AWB {awb}) ke baare mein ek chhota reminder. Kripya reply karein taaki hum delivery set kar sakein.",
  "hi": "नमस्ते {name}, आपके {brand} ऑर्डर (AWB {awb}) के बारे में एक छोटा रिमाइंडर। कृपया जवाब दें ताकि हम डिलीवरी तय कर सकें।",
  "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் (AWB {awb}) பற்றிய சிறு நினைவூட்டல். டெலிவரியை முடிவு செய்ய தயவுசெய்து பதிலளிக்கவும்."},
 "close_abuse": {
  "en": "I am sorry for the inconvenience. I am closing this chat now. Our ops team has been notified and can help you directly.",
  "hinglish": "Takleef ke liye maaf kijiye. Main ab ye chat band kar raha hoon. Hamari ops team ko bata diya gaya hai, wo aapki seedhe madad kar sakti hai.",
  "hi": "असुविधा के लिए क्षमा करें। मैं अब यह चैट बंद कर रहा हूँ। हमारी ऑप्स टीम को सूचित कर दिया गया है, वे आपकी सीधे मदद कर सकती है।",
  "ta": "சிரமத்திற்கு மன்னிக்கவும். இந்த உரையாடலை இப்போது முடிக்கிறேன். எங்கள் ஆப்ஸ் குழுவிற்குத் தெரிவிக்கப்பட்டுள்ளது, அவர்கள் நேரடியாக உதவ முடியும்."},
 "opt_out": {
  "en": "You have been unsubscribed. We will not message you again. Thank you.",
  "hinglish": "Aapko unsubscribe kar diya gaya hai. Hum aapko dobara message nahi karenge. Shukriya.",
  "hi": "आपको अनसब्सक्राइब कर दिया गया है। हम आपको दोबारा संदेश नहीं भेजेंगे। धन्यवाद।",
  "ta": "நீங்கள் குழுவிலகப்பட்டீர்கள். இனி உங்களுக்கு செய்தி அனுப்ப மாட்டோம். நன்றி."},
 "no_promise": {
  "en": "Sorry, I am not able to change the price or payment terms of this order. I can schedule a new delivery, or return the parcel to the seller. Which would you like?",
  "hinglish": "Maaf kijiye, main is order ki price ya payment terms nahi badal sakta. Main nayi delivery schedule kar sakta hoon, ya parcel seller ko wapas bhej sakta hoon. Aap kya chahenge?",
  "hi": "क्षमा करें, मैं इस ऑर्डर की कीमत या भुगतान की शर्तें नहीं बदल सकता। मैं नई डिलीवरी तय कर सकता हूँ, या पार्सल विक्रेता को वापस भेज सकता हूँ। आप क्या चाहेंगे?",
  "ta": "மன்னிக்கவும், இந்த ஆர்டரின் விலை அல்லது கட்டண நிபந்தனைகளை என்னால் மாற்ற முடியாது. புதிய டெலிவரியை திட்டமிடலாம், அல்லது பார்சலை விற்பனையாளருக்குத் திருப்பி அனுப்பலாம். எது வேண்டும்?"},
 "redirect": {
  "en": "I can only help with your delivery. Shall we sort it out? Please tell me a day and time for delivery, or if you want to change the address or pay online.",
  "hinglish": "Main sirf aapki delivery mein madad kar sakta hoon. Chaliye ise set karte hain. Delivery ka din aur time batayein, ya address badalna ho ya online pay karna ho to batayein.",
  "hi": "मैं केवल आपकी डिलीवरी में मदद कर सकता हूँ। चलिए इसे तय करते हैं। डिलीवरी का दिन और समय बताएँ, या पता बदलना हो या ऑनलाइन भुगतान करना हो तो बताएँ।",
  "ta": "உங்கள் டெலிவரி தொடர்பாக மட்டுமே என்னால் உதவ முடியும். அதை முடிவு செய்வோம். டெலிவரிக்கான நாள், நேரம் சொல்லுங்கள், அல்லது முகவரி மாற்ற அல்லது ஆன்லைனில் செலுத்த வேண்டுமா என்று சொல்லுங்கள்."},
 "thanks": {
  "en": "You are welcome. Your details are saved.",
  "hinglish": "Aapka swagat hai. Aapki details save ho gayi hain.",
  "hi": "आपका स्वागत है। आपकी जानकारी सेव हो गई है।",
  "ta": "வரவேற்கிறோம். உங்கள் விவரங்கள் சேமிக்கப்பட்டன."},
 "not_available": {
  "en": "Sorry, that option is not available for this order. I can schedule a new delivery or correct the address instead. What would you like?",
  "hinglish": "Maaf kijiye, ye option is order ke liye available nahi hai. Main nayi delivery schedule kar sakta hoon ya address theek kar sakta hoon. Aap kya chahenge?",
  "hi": "क्षमा करें, यह विकल्प इस ऑर्डर के लिए उपलब्ध नहीं है। मैं नई डिलीवरी तय कर सकता हूँ या पता ठीक कर सकता हूँ। आप क्या चाहेंगे?",
  "ta": "மன்னிக்கவும், இந்த ஆர்டருக்கு அந்த விருப்பம் இல்லை. புதிய டெலிவரியை திட்டமிடலாம் அல்லது முகவரியைத் திருத்தலாம். என்ன வேண்டும்?"},
 "tms_fail": {
  "en": "I could not save that just now. Our ops team has been notified and will take care of it.",
  "hinglish": "Main abhi ise save nahi kar paya. Hamari ops team ko bata diya gaya hai, wo ise sambhal legi.",
  "hi": "मैं अभी इसे सेव नहीं कर पाया। हमारी ऑप्स टीम को सूचित कर दिया गया है, वे इसे संभाल लेंगे।",
  "ta": "இதை இப்போது சேமிக்க முடியவில்லை. எங்கள் ஆப்ஸ் குழுவிற்குத் தெரிவிக்கப்பட்டுள்ளது, அவர்கள் பார்த்துக்கொள்வார்கள்."},
}


def render(key, lang, **kw):
    lang = lang if lang in LANGS else "en"
    kw.setdefault("name", "")
    kw.setdefault("brand", "")
    return T[key][lang].format(**kw)


def slot_word(lang, slot):
    return SLOTW.get(lang, SLOTW["en"]).get(slot, slot)
