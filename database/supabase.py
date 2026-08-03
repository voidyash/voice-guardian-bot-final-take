from __future__ import annotations

import logging

import httpx
from supabase import Client, create_client
from supabase.client import ClientOptions

logger = logging.getLogger("guardian.database")


def create_supabase_client(url: str, key: str) -> Client:
    options = ClientOptions(
        postgrest_client_timeout=15,
        # postgrest_client_retries=2,
        # storage_client_timeout=15,
        # storage_client_retries=2,
        storage_client_timeout=20,
        auto_refresh_token=False,
        persist_session=False,
    )
    client = create_client(url, key, options=options)
    _probe_connection(client)
    return client


def _probe_connection(client: Client) -> None:
    try:
        client.from_("guild_settings").select("guild_id").limit(1).execute()
        logger.info("Supabase connectivity probe succeeded")
    except httpx.HTTPError as exc:
        logger.warning("Supabase connectivity probe failed: %s", exc)
