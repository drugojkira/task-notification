"""Telegram notification service for sending messages to users."""

from aiogram import Bot
from aiogram.enums import ParseMode

from task_notification.core.config import settings
from task_notification.core.logger import get_logger

logger = get_logger(__name__)


class TelegramNotificationService:
    """Сервис для отправки уведомлений в Telegram."""

    def __init__(self) -> None:
        self._enabled = settings.TELEGRAM_ENABLED and bool(settings.TELEGRAM_BOT_TOKEN)
        self._bot: Bot | None = None
        if self._enabled:
            self._bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def send_task_notification(
        self,
        telegram_id: int,
        task_id: int,
        task_title: str,
        task_description: str,
        event_type: str,
        task_status: str | None = None,
        task_priority: str | None = None,
    ) -> None:
        """Отправить уведомление о задаче в Telegram."""
        if not self._enabled or not self._bot:
            logger.warning("Telegram notifications disabled, skipping")
            return

        text = self._build_message(
            task_id=task_id,
            task_title=task_title,
            task_description=task_description,
            event_type=event_type,
            task_status=task_status,
            task_priority=task_priority,
        )

        try:
            await self._bot.send_message(
                chat_id=telegram_id,
                text=text,
                parse_mode=ParseMode.MARKDOWN,
            )
            logger.info(f"Telegram notification sent to {telegram_id} for task {task_id}")
        except Exception as e:
            logger.error(f"Failed to send Telegram notification to {telegram_id}: {e}")
            raise

    async def close(self) -> None:
        """Закрыть сессию бота."""
        if self._bot:
            await self._bot.session.close()

    @staticmethod
    def _build_message(
        task_id: int,
        task_title: str,
        task_description: str,
        event_type: str,
        task_status: str | None = None,
        task_priority: str | None = None,
    ) -> str:
        """Сформировать Markdown-сообщение для Telegram."""
        event_emojis = {
            "created": "📝",
            "updated": "✏️",
            "deleted": "🗑️",
            "assigned": "👤",
            "status_changed": "🔄",
            "priority_escalated": "⏫",
        }
        emoji = event_emojis.get(event_type, "📌")

        lines = [
            f"{emoji} *Task {event_type.replace('_', ' ').title()}*",
            "",
            f"*ID:* {task_id}",
            f"*Title:* {task_title}",
        ]

        if task_description:
            desc = task_description[:200]
            if len(task_description) > 200:
                desc += "..."
            lines.append(f"*Description:* {desc}")

        if task_status:
            lines.append(f"*Status:* `{task_status}`")
        if task_priority:
            lines.append(f"*Priority:* `{task_priority}`")

        return "\n".join(lines)
