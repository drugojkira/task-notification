"""Репозиторий для работы с привязками email -> Telegram."""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from task_notification.core.logger import get_logger, log
from task_notification.infrastructure.postgres.models import UserTelegram

logger = get_logger(__name__)


class TelegramRepository:
    """Репозиторий для таблицы user_telegram."""

    _collection = UserTelegram

    @log(logger)
    async def register(
        self,
        session: AsyncSession,
        email: str,
        telegram_id: int,
        telegram_username: Optional[str] = None,
    ) -> UserTelegram:
        """Зарегистрировать или обновить привязку email -> telegram_id."""
        stmt = (
            insert(self._collection)
            .values(
                email=email,
                telegram_id=telegram_id,
                telegram_username=telegram_username,
            )
            .on_conflict_do_update(
                index_elements=["email"],
                set_={
                    "telegram_id": telegram_id,
                    "telegram_username": telegram_username,
                },
            )
            .returning(self._collection)
        )
        result = await session.scalar(stmt)
        await session.flush()
        return result

    @log(logger)
    async def get_by_email(
        self,
        session: AsyncSession,
        email: str,
    ) -> Optional[UserTelegram]:
        """Получить привязку по email."""
        query = select(self._collection).where(self._collection.email == email)
        return await session.scalar(query)

    @log(logger)
    async def get_by_emails(
        self,
        session: AsyncSession,
        emails: list[str],
    ) -> list[UserTelegram]:
        """Получить привязки по списку email."""
        if not emails:
            return []
        query = select(self._collection).where(self._collection.email.in_(emails))
        result = await session.scalars(query)
        return list(result.all())

    @log(logger)
    async def get_by_telegram_id(
        self,
        session: AsyncSession,
        telegram_id: int,
    ) -> Optional[UserTelegram]:
        """Получить привязку по telegram_id."""
        query = select(self._collection).where(self._collection.telegram_id == telegram_id)
        return await session.scalar(query)
