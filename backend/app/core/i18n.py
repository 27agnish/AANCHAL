"""Backend 23-language resolution and localized API/notification message helper."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import Request

SUPPORTED_LANG_CODES: tuple[str, ...] = (
    "en", "as", "bn", "brx", "doi", "gu", "hi", "kn", "ks", "kok", "mai",
    "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur",
)

LANG_ALIASES: dict[str, str] = {
    "english": "en", "eng": "en",
    "assamese": "as", "asm": "as",
    "bengali": "bn", "bangla": "bn", "ben": "bn",
    "bodo": "brx",
    "dogri": "doi",
    "gujarati": "gu", "guj": "gu",
    "hindi": "hi", "hin": "hi",
    "kannada": "kn", "kan": "kn",
    "kashmiri": "ks", "kas": "ks",
    "konkani": "kok",
    "maithili": "mai",
    "malayalam": "ml", "mal": "ml",
    "manipuri": "mni", "meitei": "mni",
    "marathi": "mr", "mar": "mr",
    "nepali": "ne", "nep": "ne",
    "odia": "or", "oriya": "or", "ori": "or",
    "punjabi": "pa", "panjabi": "pa", "pan": "pa",
    "sanskrit": "sa", "san": "sa",
    "santali": "sat", "santhali": "sat",
    "sindhi": "sd", "snd": "sd",
    "tamil": "ta", "tam": "ta",
    "telugu": "te", "tel": "te",
    "urdu": "ur", "urd": "ur",
}


def normalize_lang_code(raw: str | None) -> str:
    """Normalize header/query/profile language values into one of the 23 supported codes."""
    if not raw:
        return "en"
    for part in str(raw).split(","):
        token = part.split(";")[0].strip().lower().replace("_", "-")
        if not token:
            continue
        primary = token.split("-")[0]
        if token in SUPPORTED_LANG_CODES:
            return token
        if primary in SUPPORTED_LANG_CODES:
            return primary
        if token in LANG_ALIASES:
            return LANG_ALIASES[token]
        if primary in LANG_ALIASES:
            return LANG_ALIASES[primary]
    return "en"


def resolve_request_lang(
    request: Request | None = None,
    *,
    explicit_lang: str | None = None,
    mother_lang: str | None = None,
) -> str:
    """Determine request language from query -> X-Aanchal-Lang -> Accept-Language -> mother preference."""
    if explicit_lang:
        return normalize_lang_code(explicit_lang)
    if request is not None:
        q_lang = request.query_params.get("lang")
        if q_lang:
            return normalize_lang_code(q_lang)
        x_lang = request.headers.get("X-Aanchal-Lang") or request.headers.get("x-aanchal-lang")
        if x_lang:
            return normalize_lang_code(x_lang)
        accept = request.headers.get("Accept-Language")
        if accept:
            resolved = normalize_lang_code(accept)
            if resolved != "en" or "en" in accept.lower():
                return resolved
    if mother_lang:
        return normalize_lang_code(mother_lang)
    return "en"


# Complete 23-language backend error & workflow message bundles
MESSAGES: dict[str, dict[str, str]] = {
    "UNAUTHENTICATED": {
        "en": "Authentication credentials are required.",
        "as": "প্ৰমাণীকৰণৰ তথ্য আৱশ্যক।",
        "bn": "প্রমাণীকরণ তথ্য প্রয়োজন।",
        "brx": "थांनाय फोरमानथिया गोनांथार।",
        "doi": "परमाणिकरण जानकारी जरूरी ऐ।",
        "gu": "પ્રમાણીકરણ વિગતો જરૂરી છે.",
        "hi": "प्रमाणीकरण जानकारी आवश्यक है।",
        "kn": "ದೃಢೀಕರಣ ವಿವರಗಳು ಅಗತ್ಯವಿದೆ.",
        "ks": "तसदीक़ी मालूमात ज़रूरी छ।",
        "kok": "प्रमाणीकरण माहिती गरजेची आसा.",
        "mai": "प्रमाणीकरण जानकारी आवश्यक अछि।",
        "ml": "ആധികാരികത തെളിയിക്കുന്ന വിവരങ്ങൾ ആവശ്യമാണ്.",
        "mni": "শকখঙদোকপগী মরম মথৌ তাই।",
        "mr": "प्रमाणीकरण तपशील आवश्यक आहेत.",
        "ne": "प्रमाणीकरण विवरण आवश्यक छ।",
        "or": "ପ୍ରମାଣୀକରଣ ତଥ୍ୟ ଆବଶ୍ୟକ।",
        "pa": "ਪ੍ਰਮਾਣਿਕਤਾ ਜਾਣਕਾਰੀ ਲੋੜੀਂਦੀ ਹੈ।",
        "sa": "प्रमाणीकरण-विवरणम् आवश्यकम् अस्ति।",
        "sat": "ᱯᱚᱨᱢᱟᱱ ᱠᱟᱛᱷᱟ ᱞᱟᱹᱠᱛᱤ ᱢᱮᱱᱟᱜᱼᱟ᱾",
        "sd": "تصديق جي معلومات ضروري آهي / प्रमाणीकरण जानकारी ज़रूरी आहि।",
        "ta": "அங்கீகார விவரங்கள் தேவை.",
        "te": "ధృవీకరణ వివరాలు అవసరం.",
        "ur": "توثیقی اسناد درکار ہیں۔",
    },
    "INVALID_SESSION": {
        "en": "Invalid or expired authentication token.",
        "as": "অবৈধ বা ম্যাদ উকলি যোৱা প্ৰমাণীকৰণ টোকেন।",
        "bn": "অবৈধ বা মেয়াদোত্তীর্ণ সেশন টোকেন।",
        "brx": "गोरोन्थि एबा सम बारनाय टकेन।",
        "doi": "गलत जां मियाद खत्म होआ टोकन।",
        "gu": "અમાન્ય અથવા સમાપ્ત થયેલ સત્ર ટોકન.",
        "hi": "अमान्य या समाप्त हो चुका सत्र टोकन।",
        "kn": "ಅಮಾನ್ಯ ಅಥವಾ ಅವಧಿ ಮೀರಿದ ಟೋಕನ್.",
        "ks": "गलत या मियाद ख़तम टोकन।",
        "kok": "अमान्य वा मुदत सोंपिल्लें टोकन.",
        "mai": "अमान्य वा समाप्त भेल सत्र टोकन।",
        "ml": "അസാധുവായ അല്ലെങ്കിൽ കാലഹരണപ്പെട്ട ടോക്കൺ.",
        "mni": "চৎনদ্রবা নত্রগা মতম লোইরবা তোকেেন।",
        "mr": "अवैध किंवा मुदत संपलेला टोकन.",
        "ne": "अवैध वा म्याद सकिएको टोकन।",
        "or": "ଅବୈଧ କିମ୍ବା ଅବଧି ସରିଯାଇଥିବା ଟୋକେନ୍।",
        "pa": "ਅਵੈਧ ਜਾਂ ਮਿਆਦ ਪੁੱਗਿਆ ਟੋਕਨ।",
        "sa": "अमान्यं समाप्तं वा सत्र-सङ्केतकम्।",
        "sat": "ᱵᱟᱝ ᱴᱷᱤᱠ ᱥᱮ ᱚᱠᱛᱚ ᱪᱟᱵᱟ ᱴᱚᱠᱮᱱ᱾",
        "sd": "नाकाबिले कबूल या खत्म थियल टोकन।",
        "ta": "தவறான அல்லது காலாவதியான டோக்கன்.",
        "te": "చెల్లని లేదా గడువు ముగిసిన టోకెన్.",
        "ur": "غلط یا میعاد ختم شدہ سیشن ٹوکن۔",
    },
    "VALIDATION_ERROR": {
        "en": "Request validation failed. Please review your input fields.",
        "as": "অনুৰোধ বৈধতা বিফল হ'ল। অনুগ্ৰহ কৰি তথ্য পৰীক্ষা কৰক।",
        "bn": "তথ্য যাচাইকরণ ব্যর্থ হয়েছে। অনুগ্রহ করে ইনপুট পরীক্ষা করুন।",
        "brx": "दाबि फोथायनाय फेलें जाबाय। अननानै थिसननायखौ नाय।",
        "doi": "डेटा जांच असफल रेही। किरपा करियै जानकारी जांचो।",
        "gu": "માહિતી ચકાસણી નિષ્ફળ ગઈ. કૃપા કરીને વિગતો તપાસો.",
        "hi": "डेटा सत्यापन विफल रहा। कृपया दर्ज जानकारी जाँचें।",
        "kn": "ಮಾಹಿತಿ ಪರಿಶೀಲನೆ ವಿಫಲವಾಗಿದೆ. ದಯವಿಟ್ಟು ವಿವರಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
        "ks": "जानकारी जांच नाकाम गे। मेहरबॉनी करिथ वुछिव।",
        "kok": "म्हायती तपासणी अपेशी थारली. उपकार करून तपशील तपासचो.",
        "mai": "डेटा सत्यापन विफल रहल। कृपया अपन जानकारी जाँचू।",
        "ml": "വിവര പരിശോധന പരാജയപ്പെട്ടു. ദയവായി വിവരങ്ങൾ പരിശോധിക്കുക.",
        "mni": "দেতা চেক তৌবা মাংজরে। চানবিদুনা নহাক্কী মরোল য়েংবিয়ু।",
        "mr": "माहिती तपासणी अयशस्वी झाली. कृपया तपशील तपासा.",
        "ne": "डेटा प्रमाणीकरण असफल भयो। कृपया विवरण जाँच गर्नुहोस्।",
        "or": "ତଥ୍ୟ ଯାଞ୍ଚ ବିଫଳ ହେଲା। ଦୟାକରି ବିବରଣୀ ଯାଞ୍ଚ କରନ୍ତୁ।",
        "pa": "ਜਾਣਕਾਰੀ ਜਾਂਚ ਅਸਫਲ ਰਹੀ। ਕਿਰਪਾ ਕਰਕੇ ਵੇਰਵੇ ਜਾਂਚੋ।",
        "sa": "दत्तांश-सत्यापनं विफलम्। कृपया प्रविष्ट-विवरणं परीक्षताम्।",
        "sat": "ᱰᱟᱴᱟ ᱡᱟᱸᱪ ᱵᱟᱝ ᱦᱩᱭ ᱞᱮᱱᱟ᱾ ᱫᱟᱭᱟᱠᱟᱛᱮ ᱚᱞ ᱟᱠᱟᱱ ᱠᱟᱛᱷᱟ ᱧᱮᱞ ᱢᱮ᱾",
        "sd": "डेटा जी जांच नाकाम थई। महिरबानी करे पंहिंजो विवरण जाँचो।",
        "ta": "தகவல் சரிபார்ப்பு தோல்வியடைந்தது. உள்ளீடுகளைச் சரிபார்க்கவும்.",
        "te": "డేటా నిర్ధారణ విఫలమైంది. దయచేసి వివరాలను తనిఖీ చేయండి.",
        "ur": "درخواست کی تصدیق ناکام رہی۔ براہِ کرم اپنی معلومات چیک کریں۔",
    },
    "DATABASE_UNAVAILABLE": {
        "en": "Database service is currently unavailable. Verify database connectivity and schema setup.",
        "as": "ডাটাবেইচ সেৱা বৰ্তমান উপলব্ধ নহয়।",
        "bn": "ডাটাবেস পরিষেবা এই মুহূর্তে উপলব্ধ নয়।",
        "brx": "डाटाबेस सेवा दासान्दे मोननाय नङा।",
        "doi": "डेटाबेस सेवा हुण उपलब्ध नेईं ऐ।",
        "gu": "ડેટાબેઝ સેવા હાલમાં ઉપલબ્ધ નથી.",
        "hi": "डेटाबेस सेवा अभी उपलब्ध नहीं है।",
        "kn": "ಡೇಟಾಬೇಸ್ ಸೇವೆ ಪ್ರಸ್ತುತ ಲಭ್ಯವಿಲ್ಲ.",
        "ks": "डेटाबेस सेवा वुनि दस्तियाब छि न।",
        "kok": "डेटाबेस सेवा सध्या उपलब्ध ना.",
        "mai": "डेटाबेस सेवा एखन उपलब्ध नहि अछि।",
        "ml": "ഡാറ്റാബേസ് സേവനം നിലവിൽ ലഭ്യമല്ല.",
        "mni": "দেতাবেজ সর্ভিস হৌজিক ফংদে।",
        "mr": "डेटाबेस सेवा सध्या उपलब्ध नाही.",
        "ne": "डेटाबेस सेवा हाल उपलब्ध छैन।",
        "or": "ଡାଟାବେସ୍ ସେବା ବର୍ତ୍ତମାନ ଉପଲବ୍ଧ ନାହିଁ।",
        "pa": "ਡੇਟਾਬੇਸ ਸੇਵਾ ਇਸ ਵੇਲੇ ਉਪਲਬਧ ਨਹੀਂ ਹੈ।",
        "sa": "दत्तांशकोश-सेवा सम्प्रति अनुपलब्धा अस्ति।",
        "sat": "ᱰᱟᱴᱟᱵᱮᱥ ᱥᱮᱵᱟ ᱱᱤᱛᱚᱜ ᱵᱟᱝ ᱧᱟᱢᱚᱜ ᱠᱟᱱᱟ᱾",
        "sd": "डेटाबेस सेवा हाणे उपलब्ध नाहि।",
        "ta": "தரவுத்தள சேவை தற்போது கிடைக்கவில்லை.",
        "te": "డేటాబేస్ సేవ ప్రస్తుతం అందుబాటులో లేదు.",
        "ur": "ڈیٹا بیس سروس فی الحال دستیاب نہیں ہے۔",
    },
    "AUTH_LOGGED_IN": {
        "en": "Signed in successfully.",
        "as": "সফলতাৰে ছাইন ইন কৰা হ'ল।",
        "bn": "সফলভাবে সাইন ইন হয়েছে।",
        "brx": "मोजाङै साइन इन जाबाय।",
        "doi": "सफलता कन्नै साइन इन होया।",
        "gu": "સફળતાપૂર્વક સાઇન ઇન થયું.",
        "hi": "सफलतापूर्वक साइन इन हो गया।",
        "kn": "ಯಶಸ್ವಿಯಾಗಿ ಸೈನ್ ಇನ್ ಆಗಿದೆ.",
        "ks": "कामयाबी सान साइन इन सपदुव।",
        "kok": "यशस्वीरीत्या सायन इन जाला.",
        "mai": "सफलतापूर्वक साइन इन भऽ गेल।",
        "ml": "വിജയകരമായി സൈൻ ഇൻ ചെയ്തു.",
        "mni": "মাংহন্দনা সাইন ইন তৌরে।",
        "mr": "यशस्वीरित्या साइन इन झाले.",
        "ne": "सफलतापूर्वक साइन इन भयो।",
        "or": "ସଫଳତାର ସହିତ ସାଇନ୍ ଇନ୍ ହେଲା।",
        "pa": "ਸਫਲਤਾਪੂਰਵਕ ਸਾਈਨ ਇਨ ਹੋ ਗਿਆ।",
        "sa": "सफलतया प्रवेशः सम्पन्नः।",
        "sat": "ᱥᱟᱯᱷᱟᱞ ᱥᱟᱶ ᱥᱟᱭᱤᱱ ᱤᱱ ᱮᱱᱟ᱾",
        "sd": "सफलता सां साइन इन थ्यो।",
        "ta": "வெற்றிகரமாக உள்நுழைந்தது.",
        "te": "విజయవంతంగా సైన్ ఇన్ అయింది.",
        "ur": "کامیابی سے سائن ان ہو گیا۔",
    },
    "AUTH_REGISTERED": {
        "en": "Account registered successfully.",
        "as": "একাউণ্ট সফলতাৰে পঞ্জীয়ন কৰা হ'ল।",
        "bn": "অ্যাকাউন্ট সফলভাবে নিবন্ধিত হয়েছে।",
        "brx": "एकाउन्ट मोजाङै रेजिष्टार जाबाय।",
        "doi": "खाता सफलता कन्नै दर्ज होया।",
        "gu": "ખાતું સફળતાપૂર્વક નોંધાયું.",
        "hi": "खाता सफलतापूर्वक पंजीकृत हो गया।",
        "kn": "ಖಾತೆ ಯಶಸ್ವಿಯಾಗಿ ನೋಂದಾಯಿಸಲಾಗಿದೆ.",
        "ks": "खात कामयाबी सान दर्ज गोव।",
        "kok": "खातें यशस्वीरीत्या नोंदणी जालें.",
        "mai": "खाता सफलतापूर्वक पंजीकृत भऽ गेल।",
        "ml": "അക്കൗണ്ട് വിജയകരമായി രജിസ്റ്റർ ചെയ്തു.",
        "mni": "একাউন্ত মায়পাক্না রেজিস্তর তৌরে।",
        "mr": "खाते यशस्वीरित्या नोंदणीकृत झाले.",
        "ne": "खाता सफलतापूर्वक दर्ता भयो।",
        "or": "ଖାତା ସଫଳତାର ସହିତ ପଞ୍ଜୀକୃତ ହେଲା।",
        "pa": "ਖਾਤਾ ਸਫਲਤਾਪੂਰਵਕ ਰਜਿਸਟਰ ਹੋ ਗਿਆ।",
        "sa": "लेखा सफलतया पञ्जीकृता।",
        "sat": "ᱮᱠᱟᱣᱩᱱᱴ ᱥᱟᱯᱷᱟᱞ ᱛᱮ ᱨᱮᱡᱤᱥᱴᱟᱨ ᱮᱱᱟ᱾",
        "sd": "खातो सफलता सां रजिस्टर थ्यो।",
        "ta": "கணக்கு வெற்றிகரமாகப் பதிவு செய்யப்பட்டது.",
        "te": "ఖాతా విజయవంతంగా నమోదైంది.",
        "ur": "اکاؤنٹ کامیابی سے رجسٹر ہو گیا۔",
    },
    "BOOKING_CONFIRMED_TITLE": {
        "en": "Appointment Confirmed ({token})",
        "as": "সাক্ষাৎ নিশ্চিত ({token})",
        "bn": "অ্যাপয়েন্টমেন্ট নিশ্চিত ({token})",
        "brx": "अपोइन्टमेन्ट थि जाबाय ({token})",
        "doi": "अपॉइंटमेंट पक्की ({token})",
        "gu": "મુલાકાત નિશ્ચિત ({token})",
        "hi": "अपॉइंटमेंट पुष्ट ({token})",
        "kn": "ಅಪಾಯಿಂಟ್‌ಮೆಂಟ್ ದೃಢಪಟ್ಟಿದೆ ({token})",
        "ks": "अपॉइंटमेंट पक्की गय ({token})",
        "kok": "अपॉइंटमेंट नक्की जाली ({token})",
        "mai": "अपॉइंटमेंट पक्का भेल ({token})",
        "ml": "അപ്പോയിന്റ്മെന്റ് ഉറപ്പിച്ചു ({token})",
        "mni": "এপোইন্তমেন্ত চপ চারে ({token})",
        "mr": "अपॉइंटमेंट निश्चित ({token})",
        "ne": "अपोइन्टमेन्ट पक्का भयो ({token})",
        "or": "ସାକ୍ଷାତକାର ନିଶ୍ଚିତ ({token})",
        "pa": "ਅਪਾਇੰਟਮੈਂਟ ਪੱਕੀ ਹੋਈ ({token})",
        "sa": "दर्शनं निश्चितम् ({token})",
        "sat": "ᱵᱷᱮᱴ ᱴᱷᱤᱠ ᱟᱠᱟᱱᱟ ({token})",
        "sd": "अपॉइंटमेंट पकी थई ({token})",
        "ta": "சந்திப்பு உறுதி செய்யப்பட்டது ({token})",
        "te": "అపాయింట్‌మెంట్ ఖరారైంది ({token})",
        "ur": "ملاقات کی تصدیق ہو گئی ({token})",
    },
    "BOOKING_CONFIRMED_BODY": {
        "en": "Scheduled at {facility} ({slot}).",
        "as": "{facility} ত সময় নিৰ্ধাৰণ কৰা হৈছে ({slot})।",
        "bn": "{facility}-এ নির্ধারিত ({slot})।",
        "brx": "{facility} आव थि जाबाय ({slot})।",
        "doi": "{facility} च तय होया ({slot})।",
        "gu": "{facility} ખાતે નિર્ધારિત ({slot}).",
        "hi": "{facility} पर निर्धारित ({slot})।",
        "kn": "{facility} ನಲ್ಲಿ ನಿಗದಿಯಾಗಿದೆ ({slot}).",
        "ks": "{facility} मंज़ तय ({slot})।",
        "kok": "{facility} हांगा थारलां ({slot}).",
        "mai": "{facility} मे निर्धारित ({slot})।",
        "ml": "{facility}-ൽ നിശ്ചയിച്ചു ({slot}).",
        "mni": "{facility} দা লেপ্পে ({slot})।",
        "mr": "{facility} येथे नियोजित ({slot}).",
        "ne": "{facility} मा तय गरियो ({slot})।",
        "or": "{facility} ରେ ନିର୍ଦ୍ଧାରିତ ({slot})।",
        "pa": "{facility} ਵਿਖੇ ਤੈਅ ਹੋਇਆ ({slot})।",
        "sa": "{facility} अत्र निश्चितम् ({slot})।",
        "sat": "{facility} ᱨᱮ ᱴᱷᱤᱠ ᱟᱠᱟᱱᱟ ({slot})᱾",
        "sd": "{facility} ते तय थियल ({slot})।",
        "ta": "{facility}-இல் திட்டமிடப்பட்டது ({slot}).",
        "te": "{facility} లో షెడ్యూల్ చేయబడింది ({slot}).",
        "ur": "{facility} پر طے پایا ({slot})۔",
    },
    "SOS_ALERT_TITLE": {
        "en": "EMERGENCY SOS: {emergencyType}",
        "as": "জৰুৰী SOS: {emergencyType}",
        "bn": "জরুরি SOS: {emergencyType}",
        "brx": "गोख्रों SOS: {emergencyType}",
        "doi": "एमरजेंसी SOS: {emergencyType}",
        "gu": "ઇમરજન્સી SOS: {emergencyType}",
        "hi": "आपातकालीन SOS: {emergencyType}",
        "kn": "ತುರ್ತು SOS: {emergencyType}",
        "ks": "फ़ौरी SOS: {emergencyType}",
        "kok": "ताकतिकेचो SOS: {emergencyType}",
        "mai": "आपातकालीन SOS: {emergencyType}",
        "ml": "അടിയന്തര SOS: {emergencyType}",
        "mni": "ইমর্জেন্সী SOS: {emergencyType}",
        "mr": "तातडीचा SOS: {emergencyType}",
        "ne": "आपत्कालीन SOS: {emergencyType}",
        "or": "ଜରୁରୀ SOS: {emergencyType}",
        "pa": "ਐਮਰਜੈਂਸੀ SOS: {emergencyType}",
        "sa": "आपात् SOS: {emergencyType}",
        "sat": "ᱤᱢᱟᱨᱡᱮᱱᱥᱤ SOS: {emergencyType}",
        "sd": "एमरजेंसी SOS: {emergencyType}",
        "ta": "அவசர SOS: {emergencyType}",
        "te": "అత్యవసర SOS: {emergencyType}",
        "ur": "ہنگامی SOS: {emergencyType}",
    },
    "SOS_ALERT_BODY": {
        "en": "SOS logged near {facility}. Immediate clinical attention required.",
        "as": "{facility}-ৰ ওচৰত SOS পঞ্জীয়ন কৰা হৈছে। তৎক্ষণাৎ চিকিৎসা সহায় প্ৰয়োজন।",
        "bn": "{facility}-এর কাছে SOS নথিভুক্ত হয়েছে। জরুরি চিকিৎসা সহায়তা প্রয়োজন।",
        "brx": "{facility} खाथियाव SOS नोंथाइ जाबाय। थाबैनो फाहामथाय नांगौ।",
        "doi": "{facility} नेड़े SOS दर्ज होया। तुरंत डाक्टरी मदद जरूरी ऐ।",
        "gu": "{facility} નજીક SOS નોંધાયો છે. તાત્કાલિક તબીબી સહાય જરૂરી છે.",
        "hi": "{facility} के पास SOS दर्ज हुआ है। तुरंत चिकित्सीय सहायता आवश्यक है।",
        "kn": "{facility} ಬಳಿ SOS ದಾಖಲಾಗಿದೆ. ತಕ್ಷಣ ವೈದ್ಯಕೀಯ ಗಮನ ಅಗತ್ಯ.",
        "ks": "{facility} नज़दीक SOS दर्ज गोव। फौरन डॉक्टरी मदद ज़रूरी छ।",
        "kok": "{facility} लागीं SOS नोंद जाला. रोखड्याच वैजकी मदतीची गरज आसा.",
        "mai": "{facility} लग SOS दर्ज भेल अछि। तुरंत चिकित्सीय मदद आवश्यक अछि।",
        "ml": "{facility} സമീപം SOS രേഖപ്പെടുത്തി. ഉടൻ വൈദ്യസഹായം ആവശ്യമാണ്.",
        "mni": "{facility} মনাক্তা SOS চংশিল্লে। খুদক্তা মেদিকেল মতেং মথৌ তাই।",
        "mr": "{facility} जवळ SOS नोंदवला आहे. तातडीने वैद्यकीय मदत आवश्यक आहे.",
        "ne": "{facility} नजिक SOS दर्ता भएको छ। तुरुन्त स्वास्थ्य सहायता आवश्यक छ।",
        "or": "{facility} ନିକଟରେ SOS ପଞ୍ଜୀକୃତ ହୋଇଛି। ତୁରନ୍ତ ଡାକ୍ତରୀ ସହାୟତା ଆବଶ୍ୟକ।",
        "pa": "{facility} ਨੇੜੇ SOS ਦਰਜ ਹੋਇਆ ਹੈ। ਤੁਰੰਤ ਡਾਕਟਰੀ ਸਹਾਇਤਾ ਲੋੜੀਂਦੀ ਹੈ।",
        "sa": "{facility} निकटे SOS अङ्कितः। सद्यः चिकित्सा-सहायता आवश्यकी।",
        "sat": "{facility} ᱥᱩᱨ ᱨᱮ SOS ᱚᱞ ᱟᱠᱟᱱᱟ᱾ ᱞᱚᱜᱚᱱ ᱰᱟᱠᱛᱚᱨᱤ ᱜᱚᱲᱚ ᱞᱟᱹᱠᱛᱤ ᱢᱮᱱᱟᱜᱼᱟ᱾",
        "sd": "{facility} विझो SOS दर्ज थ्यो आहि। तुरंत डाक्टरी मदद जी ज़रूरत आहि।",
        "ta": "{facility} அருகே SOS பதிவாகியுள்ளது. உடனடி மருத்துவ உதவி தேவை.",
        "te": "{facility} వద్ద SOS నమోదైంది. వెంటనే వైద్య సహాయం అవసరం.",
        "ur": "{facility} کے قریب SOS درج ہوا ہے۔ فوری طبی توجہ درکار ہے۔",
    },
    "CHECKUP_URGENT_TITLE": {
        "en": "Urgent Antenatal Checkup Alert",
        "as": "জৰুৰী প্ৰসৱপূৰ্ব পৰীক্ষা সতৰ্কতা",
        "bn": "জরুরি প্রসবপূর্ব পরীক্ষা সতর্কতা",
        "brx": "गोख्रों ANC आन्जाद सांग्रांथि",
        "doi": "जरूरी प्रसवपूर्व जांच अलर्ट",
        "gu": "તાત્કાલિક પ્રસૂતિપૂર્વ તપાસ ચેતવણી",
        "hi": "आपातकालीन प्रसवपूर्व जाँच अलर्ट",
        "kn": "ತುರ್ತು ಗರ್ಭಿಣಿ ತಪಾಸಣೆ ಎಚ್ಚರಿಕೆ",
        "ks": "फ़ौरी ANC जांच ख़बरदार",
        "kok": "तातडीची प्रसूतीपूर्व तपासणी शिटकावणी",
        "mai": "आपातकालीन ANC जाँच अलर्ट",
        "ml": "അടിയന്തര ഗർഭകാല പരിശോധന മുന്നറിയിപ്പ്",
        "mni": "অথুবা ANC চেকআপ পাউজেল",
        "mr": "तातडीची प्रसूतीपूर्व तपासणी सूचना",
        "ne": "अत्यावश्यक प्रसूतिपूर्व जाँच चेतावनी",
        "or": "ଜରୁରୀ ପ୍ରସବପୂର୍ବ ପରୀକ୍ଷା ସତର୍କତା",
        "pa": "ਤੁਰੰਤ ਜਣੇਪੇ ਤੋਂ ਪਹਿਲਾਂ ਜਾਂਚ ਚੇਤਾਵਨੀ",
        "sa": "आपात्-प्रसवपूर्व-परीक्षण-सूचना",
        "sat": "ᱞᱚᱜᱚᱱ ᱜᱟᱹᱵᱷᱤᱱ ᱡᱟᱸᱪ ᱥᱟᱱᱫᱮᱥ",
        "sd": "ज़रूरी ANC जांच अलर्ट",
        "ta": "அவசர மகப்பேறு பரிசோதனை எச்சரிக்கை",
        "te": "అత్యవసర గర్భిణి పరీక్ష హెచ్చరిక",
        "ur": "ہنگامی قبل از پیدائش چیک اپ الرٹ",
    },
    "CHECKUP_URGENT_BODY": {
        "en": "Your recent checkup requires prompt PHC doctor review. Please visit your nearest PHC or contact your ASHA worker.",
        "as": "আপোনাৰ শেহতীয়া পৰীক্ষাত তৎক্ষণাৎ PHC চিকিৎসকৰ পৰামৰ্শ প্ৰয়োজন।",
        "bn": "আপনার সাম্প্রতিক পরীক্ষায় দ্রুত PHC ডাক্তারের পরামর্শ প্রয়োজন।",
        "brx": "नोंथांनि दानदिसे आन्जादनि थाखाय थाबैनो PHC डक्टरनि राय नांगौ।",
        "doi": "तुंदी ताज़ा जांच लेई तुरंत PHC डॉक्टर दी सलाह जरूरी ऐ।",
        "gu": "તમારી તાજેતરની તપાસ માટે તાત્કાલિક PHC ડૉક્ટરની સમીક્ષા જરૂરી છે.",
        "hi": "आपकी हालिया जाँच में तुरंत PHC डॉक्टर की समीक्षा आवश्यक है। कृपया नजदीकी PHC जाएँ।",
        "kn": "ನಿಮ್ಮ ಇತ್ತೀಚಿನ ತಪಾಸಣೆಗೆ ತಕ್ಷಣ PHC ವೈದ್ಯರ ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿದೆ.",
        "ks": "तुहुंदि ताज़ा जांच खॉत्र फौरन PHC डॉक्टरुक सलाह ज़रूरी छ।",
        "kok": "तुमच्या ताज्या तपासणेंत रोखड्याच PHC दोतोराच्या सल्ल्याची गरज आसा.",
        "mai": "अहाँक हालिया जाँच मे तुरंत PHC डॉक्टर केर समीक्षा आवश्यक अछि।",
        "ml": "നിങ്ങളുടെ സമീപകാല പരിശോധനയ്ക്ക് ഉടൻ PHC ഡോക്ടറുടെ പരിശോധന ആവശ്യമാണ്.",
        "mni": "নহাক্কী অনৌবা চেকআপতা খুদক্তা PHC দোক্তরগী য়েংশিনবা মথৌ তাই।",
        "mr": "तुमच्या अलीकडील तपासणीसाठी त्वरित PHC डॉक्टरांचा सल्ला आवश्यक आहे.",
        "ne": "तपाईंको हालको जाँचमा तुरुन्त PHC डाक्टरको समीक्षा आवश्यक छ।",
        "or": "ଆପଣଙ୍କ ସାମ୍ପ୍ରତିକ ପରୀକ୍ଷା ପାଇଁ ତୁରନ୍ତ PHC ଡାକ୍ତରଙ୍କ ପରାମର୍ଶ ଆବଶ୍ୟକ।",
        "pa": "ਤੁਹਾਡੀ ਹਾਲੀਆ ਜਾਂਚ ਲਈ ਤੁਰੰਤ PHC ਡਾਕਟਰ ਦੀ ਸਲਾਹ ਲੋੜੀਂਦੀ ਹੈ।",
        "sa": "भवत्याः नवीनतम-परीक्षणे सद्यः PHC वैद्य-परामर्शः आवश्यकः।",
        "sat": "ᱟᱢᱟᱜ ᱱᱟᱣᱟ ᱡᱟᱸᱪ ᱨᱮ ᱞᱚᱜᱚᱱ PHC ᱰᱟᱠᱛᱚᱨᱟᱜ ᱧᱮᱞ ᱞᱟᱹᱠᱛᱤ ᱢᱮᱱᱟᱜᱼᱟ᱾",
        "sd": "तव्हांजी ताज़ी जांच लाइ तुरंत PHC डॉक्टर जी राय ज़रूरी आहि।",
        "ta": "உங்கள் சமீபத்திய பரிசோதனைக்கு உடனடியாக PHC மருத்துவரின் ஆய்வு தேவை.",
        "te": "మీ తాజా పరీక్షకు వెంటనే PHC డాక్టర్ సమీక్ష అవసరం.",
        "ur": "آپ کے حالیہ معائنے کے لیے فوری PHC ڈاکٹر کا جائزہ درکار ہے۔",
    },
    "REFERRAL_NEW_TITLE": {
        "en": "New {priority} Referral: {mother}",
        "as": "নতুন {priority} ৰেফাৰেল: {mother}",
        "bn": "নতুন {priority} রেফারেল: {mother}",
        "brx": "गोदान {priority} रेफारेल: {mother}",
        "doi": "नमां {priority} रेफरल: {mother}",
        "gu": "નવું {priority} રેફરલ: {mother}",
        "hi": "नया {priority} रेफरल: {mother}",
        "kn": "ಹೊಸ {priority} ರೆಫರಲ್: {mother}",
        "ks": "नोव {priority} रेफ़रल: {mother}",
        "kok": "नवें {priority} रेफरल: {mother}",
        "mai": "नव {priority} रेफरल: {mother}",
        "ml": "പുതിയ {priority} റഫറൽ: {mother}",
        "mni": "অনৌবা {priority} রেফরেল: {mother}",
        "mr": "नवीन {priority} रेफरल: {mother}",
        "ne": "नयाँ {priority} रेफरल: {mother}",
        "or": "ନୂତନ {priority} ରେଫରାଲ୍: {mother}",
        "pa": "ਨਵਾਂ {priority} ਰੈਫਰਲ: {mother}",
        "sa": "नूतनं {priority} प्रस्थापनम्: {mother}",
        "sat": "ᱱᱟᱣᱟ {priority} ᱨᱮᱯᱷᱟᱨᱟᱞ: {mother}",
        "sd": "नओं {priority} रेफरल: {mother}",
        "ta": "புதிய {priority} பரிந்துரை: {mother}",
        "te": "కొత్త {priority} రిఫరల్: {mother}",
        "ur": "نیا {priority} ریفرل: {mother}",
    },
}


def translate(key: str, lang: str = "en", **kwargs: object) -> str:
    """Return strictly localized message without silent English substitution unless key missing."""
    code = normalize_lang_code(lang)
    bucket = MESSAGES.get(key)
    if not bucket:
        return key
    template = bucket.get(code) or bucket["en"]
    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template
    return template
