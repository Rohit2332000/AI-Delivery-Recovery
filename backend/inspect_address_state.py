import asyncio
from sqlalchemy import text
from app.database.session import AsyncSessionLocal

async def main():
    async with AsyncSessionLocal() as session:
        queries = {
            "NDR events": """
                SELECT id, status
                FROM ndr_events
                WHERE shipment_id = :shipment_id
            """,
            "Recovery actions": """
                SELECT id, action_type, status, idempotency_key
                FROM recovery_actions
                WHERE shipment_id = :shipment_id
            """,
        }

        shipment_id = "ec1fdeb6-13dd-4a6d-a395-2d7edfa63532"

        for title, query in queries.items():
            print(f"\n--- {title} ---")
            result = await session.execute(
                text(query), {"shipment_id": shipment_id}
            )
            for row in result.mappings():
                print(dict(row))

asyncio.run(main())
