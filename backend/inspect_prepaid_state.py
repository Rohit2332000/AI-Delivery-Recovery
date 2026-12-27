import asyncio
from sqlalchemy import select
from app.database.session import AsyncSessionLocal
from app.models.ndr import NDR
from app.models.recovery_action import RecoveryAction

SHIPMENT_ID = "3eadab76-9b87-4410-b47a-7a3c1637e266"

async def main():
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(NDR).where(NDR.shipment_id == SHIPMENT_ID)
        )
        ndrs = result.scalars().all()

        print("NDR records:")
        for ndr in ndrs:
            print("ID:", ndr.id, "| Status:", ndr.status)

        result = await session.execute(
            select(RecoveryAction).where(
                RecoveryAction.shipment_id == SHIPMENT_ID
            )
        )
        actions = result.scalars().all()

        print("\nRecovery actions:")
        for action in actions:
            print(
                "Type:", action.action_type,
                "| Status:", action.status,
                "| ID:", action.id
            )

asyncio.run(main())
