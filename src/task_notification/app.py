import asyncio
from contextlib import asynccontextmanager

from dishka.integrations.fastapi import setup_dishka as setup_dishka_fastapi
from dishka.integrations.faststream import setup_dishka as setup_dishka_faststream
from fastapi import FastAPI
from faststream import FastStream
from starlette.middleware.cors import CORSMiddleware

from task_notification.api.health_check.health_check_router import health_check_router
from task_notification.api.metrics import metrics_router
from task_notification.api.notifications import notifications_router
from task_notification.api.rabbit_subscriber import router as rabbit_subscriber
from task_notification.core.config import settings
from task_notification.core.logger import get_logger
from task_notification.core.providers.setup import container
from task_notification.domain.metrics.registry_metrics import setup_metrics
from task_notification.infrastructure.postgres.database import Database
from task_notification.infrastructure.postgres.telegram_repository import TelegramRepository
from task_notification.infrastructure.telegram.bot import (
    create_bot,
    create_bot_dispatcher,
    init_bot_dependencies,
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan для управления жизненным циклом приложения."""
    bot_task = None
    bot = create_bot()

    if bot:
        # Инициализируем зависимости бота
        database = Database(settings.postgres_url)
        telegram_repo = TelegramRepository()
        init_bot_dependencies(database, telegram_repo)

        dp = create_bot_dispatcher()
        bot_task = asyncio.create_task(dp.start_polling(bot))
        logger.info("Telegram Bot polling started")

    yield

    if bot_task:
        bot_task.cancel()
        try:
            await bot_task
        except asyncio.CancelledError:
            pass
        if bot:
            await bot.session.close()
        logger.info("Telegram Bot stopped")

    await app.state.dishka_container.close()


def create_app() -> FastAPI:
    """Создание приложения FastAPI."""
    app = FastAPI(
        title="Task Notification Service",
        description="Сервис уведомлений о задачах",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        root_path=settings.ROOT_PATH,
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Роутеры API
    app.include_router(notifications_router, prefix="/api/v1", tags=["Notifications"])
    app.include_router(health_check_router)
    app.include_router(metrics_router)

    # RabbitMQ subscriber
    setup_dishka_faststream(container, FastStream(rabbit_subscriber.broker))
    app.include_router(rabbit_subscriber, tags=["RabbitMQ Subscriber"])

    # Метрики
    setup_metrics(app)

    # DI контейнер
    setup_dishka_fastapi(container, app)

    return app


app = create_app()
