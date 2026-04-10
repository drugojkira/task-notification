"""Use case для создания уведомления из события задачи."""

from task_notification.core.logger import get_logger, log
from task_notification.infrastructure.postgres.database import Database
from task_notification.infrastructure.postgres.repository import NotificationRepository
from task_notification.schemas.notification import (
    CreateNotification,
    NotificationSchema,
    NotificationType,
    TaskNotificationMessage,
)

logger = get_logger(__name__)


class CreateNotificationUseCase:
    """Use case для создания уведомления."""

    def __init__(
        self,
        database: Database,
        repository: NotificationRepository,
    ):
        self._database = database
        self._repository = repository

    @log(logger)
    async def execute(
        self,
        message: TaskNotificationMessage,
    ) -> NotificationSchema | list[NotificationSchema]:
        """Создать уведомления из события задачи (для всех assignees)."""
        event_to_type = {
            "created": NotificationType.TASK_CREATED,
            "updated": NotificationType.TASK_UPDATED,
            "assigned": NotificationType.TASK_ASSIGNED,
            "status_changed": NotificationType.TASK_STATUS_CHANGED,
            "deleted": NotificationType.TASK_DELETED,
            "priority_escalated": NotificationType.TASK_PRIORITY_ESCALATED,
        }

        notification_type = event_to_type.get(message.event_type, NotificationType.TASK_UPDATED)

        # Собираем уникальных получателей
        recipients = set(message.assignees) if message.assignees else set()
        if message.assignee:
            recipients.add(message.assignee)
        if not recipients:
            recipients.add("unknown")

        created_notifications = []
        for recipient in recipients:
            notification = CreateNotification(
                task_id=message.task_id,
                recipient=recipient,
                notification_type=notification_type,
                title=f"Task event: {message.event_type}",
                message=message.model_dump_json(),
            )

            async with self._database.session() as session:
                created = await self._repository.create_notification(session, notification)
                created_notifications.append(created)

        logger.info(
            f"Created {len(created_notifications)} notifications "
            f"for task {message.task_id} ({message.event_type})"
        )

        return created_notifications[0] if len(created_notifications) == 1 else created_notifications

