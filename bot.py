from __future__ import annotations

import asyncio

from config import Config, ConfigError
from core.bot import GuardianBot
from core.logger import setup_logging


async def main() -> None:
    """Load configuration, create the bot and run it."""
    try:
        config = Config.from_env()
    except ConfigError as exc:
        raise SystemExit(f"Configuration error: {exc}") from exc

    logger = setup_logging(log_dir=config.log_dir, level=config.log_level)
    logger.info("Starting Discord Voice Guardian Bot…")

    bot = GuardianBot(config)
    try:
        await bot.start(config.discord_token, reconnect=True)
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as exc:  # noqa: BLE001 - log and exit cleanly
        logger.exception("Fatal error while running the bot: %s", exc)
    finally:
        await bot.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
