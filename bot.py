import asyncio
import json
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    KeyboardButton,
    MenuButtonWebApp,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SHOP_URL = os.getenv(
    "SHOP_URL",
    "https://abdulazizs717r-maker.github.io/vipbrand-miniapp/?v=7",
)
ADMIN_URL = os.getenv(
    "ADMIN_URL",
    "https://abdulazizs717r-maker.github.io/vipbrand-miniapp/?v=7&admin=1",
)

# 1-PAROL: Botdagi /admin (zakaz/kontakt/lokatsiya + store -> Store Admin)
BOT_ADMIN_PASS = os.getenv("BOT_ADMIN_PASS", "orders2027")

order_admins: set[int] = set()
awaiting_admin_pass: set[int] = set()

dp = Dispatcher()


def client_keyboard() -> ReplyKeyboardMarkup:
    # "Do'kon & 3D Maneken" tugmasi olib tashlangan
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📞 Telefon raqam yuborish", request_contact=True)],
        ],
        resize_keyboard=True,
    )


def admin_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🛡 Store Admin", web_app=WebAppInfo(url=ADMIN_URL))],
            [KeyboardButton(text="🚪 Admin rejimdan chiqish")],
        ],
        resize_keyboard=True,
    )


async def sync_menu_button(bot: Bot, chat_id: int, is_admin: bool) -> None:
    try:
        if is_admin:
            btn = MenuButtonWebApp(text="Store Admin", web_app=WebAppInfo(url=ADMIN_URL))
        else:
            btn = MenuButtonWebApp(text="store", web_app=WebAppInfo(url=SHOP_URL))
        await bot.set_chat_menu_button(chat_id=chat_id, menu_button=btn)
    except Exception as exc:
        logging.warning("Menu button update failed for %s: %s", chat_id, exc)


@dp.message(Command("start"))
async def cmd_start(message: Message, bot: Bot) -> None:
    uid = message.from_user.id
    is_admin = uid in order_admins
    await sync_menu_button(bot, uid, is_admin)
    await message.answer(
        "👋 <b>VIPBRAND UZ</b> rasmiy botiga xush kelibsiz!\n"
        "Pastdagi <b>store</b> menyusi orqali do‘konni oching yoki raqam yuboring.",
        parse_mode="HTML",
        reply_markup=admin_keyboard() if is_admin else client_keyboard(),
    )


@dp.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    uid = message.from_user.id
    awaiting_admin_pass.add(uid)
    await message.answer(
        "🔐 <b>1-parolni kiriting</b> (zakaz/kontakt/lokatsiya rejimi va <code>Store Admin</code> tugmasi):",
        parse_mode="HTML",
    )


@dp.message(F.text == "🚪 Admin rejimdan chiqish")
async def cmd_exit_admin(message: Message, bot: Bot) -> None:
    uid = message.from_user.id
    order_admins.discard(uid)
    awaiting_admin_pass.discard(uid)
    await sync_menu_button(bot, uid, False)
    await message.answer("Oddiy mijoz rejimiga qaytdingiz.", reply_markup=client_keyboard())


@dp.message(F.contact)
async def handle_contact(message: Message, bot: Bot) -> None:
    phone = message.contact.phone_number if message.contact else "-"
    name = message.from_user.full_name if message.from_user else "Mijoz"
    await message.answer(f"✅ Raqamingiz qabul qilindi: <code>{phone}</code>", parse_mode="HTML")
    for admin_id in list(order_admins):
        try:
            await bot.send_message(admin_id, f"📞 <b>Kontakt</b>: {name} — <code>{phone}</code>", parse_mode="HTML")
        except Exception:
            pass


@dp.message(F.web_app_data)
async def handle_webapp_data(message: Message, bot: Bot) -> None:
    try:
        payload = json.loads(message.web_app_data.data)
    except Exception:
        return

    if payload.get("action") != "new_order":
        return

    items = payload.get("items") or []
    items_text = "\n".join(
        f"• {i.get('title')} ({i.get('brand', '-')}, {i.get('color', '-')}, {i.get('size', '-')}) × {i.get('qty', 1)}"
        for i in items
    ) or "• Ko‘rsatilmagan"

    total = int(payload.get("total") or 0)
    text = (
        "🚨 <b>YANGI ZAKAZ (VIPBRAND UZ)</b>\n"
        f"🆔 Kod: <code>{payload.get('id', '-')}</code>\n"
        f"👤 Ism: <b>{payload.get('name', '-')}</b>\n"
        f"📞 Tel: <code>{payload.get('phone', '-')}</code>\n"
        f"📍 Manzil: {payload.get('address', '-')}\n"
        f"💰 Summa: <b>{total:,} so‘m</b>\n"
        f"🛍 Mahsulotlar:\n{items_text}"
    )

    for admin_id in list(order_admins):
        try:
            await bot.send_message(admin_id, text, parse_mode="HTML")
            lat, lng = payload.get("lat"), payload.get("lng")
            if lat is not None and lng is not None:
                await bot.send_location(admin_id, latitude=float(lat), longitude=float(lng))
        except Exception as exc:
            logging.warning("Failed sending order to %s: %s", admin_id, exc)

    await message.answer("✅ Zakazingiz qabul qilindi! Tez orada bog‘lanamiz.")


@dp.message(F.text)
async def handle_text(message: Message, bot: Bot) -> None:
    uid = message.from_user.id
    text = (message.text or "").strip()

    if uid in awaiting_admin_pass:
        awaiting_admin_pass.discard(uid)
        if text == BOT_ADMIN_PASS:
            order_admins.add(uid)
            await sync_menu_button(bot, uid, True)
            await message.answer(
                "✅ <b>Zakaz Admin rejimi yoqildi.</b>\n"
                "Pastdagi <code>store</code> tugmasi <b>Store Admin</b> ga o‘zgardi.",
                parse_mode="HTML",
                reply_markup=admin_keyboard(),
            )
        else:
            await message.answer("❌ 1-parol noto‘g‘ri. Qayta urinish uchun /admin yozing.")
        return

    await message.answer("Buyruqlar: /start yoki /admin")


async def main() -> None:
    if BOT_TOKEN == "YOUR_BOT_TOKEN":
        raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisini bering (masalan: $env:BOT_TOKEN='...')")
    bot = Bot(token=BOT_TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())