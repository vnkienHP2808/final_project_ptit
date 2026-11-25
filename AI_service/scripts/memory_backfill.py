"""Memory v2 (0012): embed past user questions so earlier conversations can be searched, then learn each user's
habits once. Safe to run again; questions already embedded are skipped. Run: python scripts/memory_backfill.py"""

import asyncio

from app.bootstrap import get_memory_service


async def main() -> None:
    memory = get_memory_service()
    embedded = await memory.backfill_embeddings()
    print(f"embedded {embedded} past questions")
    for user_id in await memory.repository.users_with_questions():
        print(f"user {user_id}: {await memory.consolidate(user_id)} habits")


if __name__ == "__main__":
    asyncio.run(main())
