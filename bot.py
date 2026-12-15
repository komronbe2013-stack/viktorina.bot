from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import random
import threading
import time
import docx
import telebot
from telebot import types

TOKEN = "9195938457:AAHj0aBpeaWu2eGSmRHFN0ec48QYLmq5uFY"
bot = telebot.TeleBot(TOKEN)

class PingHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")
    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()
    def log_message(self, format, *args):
        pass

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), PingHandler).serve_forever(), daemon=True).start()

try:
    bot.set_my_commands([
        types.BotCommand("start", "Testni boshlash"),
        types.BotCommand("stop", "Testni to'xtatish"),
        types.BotCommand("reyting", "Kunlik natijalar (21:00-22:00)"),
    ])
except Exception:
    pass

FANLAR = [
    {"nomi": "Ona tili", "fayl": "onatili.docx"},
    {"nomi": "Matematika", "fayl": "matematika.docx"},
    {"nomi": "O'qish", "fayl": "oqish.docx"},
]

UZ_TZ = timezone(timedelta(hours=5))
kunlik_reyting = {}
faol_chatlar = set()
reyting_yuborilgan_sana = None
test_holati = {}
javob_kutish = {}
keyingi_fan_kutish = {}
poll_malumotlari = {}

def hozirgi_uz_vaqt():
    return datetime.now(UZ_TZ)

def asosiy_tugmalar():
    k = types.ReplyKeyboardMarkup(resize_keyboard=True, is_persistent=True)
    k.row(types.KeyboardButton("/start"), types.KeyboardButton("/stop"))
    k.row(types.KeyboardButton("/reyting"))
    return k

def ha_yoq_tugmalari(indeks):
    t = types.InlineKeyboardMarkup()
    t.row(
        types.InlineKeyboardButton("ha", callback_data=f"fan_ha_{indeks}"),
        types.InlineKeyboardButton("yo'q", callback_data="fan_yoq"),
    )
    return t

def worddan_savol_oqish(fayl_yoli):
    if not os.path.exists(fayl_yoli):
        return []
    hujjat = docx.Document(fayl_yoli)
    qatorlar = [p.text.strip() for p in hujjat.paragraphs if p.text.strip()]
    savollar, joriy, var, togri = [], None, [], None
    for q in qatorlar:
        toza = q.lstrip("*").strip()
        if toza[:2].upper() in ["A)", "B)", "C)", "D)", "A.", "B.", "C.", "D."]:
            if q.startswith("*"):
                togri = len(var)
            var.append(toza)
            if len(var) == 4 and joriy:
                savollar.append({"savol": joriy, "variantlar": var, "togri_javob": togri if togri is not None else 0})
                joriy, var, togri = None, [], None
        else:
            joriy, var, togri = q, [], None
    return savollar

def kunlik_reyting_matni(sana):
    ishtirokchilar = kunlik_reyting.get(sana, {})
    if not ishtirokchilar:
        return f"KUNLIK REYTING ({sana}):\n\nBugun hali hech kim test ishlamadi."
    saralangan = sorted(ishtirokchilar.values(), key=lambda x: x["ball"], reverse=True)
    matn = f"BUGUNGI UMUMIY NATIJALAR ({sana}):\n\n"
    for i, u in enumerate(saralangan):
        matn += f"{i + 1}-o'rin: {u['ism']} - {u['ball']} / {u['jami']} ball\n"
    return matn
def kechki_reyting_tekshiruvchi():
    global reyting_yuborilgan_sana
    while True:
        hozir = hozirgi_uz_vaqt()
        sana = hozir.strftime("%Y-%m-%d")
        if hozir.hour == 21 and reyting_yuborilgan_sana != sana:
            if sana in kunlik_reyting and kunlik_reyting[sana]:
                matn = kunlik_reyting_matni(sana)
                for c_id in list(faol_chatlar):
                    try:
                        bot.send_message(c_id, matn, reply_markup=asosiy_tugmalar())
                    except Exception:
                        pass
                reyting_yuborilgan_sana = sana
        time.sleep(30)

threading.Thread(target=kechki_reyting_tekshiruvchi, daemon=True).start()

@bot.message_handler(content_types=["document"])
def faylni_yangilash(message):
    chat_id = message.chat.id
    faol_chatlar.add(chat_id)
    nomi = message.document.file_name.lower()
    if nomi not in ["onatili.docx", "matematika.docx", "oqish.docx"]:
        bot.send_message(chat_id, "Fayl nomi onatili.docx, matematika.docx yoki oqish.docx bo'lishi kerak.", reply_markup=asosiy_tugmalar())
        return
    fayl_info = bot.get_file(message.document.file_id)
    with open(nomi, "wb") as f:
        f.write(bot.download_file(fayl_info.file_path))
    soni = len(worddan_savol_oqish(nomi))
    bot.send_message(chat_id, f"{nomi} saqlandi! ({soni} ta savol). /start bosing.", reply_markup=asosiy_tugmalar())

@bot.message_handler(commands=["reyting"])
def reytingni_korsatish(message):
    chat_id = message.chat.id
    faol_chatlar.add(chat_id)
    hozir = hozirgi_uz_vaqt()
    if hozir.hour == 21:
        bot.send_message(chat_id, kunlik_reyting_matni(hozir.strftime("%Y-%m-%d")), reply_markup=asosiy_tugmalar())
    else:
        bot.send_message(chat_id, "Umumiy kunlik statistika har kuni kechki soat 21:00 dan 22:00 gacha ko'rsatiladi!", reply_markup=asosiy_tugmalar())

@bot.message_handler(commands=["start"])
def salomlashish_va_boshlash(message):
    chat_id = message.chat.id
    faol_chatlar.add(chat_id)
    salom = 'men bilimlarsinovi botiman men sizlarga mavzuni yaxshi o\'rganishga yordam beraman agar siz "/start" tugmasini bossangiz testni boshlaymiz agar siz"/stop"tugmasini bossangiz test to\'xtaydi'
    bot.send_message(chat_id, salom, reply_markup=asosiy_tugmalar())
    if test_holati.get(chat_id):
        bot.send_message(chat_id, "Hozir test davom etmoqda! To'xtatish uchun /stop bosing.", reply_markup=asosiy_tugmalar())
        return
    keyingi_fan_kutish.pop(chat_id, None)
    threading.Thread(target=fanni_boshlash, args=(chat_id, 0), daemon=True).start()

@bot.message_handler(commands=["stop"])
def testni_toxtatish(message):
    chat_id = message.chat.id
    keyingi_fan_kutish.pop(chat_id, None)
    if test_holati.get(chat_id):
        test_holati[chat_id] = False
        for ev in list(javob_kutish.values()):
            ev.set()
        bot.send_message(chat_id, "Test to'xtatildi. Umumiy reyting kechki soat 21:00 dan 22:00 gacha e'lon qilinadi.", reply_markup=asosiy_tugmalar())
    else:
        bot.send_message(chat_id, "Test to'xtatildi.", reply_markup=asosiy_tugmalar())

def fanni_boshlash(chat_id, fan_indeksi):
    fan = FANLAR[fan_indeksi]
    fan_nomi, fayl_nomi = fan["nomi"], fan["fayl"]
    barcha = worddan_savol_oqish(fayl_nomi)
    if not barcha:
        bot.send_message(chat_id, f"{fan_nomi} uchun {fayl_nomi} fayli topilmadi!", reply_markup=asosiy_tugmalar())
        return
    savollar = random.sample(barcha, min(15, len(barcha)))
    test_holati[chat_id] = True
    jami = len(savollar)
    bot.send_message(chat_id, f"Fan: {fan_nomi} ({fan_indeksi + 1}-bosqich)\nSavollar soni: {jami} ta", reply_markup=asosiy_tugmalar())
    time.sleep(1)
    for indeks, item in enumerate(savollar, start=1):
        if not test_holati.get(chat_id):
            break
        sent = bot.send_poll(
            chat_id=chat_id,
            question=f"[{fan_nomi} | {indeks}/{jami}] {item['savol'][:230]}",
            options=[v[:90] for v in item["variantlar"]],
            type="quiz",
            correct_option_id=item["togri_javob"],
            is_anonymous=False,
        )
        p_id = sent.poll.id
        ev = threading.Event()
        javob_kutish[p_id] = ev
        poll_malumotlari[p_id] = {"chat_id": chat_id, "togri_javob": item["togri_javob"]}
        ev.wait()
        javob_kutish.pop(p_id, None)
        time.sleep(1)

    toxtatilgan = not test_holati.get(chat_id)
    test_holati[chat_id] = False
    hozir = hozirgi_uz_vaqt()
    if hozir.hour == 21:
        bot.send_message(chat_id, kunlik_reyting_matni(hozir.strftime("%Y-%m-%d")), reply_markup=asosiy_tugmalar())
    else:
        bot.send_message(chat_id, f"{fan_nomi} yakunlandi! Umumiy kunlik statistika kechki soat 21:00 dan 22:00 gacha e'lon qilinadi.", reply_markup=asosiy_tugmalar())

    if not toxtatilgan:
        if fan_indeksi + 1 < len(FANLAR):
            keyingi = fan_indeksi + 1
            keyingi_fan_kutish[chat_id] = keyingi
            bot.send_message(chat_id, "keyingi fanga o'taymi, agar o'tish kerak bo'lsa ha deb yuboring agar o'tmasdan shu yerda to'xtamoqchi bo'lsangiz yo'q deb yozing", reply_markup=ha_yoq_tugmalari(keyingi))
        else:
            bot.send_message(chat_id, "Barcha 3 ta fan bo'yicha testlar yakunlandi! Qayta boshlash uchun /start tugmasini bosing.", reply_markup=asosiy_tugmalar())

@bot.callback_query_handler(func=lambda call: call.data.startswith("fan_"))
def tugma_orqali_otish(call):
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)
    if call.data.startswith("fan_ha_"):
        keyingi = int(call.data.split("_")[2])
        keyingi_fan_kutish.pop(chat_id, None)
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        threading.Thread(target=fanni_boshlash, args=(chat_id, keyingi), daemon=True).start()
    elif call.data == "fan_yoq":
        keyingi_fan_kutish.pop(chat_id, None)
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        bot.send_message(chat_id, "Test shu yerda to'xtatildi. Qayta boshlash uchun /start tugmasini bosing.", reply_markup=asosiy_tugmalar())

@bot.message_handler(func=lambda message: message.text and message.chat.id in keyingi_fan_kutish)
def matn_orqali_otish(message):
    chat_id = message.chat.id
    javob = message.text.strip().lower()
    if javob == "ha":
        keyingi = keyingi_fan_kutish.pop(chat_id)
        threading.Thread(target=fanni_boshlash, args=(chat_id, keyingi), daemon=True).start()
    elif javob in ["yo'q", "yoq"]:
        keyingi_fan_kutish.pop(chat_id, None)
        bot.send_message(chat_id, "Test shu yerda to'xtatildi. Qayta boshlash uchun /start tugmasini bosing.", reply_markup=asosiy_tugmalar())

@bot.poll_answer_handler()
def javobni_qabul_qilish(poll_answer):
    p_id = poll_answer.poll_id
    if p_id not in poll_malumotlari:
        return
    togri = poll_malumotlari[p_id]["togri_javob"]
    user = poll_answer.user
    ism = user.first_name + (f" {user.last_name}" if user.last_name else "")
    sana = hozirgi_uz_vaqt().strftime("%Y-%m-%d")
    kunlik_reyting.setdefault(sana, {}).setdefault(user.id, {"ism": ism, "ball": 0, "jami": 0})
    kunlik_reyting[sana][user.id]["jami"] += 1
    if poll_answer.option_ids and poll_answer.option_ids[0] == togri:
        kunlik_reyting[sana][user.id]["ball"] += 1
    if p_id in javob_kutish:
        javob_kutish[p_id].set()

print("Bot ishga tushdi...")
bot.remove_webhook()
while True:
    try:
        bot.infinity_polling(timeout=20, long_polling_timeout=10)
    except Exception as e:
        print(f"Qayta ulanish: {e}")
        time.sleep(5)
