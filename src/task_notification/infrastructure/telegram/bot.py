"""Telegram Bot для регистрации пользователей (/start, /register)."""

import re

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from task_notification.core.config import settings
from task_notification.core.logger import get_logger
from task_notification.infrastructure.postgres.database import Database
from task_notification.infrastructure.postgres.telegram_repository import TelegramRepository

logger = get_logger(__name__)

router = Router()

# Глобальные зависимости (инжектируются при старте)
_database: Database | None = None
_repository: TelegramRepository | None = None


def init_bot_dependencies(database: Database, repository: TelegramRepository) -> None:
    """Инициализировать зависимости бота."""
    global _database, _repository
    _database = database
    _repository = repository


EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """Обработка команды /start."""
    await message.answer(
        "👋 *Добро пожаловать в Task Manager Bot!*\n\n"
        "Этот бот отправляет уведомления о задачах.\n\n"
        "Для привязки вашего аккаунта используйте команду:\n"
        "`/register your-email@example.com`\n\n"
        "После регистрации вы будете получать уведомления "
        "о назначенных на вас задачах прямо в Telegram.",
        parse_mode="Markdown",
    )


@router.message(Command("register"))
async def cmd_register(message: Message) -> None:
    """Обработка команды /register email@example.com."""
    if not _database or not _repository:
        await message.answer("❌ Сервис временно недоступен. Попробуйте позже.")
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2 or not args[1].strip():
        await message.answer(
            "⚠️ Укажите email:\n`/register your-email@example.com`",
            parse_mode="Markdown",
        )
        return

    email = args[1].strip().lower()

    if not EMAIL_REGEX.match(email):
        await message.answer("❌ Некорректный формат email. Попробуйте ещё раз.")
        return

    telegram_id = message.from_user.id
    telegram_username = message.from_user.username

    try:
        async with _database.session() as session:
            await _repository.register(
                session=session,
                email=email,
                telegram_id=telegram_id,
                telegram_username=telegram_username,
            )

        await message.answer(
            f"✅ Успешно! Email `{email}` привязан к вашему Telegram.\n\n"
            "Теперь вы будете получать уведомления о задачах сюда.",
            parse_mode="Markdown",
        )
        logger.info(f"Telegram registration: {email} -> {telegram_id} (@{telegram_username})")

    except Exception as e:
        logger.error(f"Registration failed for {email}: {e}")
        await message.answer("❌ Ошибка регистрации. Попробуйте позже.")


@router.message(Command("status"))
async def cmd_status(message: Message) -> None:
    """Проверить статус регистрации."""
    if not _database or not _repository:
        await message.answer("❌ Сервис временно недоступен.")
        return

    telegram_id = message.from_user.id

    try:
        async with _database.session() as session:
            user = await _repository.get_by_telegram_id(session, telegram_id)

        if user:
            await message.answer(
                f"✅ Вы зарегистрированы как `{user.email}`",
                parse_mode="Markdown",
            )
        else:
            await message.answer(
                "❌ Вы не зарегистрированы.\n"
                "Используйте `/register your-email@example.com`",
                parse_mode="Markdown",
            )
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        await message.answer("❌ Ошибка проверки. Попробуйте позже.")


def create_bot_dispatcher() -> Dispatcher:
    """Создать диспетчер бота."""
    dp = Dispatcher()
    dp.include_router(router)
    return dp


def create_bot() -> Bot | None:
    """Создать экземпляр бота."""
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN not set, bot disabled")
        return None
    return Bot(token=settings.TELEGRAM_BOT_TOKEN)
