"""Use case для отправки pending уведомлений."""

import json
from typing import Optional

from task_notification.core.exceptions.notifications import NotificationSendError
from task_notification.core.logger import get_logger, log
from task_notification.infrastructure.email.email_service import EmailService
from task_notification.infrastructure.postgres.database import Database
from task_notification.infrastructure.postgres.repository import NotificationRepository
from task_notification.infrastructure.postgres.telegram_repository import TelegramRepository
from task_notification.infrastructure.telegram.telegram_service import TelegramNotificationService
from task_notification.schemas.notification import NotificationSchema, NotificationStatus

logger = get_logger(__name__)


class SendPendingNotificationsUseCase:
    """Use case для отправки всех pending уведомлений."""

    def __init__(
        self,
        database: Database,
        repository: NotificationRepository,
        email_service: EmailService,
        telegram_service: Optional[TelegramNotificationService] = None,
        telegram_repository: Optional[TelegramRepository] = None,
    ):
        self._database = database
        self._repository = repository
        self._email_service = email_service
        self._telegram_service = telegram_service
        self._telegram_repository = telegram_repository

    @log(logger)
    async def execute(self) -> dict:
        """Получить все pending уведомления и отправить их."""
        async with self._database.session() as session:
            pending = await self._repository.get_pending_notifications(session, limit=100)

        if not pending:
            logger.info("No pending notifications to send")
            return {"sent": 0, "failed": 0}

        logger.info(f"Found {len(pending)} pending notifications")

        sent_count = 0
        failed_count = 0

        for notification in pending:
            try:
                await self._send_notification(notification)
                
                async with self._database.session() as session:
                    await self._repository.update_notification_status(
                        session,
                        notification.id,
                        NotificationStatus.SENT,
                    )
                
                sent_count += 1
                logger.info(f"Notification {notification.id} sent successfully")

            except Exception as e:
                failed_count += 1
                error_msg = str(e)
                logger.error(f"Failed to send notification {notification.id}: {error_msg}")

                try:
                    async with self._database.session() as session:
                        await self._repository.update_notification_status(
                            session,
                            notification.id,
                            NotificationStatus.FAILED,
                            error_message=error_msg,
                        )
                except Exception:
                    logger.exception(f"Failed to update notification {notification.id} status")

        logger.info(f"Sent {sent_count} notifications, {failed_count} failed")
        return {"sent": sent_count, "failed": failed_count}

    async def _send_notification(self, notification: NotificationSchema) -> None:
        """Отправить одно уведомление через email и Telegram."""
        try:
            message_data = json.loads(notification.message)
        except json.JSONDecodeError:
            message_data = {}

        task_title = message_data.get("task_title", "Unknown Task")
        task_description = message_data.get("task_description", "No description provided")
        event_type = message_data.get("event_type", notification.notification_type)
        task_status = message_data.get("status")
        task_priority = message_data.get("priority")
        task_id = notification.task_id or 0

        # 1. Отправляем email
        await self._email_service.send_task_notification(
            recipient=notification.recipient,
            task_id=task_id,
            task_title=task_title,
            task_description=task_description,
            event_type=event_type,
            task_status=task_status,
            task_priority=task_priority,
        )

        # 2. Отправляем в Telegram (если доступно)
        await self._send_telegram(
            recipient_email=notification.recipient,
            task_id=task_id,
            task_title=task_title,
            task_description=task_description,
            event_type=event_type,
            task_status=task_status,
            task_priority=task_priority,
        )

    async def _send_telegram(
        self,
        recipient_email: str,
        task_id: int,
        task_title: str,
        task_description: str,
        event_type: str,
        task_status: str | None = None,
        task_priority: str | None = None,
    ) -> None:
        """Отправить уведомление в Telegram если пользователь зарегистрирован."""
        if not self._telegram_service or not self._telegram_service.enabled:
            return
        if not self._telegram_repository:
            return

        try:
            async with self._database.session() as session:
                user = await self._telegram_repository.get_by_email(session, recipient_email)

            if not user:
                logger.debug(f"No Telegram registration for {recipient_email}")
                return

            await self._telegram_service.send_task_notification(
                telegram_id=user.telegram_id,
                task_id=task_id,
                task_title=task_title,
                task_description=task_description,
                event_type=event_type,
                task_status=task_status,
                task_priority=task_priority,
            )
        except Exception as e:
            # Telegram - не критичный канал, не ломаем основной flow
            logger.error(f"Telegram notification failed for {recipient_email}: {e}")

