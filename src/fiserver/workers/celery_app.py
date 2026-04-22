"""Celery application factory.

Entry points
------------
Worker:  fiserver-worker  (runs tasks)
Beat:    fiserver-beat    (sends scheduled signals)

Or directly via celery CLI:
    celery -A fiserver.workers.celery_app worker -l info -c 4
    celery -A fiserver.workers.celery_app beat   -l info
"""

from __future__ import annotations

import sys

from celery import Celery

from fiserver.config import settings

_TASK_MODULES = [
    "fiserver.workers.tasks.news",
]


def create_celery_app() -> Celery:
    app = Celery("fiserver")

    app.conf.update(
        broker_url=settings.celery_broker_url,
        result_backend=settings.celery_result_backend,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        worker_prefetch_multiplier=1,
        task_acks_late=True,
    )

    app.conf.beat_schedule = {
        "fetch-eth-news": {
            "task": "fiserver.workers.tasks.news.fetch_and_cache_eth_news",
            "schedule": settings.celery_news_fetch_interval,
            "options": {"expires": settings.celery_news_fetch_interval - 10},
        },
    }

    app.autodiscover_tasks(_TASK_MODULES)
    return app


celery_app = create_celery_app()


def main_worker() -> None:
    """Entry point: fiserver-worker"""
    argv = [
        "worker",
        "--loglevel=info",
        "--concurrency=4",
        "-Q", "default",
    ]
    celery_app.worker_main(argv=argv)


def main_beat() -> None:
    """Entry point: fiserver-beat"""
    argv = [
        "beat",
        "--loglevel=info",
        "--scheduler=celery.beat:PersistentScheduler",
    ]
    sys.exit(celery_app.start(argv=argv))
