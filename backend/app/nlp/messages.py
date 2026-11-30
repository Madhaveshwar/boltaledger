"""Localized assistant replies.

Each template has a display form and (for Hindi/Telugu) a native-script speech form, because
browser text-to-speech voices read Devanagari/Telugu script far better than romanized text.
Four reply styles exist:
  en        clear Indian English
  hi / te   pure native script (Devanagari / Telugu) for BOTH the shown text and the spoken text
  hinglish / tanglish   romanized mixed language for the shown text (how shopkeepers type) with the native-script
            form used for speech so text-to-speech voices read it properly.

Amounts are passed as paise under keys ending in `_p`; {amt} / {amt_s} are derived automatically.
"""
from __future__ import annotations

from typing import Any

from ..money import inr
from .translit import to_native

LANG_TAGS = {"en": "en-IN", "hi": "hi-IN", "te": "te-IN"}
# reply style -> base language
MODES = {"en": "en", "hi": "hi", "te": "te", "hinglish": "hi", "tanglish": "te"}

_WORD = {"en": "rupees", "hi": "रुपये", "te": "రూపాయలు"}

# key -> lang -> (display, speech|None)
T: dict[str, dict[str, tuple[str, str | None]]] = {
    "confirm_credit": {
        "en": ("Add {amt} credit to {name}'s account?{extra}", None),
        "hi": ("{name} ke khate me {amt} udhaar likhun?{extra}", "{name} के खाते में {amt_s} उधार लिख दूँ?"),
        "te": ("{name} account lo {amt} credit add cheyyala?{extra}", "{name} అకౌంట్ లో {amt_s} క్రెడిట్ యాడ్ చేయాలా?"),
    },
    "confirm_payment": {
        "en": ("Record {amt} payment received from {name}?{extra}", None),
        "hi": ("{name} se {amt} payment mila — likh doon?{extra}", "{name} से {amt_s} पेमेंट मिला, लिख दूँ?"),
        "te": ("{name} nundi {amt} payment vachindi — record cheyyala?{extra}", "{name} నుండి {amt_s} పేమెంట్ వచ్చింది, రికార్డ్ చేయాలా?"),
    },
    "confirm_credit_new": {
        "en": ("{name} isn't in your customers yet. Add {name} and record {amt} credit?", None),
        "hi": ("{name} abhi aapke customers me nahi hai. {name} ko add karke {amt} udhaar likhun?", "{name} अभी आपके कस्टमर्स में नहीं है। {name} को जोड़कर {amt_s} उधार लिख दूँ?"),
        "te": ("{name} ippudu customers lo ledu. {name} ni add chesi {amt} credit record cheyyala?", "{name} ఇప్పుడు కస్టమర్స్ లో లేరు. {name} ని యాడ్ చేసి {amt_s} క్రెడిట్ రికార్డ్ చేయాలా?"),
    },
    "done_credit": {
        "en": ("Done! {amt} credit added to {name}'s account. {name} now owes {bal}.", None),
        "hi": ("Ho gaya! {name} ke khate me {amt} udhaar likh diya. Ab {bal} baaki hai.", "हो गया! {name} के खाते में {amt_s} उधार लिख दिया। अब {bal_s} बाकी है।"),
        "te": ("Ayipoindi! {name} account lo {amt} credit add chesanu. Ippudu {bal} baaki undi.", "అయిపోయింది! {name} అకౌంట్ లో {amt_s} క్రెడిట్ యాడ్ చేశాను. ఇప్పుడు {bal_s} బాకీ ఉంది."),
    },
    "done_payment": {
        "en": ("Done! {amt} payment recorded from {name}. {name} now owes {bal}.", None),
        "hi": ("Ho gaya! {name} se {amt} payment likh liya. Ab {bal} baaki hai.", "हो गया! {name} से {amt_s} पेमेंट लिख लिया। अब {bal_s} बाकी है।"),
        "te": ("Ayipoindi! {name} nundi {amt} payment record chesanu. Ippudu {bal} baaki undi.", "అయిపోయింది! {name} నుండి {amt_s} పేమెంట్ రికార్డ్ చేశాను. ఇప్పుడు {bal_s} బాకీ ఉంది."),
    },
    "done_payment_clear": {
        "en": ("Done! {amt} payment recorded from {name}. Their account is fully settled.", None),
        "hi": ("Ho gaya! {name} se {amt} payment likh liya. Ab koi baaki nahi hai.", "हो गया! {name} से {amt_s} पेमेंट लिख लिया। अब कोई बाकी नहीं है।"),
        "te": ("Ayipoindi! {name} nundi {amt} payment record chesanu. Ippudu baaki ledu.", "అయిపోయింది! {name} నుండి {amt_s} పేమెంట్ రికార్డ్ చేశాను. ఇప్పుడు బాకీ లేదు."),
    },
    "done_payment_advance": {
        "en": ("Done! {amt} payment recorded from {name}. They are {adv} ahead (advance).", None),
        "hi": ("Ho gaya! {name} se {amt} payment likh liya. Unka {adv} advance hai.", "हो गया! {name} से {amt_s} पेमेंट लिख लिया। उनका {adv_s} एडवांस है।"),
        "te": ("Ayipoindi! {name} nundi {amt} payment record chesanu. {adv} advance ga undi.", "అయిపోయింది! {name} నుండి {amt_s} పేమెంట్ రికార్డ్ చేశాను. {adv_s} అడ్వాన్స్ గా ఉంది."),
    },
    "ask_customer": {
        "en": ("Which customer is this for?", None),
        "hi": ("Kis customer ke liye?", "किस कस्टमर के लिए?"),
        "te": ("E customer ki?", "ఏ కస్టమర్ కి?"),
    },
    "ask_customer_not_found": {
        "en": ("I couldn't find “{name}” in your customers. Which customer did you mean?", None),
        "hi": ("“{name}” aapke customers me nahi mila. Kaun sa customer?", "“{name}” आपके कस्टमर्स में नहीं मिला। कौन सा कस्टमर?"),
        "te": ("“{name}” mee customers lo dorakaledu. Ye customer?", "“{name}” మీ కస్టమర్స్ లో దొరకలేదు. ఏ కస్టమర్?"),
    },
    "ask_which": {
        "en": ("I found more than one match: {names}. Which one?", None),
        "hi": ("Ek se zyada customer mile: {names}. Kaun sa?", "एक से ज़्यादा कस्टमर मिले: {names}। कौन सा?"),
        "te": ("Okati kanna ekkuva customers dorikaru: {names}. Ye okaru?", "ఒకటి కంటే ఎక్కువ కస్టమర్స్ దొరికారు: {names}. ఏ ఒకరు?"),
    },
    "ask_amount": {
        "en": ("How much is it for {name}?", None),
        "hi": ("{name} ke liye kitne rupaye?", "{name} के लिए कितने रुपये?"),
        "te": ("{name} ki entha amount?", "{name} కి ఎంత అమౌంట్?"),
    },
    "ask_amount_many": {
        "en": ("I heard more than one amount ({amounts}). Which one is correct?", None),
        "hi": ("Ek se zyada amount suna ({amounts}). Sahi amount kaun sa hai?", "एक से ज़्यादा अमाउंट सुना ({amounts})। सही कौन सा है?"),
        "te": ("Okati kanna ekkuva amounts vinnanu ({amounts}). Ye amount correct?", "ఒకటి కంటే ఎక్కువ అమౌంట్స్ విన్నాను ({amounts}). ఏది సరైనది?"),
    },
    "ask_type": {
        "en": ("Is {amt} for {name} credit given (udhaar) or a payment received?", None),
        "hi": ("{name} ke {amt} udhaar diye hain ya payment mila hai?", "{name} के {amt_s} उधार दिए हैं या पेमेंट मिला है?"),
        "te": ("{name} ki {amt} udhaar icharaa, leka payment vachinda?", "{name} కి {amt_s} ఉధార్ ఇచ్చారా, లేక పేమెంట్ వచ్చిందా?"),
    },
    "balance_owes": {
        "en": ("{name} owes you {bal}.", None),
        "hi": ("{name} ka {bal} baaki hai.", "{name} का {bal_s} बाकी है।"),
        "te": ("{name} nundi {bal} baaki undi.", "{name} నుండి {bal_s} బాకీ ఉంది."),
    },
    "balance_clear": {
        "en": ("{name} has nothing pending. The account is settled.", None),
        "hi": ("{name} ka koi baaki nahi hai.", "{name} का कोई बाकी नहीं है।"),
        "te": ("{name} ki baaki ledu.", "{name} కి బాకీ లేదు."),
    },
    "balance_advance": {
        "en": ("{name} has paid {adv} in advance.", None),
        "hi": ("{name} ne {adv} advance diya hai.", "{name} ने {adv_s} एडवांस दिया है।"),
        "te": ("{name} {adv} advance ga ichcharu.", "{name} {adv_s} అడ్వాన్స్ గా ఇచ్చారు."),
    },
    "history": {
        "en": ("Here are {name}'s latest {n} entries.", None),
        "hi": ("{name} ke latest {n} entries ye hain.", "{name} की लेटेस्ट {n} एंट्रीज़ ये हैं।"),
        "te": ("{name} latest {n} entries ivigo.", "{name} లేటెస్ట్ {n} ఎంట్రీలు ఇవిగో."),
    },
    "history_none": {
        "en": ("{name} has no transactions yet.", None),
        "hi": ("{name} ka abhi koi transaction nahi hai.", "{name} का अभी कोई ट्रांज़ैक्शन नहीं है।"),
        "te": ("{name} ki inka transactions levu.", "{name} కి ఇంకా ట్రాన్సాక్షన్స్ లేవు."),
    },
    "today_tx": {
        "en": ("You have {n} transactions today: {credit} given on credit and {coll} collected.", None),
        "hi": ("Aaj {n} transactions hue: {credit} udhaar diya aur {coll} vasool hua.", "आज {n} ट्रांज़ैक्शन हुए: {credit_s} उधार दिया और {coll_s} वसूल हुआ।"),
        "te": ("Ivala {n} transactions: {credit} udhaar icharu, {coll} vasool ayyindi.", "ఇవాళ {n} ట్రాన్సాక్షన్స్: {credit_s} ఉధార్ ఇచ్చారు, {coll_s} వసూలైంది."),
    },
    "today_none": {
        "en": ("No transactions today yet.", None),
        "hi": ("Aaj abhi tak koi transaction nahi hua.", "आज अभी तक कोई ट्रांज़ैक्शन नहीं हुआ।"),
        "te": ("Ivala inka transactions levu.", "ఇవాళ ఇంకా ట్రాన్సాక్షన్స్ లేవు."),
    },
    "collected_today": {
        "en": ("You collected {coll} today from {n} payment(s).", None),
        "hi": ("Aaj aapne {coll} vasool kiya ({n} payment).", "आज आपने {coll_s} वसूल किया।"),
        "te": ("Ivala meeru {coll} vasool chesaru ({n} payment).", "ఇవాళ మీరు {coll_s} వసూలు చేశారు."),
    },
    "collected_none": {
        "en": ("No payments received today yet.", None),
        "hi": ("Aaj abhi tak koi payment nahi mila.", "आज अभी तक कोई पेमेंट नहीं मिला।"),
        "te": ("Ivala inka payments raaledu.", "ఇవాళ ఇంకా పేమెంట్స్ రాలేదు."),
    },
    "to_collect": {
        "en": ("You have {amt} to collect from {n} customers. Biggest: {top}.", None),
        "hi": ("Aapko {n} customers se {amt} vasool karna hai. Sabse zyada: {top}.", "आपको {n} कस्टमर्स से {amt_s} वसूल करना है। सबसे ज़्यादा: {top}।"),
        "te": ("Meeru {n} customers nundi {amt} vasool cheyyali. Ekkuva: {top}.", "మీరు {n} కస్టమర్స్ నుండి {amt_s} వసూలు చేయాలి. ఎక్కువ: {top}."),
    },
    "to_collect_none": {
        "en": ("Nobody owes you anything right now.", None),
        "hi": ("Abhi kisi ka baaki nahi hai.", "अभी किसी का बाकी नहीं है।"),
        "te": ("Ippudu evarikee baaki ledu.", "ఇప్పుడు ఎవరికీ బాకీ లేదు."),
    },
    "outstanding": {
        "en": ("{amt} is outstanding across {n} customers{period}.", None),
        "hi": ("{n} customers ka kul {amt} baaki hai{period}.", "{n} कस्टमर्स का कुल {amt_s} बाकी है।"),
        "te": ("{n} customers nundi motham {amt} baaki undi{period}.", "{n} కస్టమర్స్ నుండి మొత్తం {amt_s} బాకీ ఉంది."),
    },
    "outstanding_none": {
        "en": ("No outstanding payments{period}.", None),
        "hi": ("Koi baaki nahi hai{period}.", "कोई बाकी नहीं है।"),
        "te": ("Baaki lev{period}.", "బాకీలు లేవు."),
    },
    "confirm_add_customer": {
        "en": ("Add “{name}” as a new customer?{extra}", None),
        "hi": ("“{name}” ko naya customer add karun?{extra}", "“{name}” को नया कस्टमर जोड़ दूँ?"),
        "te": ("“{name}” ni kotta customer ga add cheyyala?{extra}", "“{name}” ని కొత్త కస్టమర్ గా యాడ్ చేయాలా?"),
    },
    "done_add_customer": {
        "en": ("Done! {name} has been added to your customers.", None),
        "hi": ("Ho gaya! {name} ko customers me add kar diya.", "हो गया! {name} को कस्टमर्स में जोड़ दिया।"),
        "te": ("Ayipoindi! {name} ni customers lo add chesanu.", "అయిపోయింది! {name} ని కస్టమర్స్ లో యాడ్ చేశాను."),
    },
    "ask_new_name": {
        "en": ("What is the new customer's name?", None),
        "hi": ("Naye customer ka naam kya hai?", "नए कस्टमर का नाम क्या है?"),
        "te": ("Kotta customer peru enti?", "కొత్త కస్టమర్ పేరు ఏమిటి?"),
    },
    "cancelled": {
        "en": ("Okay, cancelled. Nothing was saved.", None),
        "hi": ("Theek hai, cancel kar diya. Kuch save nahi hua.", "ठीक है, रद्द कर दिया। कुछ सेव नहीं हुआ।"),
        "te": ("Sare, cancel chesanu. Em save kaaledu.", "సరే, క్యాన్సిల్ చేశాను. ఏమీ సేవ్ కాలేదు."),
    },
    "unknown": {
        "en": ("I didn't understand that. Try “Ramesh ki 500 udhaar”, “Sita paid 200” or “Ramesh balance?”.", None),
        "hi": ("Samajh nahi aaya. Aise bolein: “Ramesh ki 500 udhaar”, “Sita ne 200 diye”, “Ramesh ka baaki?”.", "समझ नहीं आया। ऐसे बोलिए: रमेश की 500 उधार, सीता ने 200 दिए, रमेश का बाकी?"),
        "te": ("Artham kaaledu. Ila cheppandi: “Ramesh ki 500 udhaar”, “Sita 200 ichindi”, “Ramesh baaki entha?”.", "అర్థం కాలేదు. ఇలా చెప్పండి: రమేష్ కి 500 ఉధార్, సీత 200 ఇచ్చింది, రమేష్ బాకీ ఎంత?"),
    },
    "bad_amount": {
        "en": ("That amount doesn't look right: {why}", None),
        "hi": ("Ye amount sahi nahi lag raha: {why}", "ये अमाउंट सही नहीं लग रहा।"),
        "te": ("Ee amount sarigga ledu: {why}", "ఈ అమౌంట్ సరిగా లేదు."),
    },
    "customer_exists": {
        "en": ("{name} is already in your customers.", None),
        "hi": ("{name} pehle se aapke customers me hai.", "{name} पहले से आपके कस्टमर्स में है।"),
        "te": ("{name} already mee customers lo unnaru.", "{name} ఇప్పటికే మీ కస్టమర్స్ లో ఉన్నారు."),
    },
}



# ── native-script wording (shown AND spoken in pure Telugu / Hindi modes) ──
_NATIVE = {"te": {'confirm_credit': '{name} ఖాతాలో {amt_s} అప్పు రాయాలా?{extra}', 'confirm_payment': '{name} దగ్గర నుండి {amt_s} వచ్చింది, జమ చేయాలా?{extra}', 'confirm_credit_new': '{name} మీ కస్టమర్ల జాబితాలో లేరు. కొత్తగా చేర్చి {amt_s} అప్పు రాయాలా?', 'done_credit': 'అయిపోయింది! {name} ఖాతాలో {amt_s} అప్పు రాశాను. ఇప్పుడు మొత్తం {bal_s} బాకీ ఉంది.', 'done_payment': 'అయిపోయింది! {name} దగ్గర నుండి {amt_s} జమ చేశాను. ఇంకా {bal_s} బాకీ ఉంది.', 'done_payment_clear': 'అయిపోయింది! {name} దగ్గర నుండి {amt_s} జమ చేశాను. ఇక బాకీ ఏమీ లేదు.', 'done_payment_advance': 'అయిపోయింది! {name} దగ్గర నుండి {amt_s} జమ చేశాను. వారు {adv_s} ముందుగా చెల్లించారు.', 'ask_customer': 'ఏ కస్టమర్ కి?', 'ask_customer_not_found': '“{name}” మీ కస్టమర్ల జాబితాలో కనిపించలేదు. ఏ కస్టమర్?', 'ask_which': 'ఒకటి కంటే ఎక్కువ మంది దొరికారు: {names}. ఎవరు?', 'ask_amount': '{name} కి ఎంత మొత్తం?', 'ask_amount_many': 'ఒకటి కంటే ఎక్కువ మొత్తాలు విన్నాను ({amounts}). ఏది సరైనది?', 'ask_type': '{name} కి {amt_s} అప్పు ఇచ్చారా, లేక డబ్బు తిరిగి వచ్చిందా?', 'balance_owes': '{name} మీకు {bal_s} బాకీ ఉన్నారు.', 'balance_clear': '{name} కి బాకీ ఏమీ లేదు. ఖాతా సరిపోయింది.', 'balance_advance': '{name} {adv_s} ముందుగా చెల్లించారు.', 'history': '{name} చివరి {n} ఎంట్రీలు ఇవిగో.', 'history_none': '{name} కి ఇంకా లావాదేవీలు ఏమీ లేవు.', 'today_tx': 'ఈరోజు {n} లావాదేవీలు జరిగాయి: {credit_s} అప్పుగా ఇచ్చారు, {coll_s} వసూలైంది.', 'today_none': 'ఈరోజు ఇంకా లావాదేవీలు ఏమీ లేవు.', 'collected_today': 'ఈరోజు మీరు {coll_s} వసూలు చేశారు.', 'collected_none': 'ఈరోజు ఇంకా ఏ చెల్లింపూ రాలేదు.', 'to_collect': 'మీరు {n} మంది కస్టమర్ల నుండి {amt_s} వసూలు చేయాలి. అందరికంటే ఎక్కువ: {top}.', 'to_collect_none': 'ఇప్పుడు ఎవరికీ బాకీ లేదు.', 'outstanding': '{n} మంది కస్టమర్ల నుండి{period} మొత్తం {amt_s} బాకీ ఉంది.', 'outstanding_none': '{period} ఎవరికీ బాకీ లేదు.', 'confirm_add_customer': '“{name}” ని కొత్త కస్టమర్ గా చేర్చాలా?{extra}', 'done_add_customer': 'అయిపోయింది! {name} ని కస్టమర్ల జాబితాలో చేర్చాను.', 'ask_new_name': 'కొత్త కస్టమర్ పేరు ఏమిటి?', 'cancelled': 'సరే, రద్దు చేశాను. ఏమీ సేవ్ కాలేదు.', 'unknown': 'అర్థం కాలేదు. ఇలా చెప్పండి: “రమేష్ కి 500 అప్పు”, “సీత 200 ఇచ్చింది”, “రమేష్ బాకీ ఎంత?”, “ఎవరు ఎంత బాకీ ఉన్నారు?”', 'bad_amount': 'ఈ మొత్తం సరిగా లేదు. దయచేసి మళ్ళీ చెప్పండి.', 'customer_exists': '{name} ఇప్పటికే మీ కస్టమర్ల జాబితాలో ఉన్నారు.'}, "hi": {'confirm_credit': '{name} के खाते में {amt_s} उधार लिख दूँ?{extra}', 'confirm_payment': '{name} से {amt_s} मिले, जमा कर लूँ?{extra}', 'confirm_credit_new': '{name} अभी आपके ग्राहकों की सूची में नहीं है। इसे जोड़कर {amt_s} उधार लिख दूँ?', 'done_credit': 'हो गया! {name} के खाते में {amt_s} उधार लिख दिया। अब कुल {bal_s} बाकी है।', 'done_payment': 'हो गया! {name} से {amt_s} जमा कर लिए। अब {bal_s} बाकी है।', 'done_payment_clear': 'हो गया! {name} से {amt_s} जमा कर लिए। अब कोई बाकी नहीं है।', 'done_payment_advance': 'हो गया! {name} से {amt_s} जमा कर लिए। उनके {adv_s} एडवांस जमा हैं।', 'ask_customer': 'किस ग्राहक के लिए?', 'ask_customer_not_found': '“{name}” आपके ग्राहकों में नहीं मिला। कौन सा ग्राहक?', 'ask_which': 'एक से ज़्यादा ग्राहक मिले: {names}। कौन सा?', 'ask_amount': '{name} के लिए कितने रुपये?', 'ask_amount_many': 'एक से ज़्यादा रकम सुनी ({amounts})। सही कौन सी है?', 'ask_type': '{name} को {amt_s} उधार दिए हैं या पैसे वापस मिले हैं?', 'balance_owes': '{name} का {bal_s} बाकी है।', 'balance_clear': '{name} का कुछ भी बाकी नहीं है। खाता साफ़ है।', 'balance_advance': '{name} ने {adv_s} एडवांस दिए हैं।', 'history': '{name} की पिछली {n} एंट्रियाँ ये रहीं।', 'history_none': '{name} का अभी कोई लेन-देन नहीं है।', 'today_tx': 'आज {n} लेन-देन हुए: {credit_s} उधार दिया और {coll_s} वसूल हुआ।', 'today_none': 'आज अभी तक कोई लेन-देन नहीं हुआ।', 'collected_today': 'आज आपने {coll_s} वसूल किया।', 'collected_none': 'आज अभी तक कोई पेमेंट नहीं मिला।', 'to_collect': 'आपको {n} ग्राहकों से {amt_s} वसूल करना है। सबसे ज़्यादा: {top}।', 'to_collect_none': 'अभी किसी का बाकी नहीं है।', 'outstanding': '{n} ग्राहकों का{period} कुल {amt_s} बाकी है।', 'outstanding_none': '{period} किसी का बाकी नहीं है।', 'confirm_add_customer': '“{name}” को नया ग्राहक जोड़ दूँ?{extra}', 'done_add_customer': 'हो गया! {name} को ग्राहकों में जोड़ दिया।', 'ask_new_name': 'नए ग्राहक का नाम क्या है?', 'cancelled': 'ठीक है, रद्द कर दिया। कुछ सेव नहीं हुआ।', 'unknown': 'समझ नहीं आया। ऐसे बोलिए: “रमेश को 500 उधार”, “सीता ने 200 दिए”, “रमेश का बाकी कितना है?”, “किसका कितना बाकी है?”', 'bad_amount': 'यह रकम सही नहीं लग रही। कृपया दोबारा बताइए।', 'customer_exists': '{name} पहले से आपके ग्राहकों में है।'}}
for _k, _langs in _NATIVE.items():
    for _key, _text in _langs.items():
        _en, (_disp, _old) = T[_key]["en"], T[_key][_k]
        T[_key][_k] = (_disp, _text)
T.update({'extra_over': {'en': (' ⚠ {name} owes {owed}; the extra {over} will show as advance.', None), 'hi': (' ⚠ {name} ka {owed} baaki hai; baaki {over} advance ban jayega.', ' ⚠ {name} का {owed_s} बाकी है; बचे {over_s} एडवांस बन जाएँगे।'), 'te': (' ⚠ {name} ki {owed} baaki undi; migilina {over} advance avutundi.', ' ⚠ {name} కి {owed_s} బాకీ ఉంది; మిగిలిన {over_s} ముందస్తు చెల్లింపుగా చూపిస్తాను.')}, 'extra_yesterday': {'en': (' (dated yesterday)', None), 'hi': (' (kal ki entry)', ' (कल की एंट्री)'), 'te': (' (ninna entry)', ' (నిన్నటి ఎంట్రీ)')}, 'extra_dated': {'en': (' (dated {date})', None), 'hi': (' (tareekh: {date})', ' (तारीख: {date})'), 'te': (' (date: {date})', ' (తేదీ: {date})')}, 'extra_similar': {'en': (' (You already have {similar} — this will be a separate customer.)', None), 'hi': (' (aapke paas pehle se {similar} hai — ye alag customer banega.)', ' (आपके पास पहले से {similar} है — यह अलग ग्राहक बनेगा।)'), 'te': (' (meeku ippatike {similar} unnaru — idi veru customer avutaru.)', ' (మీకు ఇప్పటికే {similar} ఉన్నారు — ఇది వేరే కస్టమర్ అవుతారు.)')}, 'period_month': {'en': (' this month', None), 'hi': (' is mahine', ' इस महीने'), 'te': (' ee nelalo', ' ఈ నెలలో')}, 'period_week': {'en': (' this week', None), 'hi': (' is hafte', ' इस हफ्ते'), 'te': (' ee vaaram', ' ఈ వారంలో')}})


def _fmt_kw(lang: str, kw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    disp, speech = dict(kw), dict(kw)
    for k, v in kw.items():
        if k.endswith("_p") and isinstance(v, int):
            base = k[:-2]
            disp[base] = inr(v)
            word = _WORD[lang]
            speech[base + "_s"] = f"{inr(v, with_symbol=False)} {word}"
            speech[base] = speech[base + "_s"]
            disp[base + "_s"] = disp[base]
    return disp, speech


class _Safe(dict):
    def __missing__(self, key: str) -> str:  # never crash on a missing placeholder
        return ""


def _render(key: str, mode: str, kw: dict[str, Any]) -> tuple[str, str]:
    """(shown text, spoken text) for one template in one reply style."""
    base = MODES[mode]
    native = mode in ("hi", "te")
    disp_t, speech_t = T[key].get(base, T[key]["en"])
    d_kw, s_kw = _fmt_kw(base, kw)
    if base in ("te", "hi"):  # a Telugu/Hindi voice can't read Latin names: speak them in the target script
        for k in ("name", "names", "top", "similar"):
            if isinstance(s_kw.get(k), str):
                s_kw[k] = to_native(s_kw[k], base)
    if native and speech_t:  # pure Telugu/Hindi: the same native-script sentence is shown and spoken
        disp_t = speech_t
    text = disp_t.format_map(_Safe(d_kw))
    speech = (speech_t or disp_t).format_map(_Safe(s_kw))
    return text, speech


def msg(key: str, language: str, **kw: Any) -> dict[str, str]:
    """Build a reply. `language` is one of en | hi | te | hinglish | tanglish.

    `extras=[(key, {...}), ...]` appends localized notes (warnings, dates); `period_k` adds " this month" style wording.
    """
    mode = language if language in MODES else "en"
    extras = kw.pop("extras", None) or []
    period_k = kw.pop("period_k", None)
    ex_t = ex_s = ""
    for ek, ekw in extras:
        t, s = _render(ek, mode, dict(ekw))
        ex_t, ex_s = ex_t + t, ex_s + s
    kw_t = dict(kw, extra=ex_t, period="")
    kw_s = dict(kw, extra=ex_s, period="")
    if period_k:
        pt, ps = _render(period_k, mode, {})
        kw_t["period"], kw_s["period"] = pt, ps
    text, _ = _render(key, mode, kw_t)
    _, speech = _render(key, mode, kw_s)
    speech = speech.replace("₹", "").replace("  ", " ").strip()
    return {"text": text.strip(), "speech": speech, "lang": LANG_TAGS[MODES[mode]]}
