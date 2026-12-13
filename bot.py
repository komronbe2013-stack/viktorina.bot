from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import random
import threading
import time
import docx
import telebot
from telebot import types

TOKEN = "BU_YERGA_BOT_TOKENINI_QO'YING"
bot = telebot.TeleBot(TOKEN)

class PingHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bilimlar sinovi boti 24/7 ishlayapti!")

    def log_message(self, format, *args):
        pass

def veb_serverni_yoqish():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), PingHandler)
    server.serve_forever()

threading.Thread(target=veb_serverni_yoqish, daemon=True).start()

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
    {"nomi": "O‘qish", "fayl": "oqish.docx"},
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

def bugungi_sana():
    return hozirgi_uz_vaqt().strftime("%Y-%m-%d")

def asosiy_tugmalar():
    klaviatura = types.ReplyKeyboardMarkup(resize_keyboard=True, is_persistent=True)
    klaviatura.row(types.KeyboardButton("/start"), types.KeyboardButton("/stop"))
    klaviatura.row(types.KeyboardButton("/reyting"))
    return klaviatura

def ha_yoq_tugmalari(keyingi_indeks):
    tugmalar = types.InlineKeyboardMarkup()
    tugmalar.row(
        types.InlineKeyboardButton("✅ ha", callback_data=f"fan_ha_{keyingi_indeks}"),
        types.InlineKeyboardButton("❌ yo'q", callback_data="fan_yoq"),
    )
    return tugmalar

def worddan_savol_oqish(fayl_yoli):
    if not os.path.exists(fayl_yoli):
        return []

    hujjat = docx.Document(fayl_yoli)
    qatorlar = [p.text.strip() for p in hujjat.paragraphs if p.text.strip()]

    savollar = []
    joriy_savol = None
    variantlar = []
    togri_javob = None

    for qator in qatorlar:
        toza_qator = qator.lstrip("*").strip()
        boshi = toza_qator[:2].upper()

        if boshi in ["A)", "B)", "C)", "D)", "A.", "B.", "C.", "D."]:
            if qator.startswith("*"):
                togri_javob = len(variantlar)
            variantlar.append(toza_qator)

            if len(variantlar) == 4 and joriy_savol:
                savollar.append({
                    "savol": joriy_savol,
                    "variantlar": variantlar,
                    "togri_javob": togri_javob if togri_javob is not None else 0,
                })
                joriy_savol = None
                variantlar = []
                togri_javob = None
        else:
            joriy_savol = qator
            variantlar = []
            togri_javob = None

    return savollar

def kunlik_reyting_matni(sana):
    ishtirokchilar = kunlik_reyting.get(sana, {})

    if not ishtirokchilar:
        return f"📅 **{sana} — KUNLIK REYTING:**\n\nBugun hali hech kim test ishlamadi."

    saralangan = sorted(
        ishtirokchilar.values(), key=lambda x: x["ball"], reverse=True
    )

    medallar = ["1-o‘rin:", "2-o‘rin:", "3-o‘rin:"]
    matn = f"🏆 **BUGUNGI UMUMIY NATIJALAR ({sana}):**\n\n"

    for i, u in enumerate(saralangan):
        orny = medallar[i] if i < 3 else f"{i + 1}-o‘rin:"
        matn += f"{orny} **{u['ism']}** — {u['ball']} / {u['jami']} ball\n"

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
                        bot.send_message(
                            c_id,
                            matn,
                            parse_mode="Markdown",
                            reply_markup=asosiy_tugmalar(),
                        )
                    except Exception:
                        pass
                reyting_yuborilgan_sana = sana

        time.sleep(30)

threading.Thread(target=kechki_reyting_tekshiruvchi, daemon=True).start()

@bot.message_handler(content_types=["document"])
def faylni_yangilash(message):
    chat_id = message.chat.id
    faol_chatlar.add(chat_id)
    fayl_nomi = message.document.file_name.lower()

    if fayl_nomi not in ["onatili.docx", "matematika.docx", "oqish.docx"]:
        bot.send_message(
            chat_id,
            "❌ Fayl nomi quyidagilardan biri bo‘lishi kerak:\n"
            "`onatili.docx`, `matematika.docx` yoki `oqish.docx`",
            parse_mode="Markdown",
            reply_markup=asosiy_tugmalar(),
        )
        return

    fayl_info = bot.get_file(message.document.file_id)
    yuklangan = bot.download_file(fayl_info.file_path)

    with open(fayl_nomi, "wb") as f:
        f.write(yuklangan)

    savollar_soni = len(worddan_savol_oqish(fayl_nomi))
    bot.send_message(
        chat_id,
        f"✅ **{fayl_nomi}** saqlandi! (Ichida {savollar_soni} ta savol aniqlandi).\n"
        f"Endi /start tugmasini bossangiz, shu fayldan foydalanaman.",
        parse_mode="Markdown",
        reply_markup=asosiy_tugmalar(),
    )

@bot.message_handler(commands=["reyting"])
def reytingni_korsatish(message):
    chat_id = message.chat.id
    faol_chatlar.add(chat_id)
    hozir = hozirgi_uz_vaqt()

    if hozir.hour == 21:
        matn = kunlik_reyting_matni(hozir.strftime("%Y-%m-%d"))
        bot.send_message(chat_id, matn, parse_mode="Markdown", reply_markup=asosiy_tugmalar())
    else:
        bot.send_message(
            chat_id,
            "⏳ Umumiy kunlik statistika (1-, 2-, 3-o‘rinlar...) har kuni kechki soat **21:00 dan 22:00 gacha** ko‘rsatiladi!",
            parse_mode="Markdown",
            reply_markup=asosiy_tugmalar(),
        )

@bot.message_handler(commands=["start"])
def salomlashish_va_boshlash(message):
    chat_id = message.chat.id
    faol_chatlar.add(chat_id)

    salom_matni = (
        'men bilimlarsinovi botiman men sizlarga mavzuni yaxshi o\'rganishga yordam beraman '
        'agar siz "/start" tugmasini bossangiz testni boshlaymiz '
        'agar siz"/stop"tugmasini bossangiz test to\'xtaydi'
    )
    bot.send_message(chat_id, salom_matni, reply_markup=asosiy_tugmalar())

    if test_holati.get(chat_id):
        bot.send_message(
            chat_id,
            "Hozir test davom etmoqda! To‘xtatish uchun /stop tugmasini bosing.",
            reply_markup=asosiy_tugmalar(),
        )
        return

    keyingi_fan_kutish.pop(chat_id, None)
    threading.Thread(target=fanni_boshlash, args=(chat_id, 0), daemon=True).start()

@bot.message_handler(commands=["stop"])
def testni_toxtatish(message):
    chat_id = message.chat.id
    keyingi_fan_kutish.pop(chat_id, None)

    if test_holati.get(chat_id):
        test_holati[chat_id] = False
        for event in list(javob_kutish.values()):
            event.set()
        bot.send_message(
            chat_id,
            "🛑 Test to‘xtatildi. Natijangiz saqlandi, umumiy reyting kechki soat 21:00 dan 22:00 gacha e'lon qilinadi.",
            reply_markup=asosiy_tugmalar(),
        )
    else:
        bot.send_message(chat_id, "Test to‘xtatildi.", reply_markup=asosiy_tugmalar())

def fanni_boshlash(chat_id, fan_indeksi):
    fan = FANLAR[fan_indeksi]
    fan_nomi = fan["nomi"]
    fayl_nomi = fan["fayl"]

    barcha_savollar = worddan_savol_oqish(fayl_nomi)

    if not barcha_savollar:
        bot.send_message(
            chat_id,
            f"⚠️ **{fan_nomi}** uchun `{fayl_nomi}` fayli topilmadi yoki ichida savollar yo‘q!",
            parse_mode="Markdown",
            reply_markup=asosiy_tugmalar(),
        )
        return

    tanlangan_soni = min(15, len(barcha_savollar))
    savollar = random.sample(barcha_savollar, tanlangan_soni)

    test_holati[chat_id] = True
    jami = len(savollar)

    bot.send_message(
        chat_id,
        f"📚 **Fan: {fan_nomi}** ({fan_indeksi + 1}-bosqich)\n"
        f"🎲 Savollar soni: **{jami} ta** (javob belgilashingiz bilan keyingi savol chiqadi)",
        parse_mode="Markdown",
        reply_markup=asosiy_tugmalar(),
    )
    time.sleep(1)

    for indeks, item in enumerate(savollar, start=1):
        if not test_holati.get(chat_id):
            break

        savol_matni = f"[{fan_nomi} | {indeks}/{jami}] {item['savol'][:230]}"
        variantlar = [v[:90] for v in item["variantlar"]]

        sent_poll = bot.send_poll(
            chat_id=chat_id,
            question=savol_matni,
            options=variantlar,
            type="quiz",
            correct_option_id=item["togri_javob"],
            is_anonymous=False,
        )

        poll_id = sent_poll.poll.id
        hodisa = threading.Event()
        javob_kutish[poll_id] = hodisa

        poll_malumotlari[poll_id] = {
            "chat_id": chat_id,
            "togri_javob": item["togri_javob"],
        }

        hodisa.wait()
        javob_kutish.pop(poll_id, None)
        time.sleep(1)

    majburiy_toxtatilgan = not test_holati.get(chat_id)
    test_holati[chat_id] = False

    hozir = hozirgi_uz_vaqt()
    if hozir.hour == 21:
        bot.send_message(
            chat_id,
            kunlik_reyting_matni(hozir.strftime("%Y-%m-%d")),
            parse_mode="Markdown",
            reply_markup=asosiy_tugmalar(),
        )
    else:
        bot.send_message(
            chat_id,
                      f"Umumiy kunlik statistika (1-, 2-, 3-o'rinlar...) kechki soat **21:00 dan 22:00 gacha** e'lon qilinadi.",
            parse_mode="Markdown",
            reply_markup=asosiy_tugmalar(),
        )

    if not majburiy_toxtatilgan:
        if fan_indeksi + 1 < len(FANLAR):
            keyingi_indeks = fan_indeksi + 1
            keyingi_fan_kutish[chat_id] = keyingi_indeks
            bot.send_message(
                chat_id,
                "keyingi fanga o'taymi, agar o'tish kerak bo'lsa ha deb yuboring agar o'tmasdan shu yerda to'xtamoqchi bo'lsangiz yo'q deb yozing",
                reply_markup=ha_yoq_tugmalari(keyingi_indeks),
            )
        else:
            bot.send_message(
                chat_id,
                "Barcha 3 ta fan bo'yicha testlar yakunlandi! Qayta boshlash uchun /start tugmasini bosing.",
                reply_markup=asosiy_tugmalar(),
            )

@bot.callback_query_handler(func=lambda call: call.data.startswith("fan_"))
def tugma_orqali_otish(call):
    chat_id = call.message.chat.id
    bot.answer_callback_query(call.id)

    if call.data.startswith("fan_ha_"):
        keyingi_indeks = int(call.data.split("_")[2])
        keyingi_fan_kutish.pop(chat_id, None)
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        threading.Thread(target=fanni_boshlash, args=(chat_id, keyingi_indeks), daemon=True).start()
    elif call.data == "fan_yoq":
        keyingi_fan_kutish.pop(chat_id, None)
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
        bot.send_message(
            chat_id,
            "Test shu yerda to'xtatildi. Qayta boshlash uchun /start tugmasini bosing.",
            reply_markup=asosiy_tugmalar(),
        )

@bot.message_handler(func=lambda message: message.text and message.chat.id in keyingi_fan_kutish)
def matn_orqali_otish(message):
    chat_id = message.chat.id
    javob = message.text.strip().lower()

    if javob == "ha":
        keyingi_indeks = keyingi_fan_kutish.pop(chat_id)
        threading.Thread(target=fanni_boshlash, args=(chat_id, keyingi_indeks), daemon=True).start()
    elif javob in ["yo'q", "yo‘q", "yoq"]:
        keyingi_fan_kutish.pop(chat_id, None)
        bot.send_message(
            chat_id,
            "Test shu yerda to'xtatildi. Qayta boshlash uchun /start tugmasini bosing.",
            reply_markup=asosiy_tugmalar(),
        )

@bot.poll_answer_handler()
def javobni_qabul_qilish(poll_answer):
    poll_id = poll_answer.poll_id
    if poll_id not in poll_malumotlari:
        return

    malumot = poll_malumotlari[poll_id]
    togri_javob = malumot["togri_javob"]

    user = poll_answer.user
    user_id = user.id
    ism = user.first_name + (f" {user.last_name}" if user.last_name else "")

    sana = bugungi_sana()
    if sana not in kunlik_reyting:
        kunlik_reyting[sana] = {}

    if user_id not in kunlik_reyting[sana]:
        kunlik_reyting[sana][user_id] = {"ism": ism, "ball": 0, "jami": 0}

    kunlik_reyting[sana][user_id]["jami"] += 1
    if poll_answer.option_ids and poll_answer.option_ids[0] == togri_javob:
        kunlik_reyting[sana][user_id]["ball"] += 1

    if poll_id in javob_kutish:
        javob_kutish[poll_id].set()

print("24/7 Bilimlar sinovi boti ishga tushdi...")
while True:
    try:
        bot.polling(none_stop=True, interval=1, timeout=30)
    except Exception as e:
        print(f"Qayta ulanish: {e}")
        time.sleep(5)
