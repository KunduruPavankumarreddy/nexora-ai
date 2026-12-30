"""Read local inventory on demand. Never pull models or warm vision implicitly."""

import argparse
import asyncio
import json
from time import perf_counter

import httpx

from app.config.settings import settings
from app.rag.provider import EMBED, LOCAL_CONTEXT, VISION, Local, Unavailable, endpoint


async def inventory(transport=None):
    try:
        async with (
            asyncio.timeout(4),
            httpx.AsyncClient(
                base_url=endpoint(),
                verify=LOCAL_CONTEXT,
                transport=transport,
                trust_env=False,
                timeout=3,
                follow_redirects=False,
            ) as client,
        ):
            reply = await client.get("/api/tags")
            reply.raise_for_status()
            names = {entry["name"] for entry in reply.json()["models"]}
            return {
                role: name in names
                for role, name in (
                    ("chat", settings.LLM_MODEL),
                    ("embedding", EMBED),
                    ("vision", VISION),
                )
            }
    except (TimeoutError, httpx.HTTPError, ValueError, TypeError, KeyError):
        raise Unavailable("Local model inventory unavailable") from None


async def preflight(warm, transport=None):
    status = await inventory(transport)
    ready = status["chat"] and status["embedding"]
    report = {"ready": ready, "installed": status}
    if ready and warm:
        model = Local(transport)
        for key in ["first_ms", "repeat_ms"]:
            start = perf_counter()
            await model.embed(["Synthetic availability check"])
            choice = await model.choose(
                "How many doors are there?", ["There are two doors."]
            )
            if choice != 1:
                raise Unavailable("Selection check failed")
            report[key] = round((perf_counter() - start) * 1000, 2)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--warm", action="store_true")
    try:
        report = asyncio.run(preflight(parser.parse_args().warm))
    except Unavailable as exc:
        raise SystemExit(str(exc)) from None
    print(json.dumps(report))
    if not report["ready"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
