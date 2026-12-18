"""Turning data back into the way people say it.

A confirmation the caller cannot parse is not a confirmation, so dates and
times are read out the way a receptionist would say them — "kal subah saade
nau baje", not "2026-09-08 09:30". The ledger stores the machine form; only
the spoken layer is idiomatic."""
from __future__ import annotations
import datetime as dt
from contextvars import ContextVar

# The language this caller writes in, for this turn. A Hinglish pack answers
# an English caller in English; every other pack keeps its own language.
CALLER_LANG: ContextVar[str | None] = ContextVar("caller_lang", default=None)


def effective(lang: str) -> str:
    over = CALLER_LANG.get()
    return over if over and lang == "hinglish" else lang

HALVES = {30: "saade ", 15: "sava ", 45: "paune "}

# Per-language surface forms. The default is the Hinglish the packs shipped
# with; "benglish" swaps the time-and-date words and the handful of fixed
# lines the policy and the tools speak. Adding a language is adding a row.
# A row may set "fraction_after" when the language says the fraction after
# the hour ("pathu arai mani", "padi ara gantalaku").
LANG: dict[str, dict[str, str]] = {
    "hinglish": {},
    "benglish": {
        "morning": "shokal", "afternoon": "dupur", "evening": "bikel",
        "half": "share ", "quarter_past": "shoa ", "quarter_to": "poune ",
        "oclock": "tay", "today": "aajke", "tomorrow": "kalke",
        "day_after": "porshu",
        "ask_day": "Thik ache. Kon din er slot dekhbo?",
        "ask_service": "Nishchoi. Kon service chai — {services}, na onno kichhu?",
        "ask_name_number": "Shudhu apnar naam ar mobile number ta bolun.",
        "ask_name": "Kar naame booking korbo?",
        "confirm": "Ek bar bole nichhi — {what}, {when}{who}, {name} er naame. Confirm korbo?",
        "yes_or_no": "Shudhu hyan ba na bolun, tarpor ami confirm korbo.",
        "changed": "Thik ache, bodle dichhi. Kon din ba kon shomoy chai?",
        "more_help": "Aar kichhu jante chan?",
        "offer": "{when} khali ache, {staff} er sathe.",
        "offer_alt": " Ba {alt}.",
        "offer_ok": " Cholbe?",
        "booked": "Hoye gechhe. {when}, {staff} er sathe.",
        "booked_code": " Confirmation code {code}.",
        "closed_day": "Oi din amra bondho thaki.",
        "no_slots": "Oi din ar kono slot khali nei.",
        "leave_details": " Apnar naam ar number diye din, amra phone kore shomoy thik kore debo.",
        "lead_saved": "Apnar number likhe niyechhi, amader team phone korbe.",
        "slot_gone": "Oi slot ektu aage chole gelo, onno ekta dekhi?",
        "with": " {staff} er sathe",
        "ask_period": "Shokal, dupur na bikel — kon shomoy ta bhalo hobe?",
        "ask_date": "Kon tarikh ba kon din? Jemon 'kalke', 'shombar' ba '15 tarikh'.",
        "no_slot_at": "{at} e jayga nei. {alt} cholbe?",
        "no_slot_at_none": "{at} e jayga nei, ar oi din onno slot o khali nei.",
        "past_day": "Oi din to chole gechhe. Kon din dekhbo?",
        "period_relaxed": "{period} e jayga nei.",
        "no_discount": "Discount er shiddhanto ami nite pari na, tobe rate bolte pari. Kon service er jonno?",
        "party_for": " {n} joner jonno",
        "ask_code": "Nirapottar jonno booking er confirmation code ta bolun (jemon 2504-7863).",
        "code_not_found": "Ei code e kono booking pelam na. Apnar naam ar number din, amra phone kore kore debo.",
        "morning_w": "shokal", "afternoon_w": "dupur", "evening_w": "bikel",
    },
    "marathinglish": {
        "morning": "sakali", "afternoon": "dupari", "evening": "sandhyakali",
        "half": "sade ", "quarter_past": "sava ", "quarter_to": "paune ",
        "oclock": "vajta", "today": "aaj", "tomorrow": "udya",
        "day_after": "parva",
        "ask_day": "Thik aahe. Kontya divshi slot baghu?",
        "ask_service": "Nakki. Konti service pahije — {services}, ki dusri kahi?",
        "ask_name_number": "Fakt tumcha naav ani mobile number sanga.",
        "ask_name": "Konachya naavane booking karu?",
        "confirm": "Ekda parat sangto — {what}, {when}{who}, {name} chya naavane. Confirm karu?",
        "yes_or_no": "Fakt ho kinva nahi sanga, mag mi confirm karto.",
        "changed": "Thik aahe, badalto. Konta divas kinva vel pahije?",
        "more_help": "Ajun kahi vicharaycha aahe?",
        "offer": "{when} slot rikama aahe, {staff} kade.",
        "offer_alt": " Kinva {alt}.",
        "offer_ok": " Chalel?",
        "booked": "Zala. {when}, {staff} kade.",
        "booked_code": " Confirmation code {code}.",
        "closed_day": "Tya divshi aamhi band asto.",
        "no_slots": "Tya divshi ajun slot rikama nahi.",
        "leave_details": " Tumcha naav ani number dya, aamhi phone karun vel tharvu.",
        "lead_saved": "Tumcha number lihun ghetla, aamchi team phone karel.",
        "slot_gone": "To slot aatach gela, dusra baghu?",
        "with": " {staff} kade",
        "ask_period": "Sakali, dupari ki sandhyakali — konti vel barobar aahe?",
        "ask_date": "Konti tarikh kinva konta divas? Jase 'udya', 'somvar' kinva '15 tarikh'.",
        "no_slot_at": "{at} la jaga nahi. {alt} chalel?",
        "no_slot_at_none": "{at} la jaga nahi, ani tya divshi dusra slot pan rikama nahi.",
        "past_day": "To divas tar nighun gela. Konta divas baghu?",
        "period_relaxed": "{period} jaga nahi.",
        "no_discount": "Discount cha nirnay mi gheu shakat nahi, pan rate sangu shakto. Kontya service sathi?",
        "party_for": " {n} lokansathi",
        "ask_code": "Surakshesathi booking cha confirmation code sanga (jase 2504-7863).",
        "code_not_found": "Ya code var booking sapadli nahi. Tumcha naav ani number dya, aamhi phone karun karu.",
        "morning_w": "sakali", "afternoon_w": "dupari", "evening_w": "sandhyakali",
    },
    "tanglish": {
        "morning": "kaalai", "afternoon": "madhiyam", "evening": "saayangalam",
        "half": "arai ", "quarter_past": "kaal ", "quarter_to": "mukkaal ",
        "fraction_after": "1",
        "oclock": "mani", "today": "innaiku", "tomorrow": "naalai",
        "day_after": "naalai marunaal",
        "ask_day": "Sari. Endha naal slot paakanum?",
        "ask_service": "Kandippa. Endha service venum — {services}, illa vera edhavadhu?",
        "ask_name_number": "Unga peru-um mobile number-um sollunga.",
        "ask_name": "Yaar peru-la book pannanum?",
        "confirm": "Oru vaati sollren — {what}, {when}{who}, {name} peru-la. Confirm pannalama?",
        "yes_or_no": "Aama illa illai-nu sollunga, appuram naan confirm pannuren.",
        "changed": "Sari, maathiduren. Endha naal illa endha time venum?",
        "more_help": "Vera edhavadhu theriya venuma?",
        "offer": "{when} slot irukku, {staff} kitta.",
        "offer_alt": " Illa {alt}.",
        "offer_ok": " Sari-yaa?",
        "booked": "Aayiduchu. {when}, {staff} kitta.",
        "booked_code": " Confirmation code {code}.",
        "closed_day": "Andha naal clinic leave.",
        "no_slots": "Andha naal slot edhuvum illa.",
        "leave_details": " Unga peru-um number-um kudunga, naanga call panni time fix pannidurom.",
        "lead_saved": "Unga number note pannitten, enga team call pannuvanga.",
        "slot_gone": "Andha slot ippo dhaan poiduchu, vera onnu paakalama?",
        "with": " {staff} kitta",
        "ask_period": "Kaalai, madhiyam illa saayangalam — endha time nalla irukkum?",
        "ask_date": "Endha thedhi illa endha naal? 'Naalai', 'thingal' illa '15 thedhi' maadhiri.",
        "no_slot_at": "{at}-ku idam illa. {alt} sari-yaa?",
        "no_slot_at_none": "{at}-ku idam illa, andha naal vera slot-um illa.",
        "past_day": "Andha naal poiduchu. Endha naal paakanum?",
        "period_relaxed": "{period} idam illa.",
        "no_discount": "Discount naan decide panna mudiyadhu, aana rate sollalaam. Endha service-ku?",
        "party_for": " {n} per-ku",
        "ask_code": "Safety-ku booking confirmation code sollunga (2504-7863 maadhiri).",
        "code_not_found": "Indha code-la booking kidaikala. Unga peru-um number-um kudunga, naanga call panni pannidurom.",
        "morning_w": "kaalai", "afternoon_w": "madhiyam", "evening_w": "saayangalam",
    },
    "tenglish": {
        "morning": "udayam", "afternoon": "madhyahnam", "evening": "sayantram",
        "half": "ara ", "quarter_past": "paavu ", "quarter_to": "muppaavu ",
        "fraction_after": "1",
        "oclock": "gantalaku", "today": "ivala", "tomorrow": "repu",
        "day_after": "ellundi",
        "ask_day": "Sare. Ye roju slot chudali?",
        "ask_service": "Alage. Ye test kavali — {services}, leka inkedaina?",
        "ask_name_number": "Mee peru, mobile number cheppandi.",
        "ask_name": "Evari peru meeda book cheyali?",
        "confirm": "Okasari cheptunna — {what}, {when}{who}, {name} peru meeda. Confirm cheyala?",
        "yes_or_no": "Avunu leka kaadu ani cheppandi, tarvata nenu confirm chestanu.",
        "changed": "Sare, marchestanu. Ye roju leka ye time kavali?",
        "more_help": "Inka emaina kavala?",
        "offer": "{when} slot khali undi, {staff} daggara.",
        "offer_alt": " Leka {alt}.",
        "offer_ok": " Sare na?",
        "booked": "Ayipoyindi. {when}, {staff} daggara.",
        "booked_code": " Confirmation code {code}.",
        "closed_day": "Aa roju lab closed.",
        "no_slots": "Aa roju inka slot khali ledu.",
        "leave_details": " Mee peru, number ivvandi, memu call chesi time fix chestamu.",
        "lead_saved": "Mee number note chesukunnanu, maa team call chestundi.",
        "slot_gone": "Aa slot ippude poyindi, inkokati chudala?",
        "with": " {staff} daggara",
        "ask_period": "Udayam, madhyahnam leka sayantram — ye time baguntundi?",
        "ask_date": "Ye tedi leka ye roju? 'Repu', 'somavaram' leka '15 tedi' laga.",
        "no_slot_at": "{at} ki place ledu. {alt} sare na?",
        "no_slot_at_none": "{at} ki place ledu, aa roju vere slot kuda ledu.",
        "past_day": "Aa roju aipoyindi. Ye roju chudali?",
        "period_relaxed": "{period} place ledu.",
        "no_discount": "Discount nenu decide cheyalenu, kani rate cheppagalanu. Ye test ki?",
        "party_for": " {n} mandiki",
        "ask_code": "Safety kosam booking confirmation code cheppandi (2504-7863 laga).",
        "code_not_found": "Ee code meeda booking dorakaledu. Mee peru, number ivvandi, memu call chesi chestamu.",
        "morning_w": "udayam", "afternoon_w": "madhyahnam", "evening_w": "sayantram",
    },
    "gujlish": {
        "morning": "savare", "afternoon": "bapore", "evening": "sanje",
        "half": "sada ", "quarter_past": "sava ", "quarter_to": "pona ",
        "oclock": "vage", "today": "aaje", "tomorrow": "kale",
        "day_after": "param divase",
        "ask_day": "Barabar. Kya divas no slot joiye?",
        "ask_service": "Chokkas. Kai service joiye — {services}, ke biju kai?",
        "ask_name_number": "Tamaru naam ane mobile number aapo.",
        "ask_name": "Kona naam par booking karu?",
        "confirm": "Ek vaar repeat karu — {what}, {when}{who}, {name} na naam par. Confirm karu?",
        "yes_or_no": "Fakt haa ke na kaho, pachhi hu confirm karish.",
        "changed": "Barabar, badli daish. Kyo divas ke kyo time joiye?",
        "more_help": "Biju kai janvu che?",
        "offer": "{when} slot khali che, {staff} sathe.",
        "offer_alt": " Ke pachhi {alt}.",
        "offer_ok": " Chalse?",
        "booked": "Thai gayu. {when}, {staff} sathe.",
        "booked_code": " Confirmation code {code}.",
        "closed_day": "E divas ame band hoiye chhiye.",
        "no_slots": "E divas koi slot khali nathi.",
        "leave_details": " Tamaru naam ane number aapo, ame call karine time nakki karishu.",
        "lead_saved": "Tamaro number lakhi lidho, amari team call karse.",
        "slot_gone": "E slot hamna j gayo, biju joiye?",
        "with": " {staff} sathe",
        "ask_period": "Savare, bapore ke sanje — kyo time barabar rahese?",
        "ask_date": "Kai tarikh ke kyo divas? Jem ke 'kale', 'somvar' ke '15 tarikh'.",
        "no_slot_at": "{at} jagya nathi. {alt} chalse?",
        "no_slot_at_none": "{at} jagya nathi, ane e divas biju slot pan khali nathi.",
        "past_day": "E divas to jato rahyo. Kyo divas joiye?",
        "period_relaxed": "{period} jagya nathi.",
        "no_discount": "Discount no nirnay hu na lai shaku, pan fees kahi shaku. Kai service mate?",
        "party_for": " {n} jan mate",
        "ask_code": "Suraksha mate booking no confirmation code kaho (jem ke 2504-7863).",
        "code_not_found": "Aa code par booking mali nahi. Tamaru naam ane number aapo, ame call karine kari daishu.",
        "morning_w": "savare", "afternoon_w": "bapore", "evening_w": "sanje",
    },
    "punglish": {
        "morning": "savere", "afternoon": "dupahir", "evening": "shaam",
        "half": "saadhe ", "quarter_past": "sava ", "quarter_to": "paune ",
        "oclock": "vaje", "today": "ajj", "tomorrow": "kal",
        "day_after": "parso",
        "ask_day": "Theek hai ji. Kehde din da slot vekhna?",
        "ask_service": "Zaroor ji. Kehdi service chahidi — {services}, ya kuch hor?",
        "ask_name_number": "Bas apna naam te mobile number dasso ji.",
        "ask_name": "Kis naam te booking karni?",
        "confirm": "Ik vaari dohra dinda — {what}, {when}{who}, {name} de naam te. Confirm kar dawan?",
        "yes_or_no": "Bas haan ya nahi kaho ji, phir main confirm karda.",
        "changed": "Theek hai ji, badal dinde haan. Kehda din ya kehda time chahida?",
        "more_help": "Hor kuch puchhna si?",
        "offer": "{when} slot khali hai, {staff} naal.",
        "offer_alt": " Ya phir {alt}.",
        "offer_ok": " Chalega ji?",
        "booked": "Ho gaya ji. {when}, {staff} naal.",
        "booked_code": " Confirmation code {code}.",
        "closed_day": "Us din salon band hunda ji.",
        "no_slots": "Us din koi slot khali nahi ji.",
        "leave_details": " Apna naam te number dasso, assi call karke time set kar dange.",
        "lead_saved": "Tuhada number likh liya ji, saadi team call karegi.",
        "slot_gone": "Oh slot hune hi gaya, hor vekhiye?",
        "with": " {staff} naal",
        "ask_period": "Savere, dupahir ya shaam — kehda time theek rahega?",
        "ask_date": "Kehdi tareekh ya kehda din? Jiven 'kal', 'somvar' ya '15 tareekh'.",
        "no_slot_at": "{at} jagah nahi ji. {alt} chalega?",
        "no_slot_at_none": "{at} jagah nahi, te us din hor koi slot vi khali nahi.",
        "past_day": "Oh din ta nikal gaya ji. Kehda din vekhna?",
        "period_relaxed": "{period} jagah nahi.",
        "no_discount": "Discount da faisla main nahi kar sakda ji, par rate zaroor dass sakda. Kehdi service layi?",
        "party_for": " {n} jaana layi",
        "ask_code": "Safety layi booking da confirmation code dasso ji (jiven 2504-7863).",
        "code_not_found": "Es code te koi booking nahi mili. Naam te number dasso, assi call karke kar dange.",
        "morning_w": "savere", "afternoon_w": "dupahir", "evening_w": "shaam",
    },
}

# The lines the agent gained in the Phase 1 review: it says it is an AI, says
# a named time is free, asks only for the number when it has the name,
# explains a bad number, and asks "anything else?" once after a booking.
# Without these a Tamil or Bengali caller heard them in Hindi.
CALL_LINES: dict[str, dict[str, str]] = {
    "benglish": {
        "ai_note": "Ami ekhaner AI assistant.",
        "ai_disclosure": "Ami {business} er AI assistant. Chaile apnake staff er sathe jure dite pari.",
        "anything_else": "Aar kichhu sahajyo lagbe?",
        "ask_number": "{name}, shudhu apnar mobile number ta bolun.",
        "phone_invalid": "Number 10 digit er hote hobe, 6, 7, 8 ba 9 diye shuru. Abar bolun.",
        "phone_give_up": "Number ta thik bujhte parchhi na. Apnar kotha staff ke pouchhe dichhi; ei number e WhatsApp o korte paren.",
        "slot_free": "{when} {staff} er sathe khali ache.",
    },
    "marathinglish": {
        "ai_note": "Mi ithla AI assistant aahe.",
        "ai_disclosure": "Mi {business} cha AI assistant aahe. Havya tar tumhala staff shi jodun deto.",
        "anything_else": "Aankhi kahi madat havi aahe ka?",
        "ask_number": "{name}, fakt tumcha mobile number sanga.",
        "phone_invalid": "Number 10 ankancha asava, 6, 7, 8 kinva 9 ne suru. Parat sanga.",
        "phone_give_up": "Number neet milat nahi. Tumchi baat staff paryant pochavto; ya number var WhatsApp pan karu shakta.",
        "slot_free": "{when} {staff} sobat jaga aahe.",
    },
    "tanglish": {
        "ai_note": "Naan inge irukura AI assistant.",
        "ai_disclosure": "Naan {business} oda AI assistant. Venumna ungala staff kitta connect panren.",
        "anything_else": "Vera edhavadhu udhavi venuma?",
        "ask_number": "{name}, unga mobile number mattum sollunga.",
        "phone_invalid": "Number 10 digit-a irukkanum, 6, 7, 8 illa 9-la start aaganum. Thirumba sollunga.",
        "phone_give_up": "Number sariya kidaikkala. Unga vishayatha staff kitta solren; indha number-la WhatsApp-um pannalam.",
        "slot_free": "{when} {staff} kooda free-a irukku.",
    },
    "tenglish": {
        "ai_note": "Nenu ikkadi AI assistant ni.",
        "ai_disclosure": "Nenu {business} AI assistant ni. Kavalante mimmalni staff ki connect chestanu.",
        "anything_else": "Inka emaina sahayam kavala?",
        "ask_number": "{name} garu, mee mobile number matram cheppandi.",
        "phone_invalid": "Number 10 digits undali, 6, 7, 8 leda 9 tho modalavvali. Malli cheppandi.",
        "phone_give_up": "Number sariga raavatledu. Mee vishayam staff ki chepthanu; ee number ki WhatsApp kuda cheyyochu.",
        "slot_free": "{when} {staff} tho khaali undi.",
    },
    "gujlish": {
        "ai_note": "Hu ahiya no AI assistant chhu.",
        "ai_disclosure": "Hu {business} no AI assistant chhu. Tame chaho to staff sathe jodi aapu.",
        "anything_else": "Biju kai madad joie chhe?",
        "ask_number": "{name}, fakt tamaro mobile number aapo.",
        "phone_invalid": "Number 10 ank no hovo joie, 6, 7, 8 ke 9 thi sharu. Fari kaho.",
        "phone_give_up": "Number barabar nathi madto. Tamari vaat staff sudhi pahonchadu chhu; aa number par WhatsApp pan kari shako.",
        "slot_free": "{when} {staff} sathe khaali chhe.",
    },
    "punglish": {
        "ai_note": "Main ethe da AI assistant haan.",
        "ai_disclosure": "Main {business} da AI assistant haan. Tusi chaho taan staff naal jod sakda haan.",
        "anything_else": "Hor koi madad chahidi hai?",
        "ask_number": "{name} ji, bas apna mobile number dasso.",
        "phone_invalid": "Number 10 digit da hona chahida, 6, 7, 8 ya 9 naal shuru. Dobara dasso.",
        "phone_give_up": "Number theek nahi mil reha. Tuhadi gall staff tak pahuncha denda haan; is number te WhatsApp vi kar sakde ho.",
        "slot_free": "{when} {staff} naal khaali hai.",
    },
}
for _lang, _lines in CALL_LINES.items():
    LANG[_lang].update(_lines)

# English, for a caller who writes in English to a Hinglish shop.
LANG["english"] = {
    "today": "today", "tomorrow": "tomorrow", "day_after": "the day after tomorrow",
    "morning_w": "morning", "afternoon_w": "afternoon", "evening_w": "evening",
    "ai_note": "I'm the AI assistant here.",
    "ai_disclosure": "I'm the AI assistant at {business}. I can put you through to the staff if you like.",
    "anything_else": "Anything else I can help with?",
    "more_help": "Anything else you'd like to ask?",
    "ask_booking_number": "Sure. Please tell me the number the booking was made with.",
    "ask_code": "For your safety, please tell me the booking's confirmation code (like 2504-7863).",
    "ask_date": "Which date or day? For example 'tomorrow', 'Monday' or 'the 15th'.",
    "ask_day": "Sure. Which day shall I look at?",
    "ask_department": "Which one is it for: {depts}?",
    "ask_department_doctor": "What is the problem? We have doctors for {depts}.",
    "ask_name": "What name shall I book it under?",
    "ask_name_number": "Just tell me your name and mobile number, please.",
    "ask_number": "{name}, just your mobile number, please.",
    "ask_period": "Okay. Morning, afternoon or evening: which suits you?",
    "ask_queue_number": "Sure. Please tell me the number your token or booking is on.",
    "ask_service": "Sure. Which service do you need: {services}, or something else?",
    "ask_service_examples_doctor": "Just tell me the problem in a line, like 'fever', 'toothache' or 'my child's vaccination'.",
    "ask_service_examples_course": "Just tell me the course, like {names}.",
    "ask_service_giveup": "Sorry, I couldn't quite follow. Please give me your name and number, and reception will call you with the right time.",
    "cancel_kept": "Okay, your booking stays as it is. Anything else I can help with?",
    "cancel_ask": "Shall I cancel your booking {booking}? Please say yes or no.",
    "cancel_ask_plain": "Shall I cancel your booking? Please say yes or no.",
    "cancel_thanks": "Thank you. ",
    "cancel_done": "Your {when} booking is cancelled.",
    "cancel_none": "I couldn't find a booking on this number.",
    "cancel_need_yes": "Please say yes once before I cancel.",
    "changed": "Okay, let's change it. Which day or time would you like?",
    "closed_day": "We are closed that day.",
    "closed_on": "We are closed {day}.",
    "closed_now": "The clinic has closed for today.",
    "code_not_found": "I couldn't find a booking with that code. Please give me your name and number, and we'll call you back to sort it out.",
    "confirm": "Let me read that back: {what}, {when}{who}, under the name {name}{digits}.{fee} Shall I confirm?",
    "with": " with {staff}",
    "digits": ", mobile ending {digits}",
    "fee": " The fee is {fee}, paid at the clinic.",
    "found_booking": "I found your {service} booking for {when}.",
    "full_on": "{day} is fully booked.",
    "leave_details": " Please give me your name and number, and we'll call you to fix a time.",
    "no_booking": "There's no booking on this number. Shall I make a new one?",
    "no_slot_at": "{at} isn't free. Would {alt} work?",
    "no_slot_at_none": "{at} isn't free, and nothing else is free that day.",
    "no_slot_at_none_day": "{at} isn't free, and nothing else is free {day}.",
    "no_slots": "Nothing is free that day.",
    "no_info": "I don't have that information. Please give me your name and number, and the team will call you.",
    "generic_help": "I can book an appointment or answer a question. What do you need?",
    "offer": "{when} is free, with {staff}.",
    "offer_alt": " Or {alt}.",
    "offer_alt_with": " Or {alt}, with {staff}.",
    "offer_ok": " Does that work?",
    "party_for": " for {n} people",
    "past_day": "That day has already gone. Which day shall I look at?",
    "period_relaxed": "Nothing is free in the {period}.",
    "phone_give_up": "I can't get the number right. I'll pass your message to the staff; you can also WhatsApp this number.",
    "phone_invalid": "The number should have 10 digits and start with 6, 7, 8 or 9. Please say it again.",
    "slot_free": "{when} is free with {staff}.",
    "staff_free_lead": "Here are {staff}'s free times.",
    "staff_hours": "{staff} sees patients whenever the clinic is open: {hours}.",
    "staff_not_for": "{person} is in {dept}; {service} is done by {others}.",
    "unknown_staff": "{name} doesn't work here. {ask}",
    "yes_or_no": "Just say yes or no, and I'll confirm.",
    "booked": "Done. {when}, with {staff}.",
    "booked_code": " Your confirmation code is {code}.",
    "lead_saved": "I've noted your number; our team will call you.",
    "waitlisted": " If a slot frees up that day, we'll WhatsApp you first.",
    "party_together": " For {n} people, together.",
    "party_sequence": " For {n} people, one after another: {times}.",
    "rescheduled": "Changed. Your booking is now {when}, with {staff}.",
    "slot_gone": "That slot just went. Shall we look at another one?",
    "booking_failed": "That slot couldn't be booked; let's look at another.",
    "emergency_intro": "This sounds like an emergency.",
    "emergency_contact": "Call 108 right away or go to the nearest hospital.",
    "emergency_open": "I'm alerting the clinic staff now as well.",
    "emergency_closed": "The clinic is closed right now; I've noted this as an urgent callback, and you'll be called first when it opens.",
    "closing": "Thank you. Take care.",
    "price_is": "{service} costs {price}.",
    "cancel_booking_desc": "for {when} with {staff}",
    "to_day": "to",
    "hours_span": "{days}, {open} to {close}",
    "hours_more": "; {day}, {open} to {close}",
    "move_none": "I can't find that booking any more.",
    "move_need_yes": "Please say yes once before I change it.",
    "examples_doctor": "Just tell me the problem in a line, like 'fever', 'toothache' or 'my child's vaccination'.",
}

CALL_LINES["english"] = {k: LANG["english"][k] for k in (
    "ai_note", "ai_disclosure", "anything_else", "ask_number", "phone_invalid", "phone_give_up", "slot_free")}


def phrase(lang: str, key: str, default: str) -> str:
    return LANG.get(effective(lang), {}).get(key, default)


def spoken_time(hhmm: str, lang: str = "hinglish") -> str:
    lang = effective(lang)
    h, m = (int(x) for x in hhmm.split(":"))
    if lang == "english":
        h12 = h % 12 or 12
        return f"{h12}{'' if m == 0 else f':{m:02d}'} {'am' if h < 12 else 'pm'}"
    t = LANG.get(lang, {})
    parts = (t.get("morning", "subah"), t.get("afternoon", "dopahar"),
             t.get("evening", "shaam"))
    part = parts[0] if h < 12 else (parts[1] if h < 16 else parts[2])
    after = bool(t.get("fraction_after"))   # Tamil/Telugu: "pathu arai", the fraction follows the hour
    h12 = h if 1 <= h <= 12 else (h - 12 or 12)
    if m == 45 and not after:
        h12 = h12 % 12 + 1                     # paune das = quarter to ten; "pathu mukkaal" keeps ten
    halves = {30: t.get("half", "saade "), 15: t.get("quarter_past", "sava "),
              45: t.get("quarter_to", "paune ")}
    prefix = halves.get(m, "")
    minutes = "" if m in halves or m == 0 else f":{m:02d}"
    if after:
        return f"{part} {h12}{minutes} {prefix}{t.get('oclock', 'baje')}"
    return f"{part} {prefix}{h12}{minutes} {t.get('oclock', 'baje')}"


def spoken_date(iso_or_token: str, today: dt.date, resolve, lang: str = "hinglish") -> str:
    lang = effective(lang)
    t = LANG.get(lang, {})
    day = dt.date.fromisoformat(resolve(iso_or_token))
    delta = (day - today).days
    if lang == "english" and delta not in (0, 1):
        return day.strftime("%A") if 2 <= delta <= 6 else day.strftime("%-d %B")
    if delta == 0:
        return t.get("today", "aaj")
    if delta == 1:
        return t.get("tomorrow", "kal")
    if delta == 2:
        return t.get("day_after", "parso")
    if 3 <= delta <= 6:
        return day.strftime("%A")
    return day.strftime("%d %B")


def rupees(n: int | None) -> str:
    english = CALLER_LANG.get() == "english"
    if n is None:
        return "told at the counter" if english else "charge counter par bata denge"
    if n == 0:
        return "free" if english else "bilkul free"
    return f"₹{n:,}" if english else f"{n:,} rupaye"
