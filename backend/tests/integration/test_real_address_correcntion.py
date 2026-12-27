
import asyncio
from uuid import UUID

from app.database.session import AsyncSessionLocal
from app.workflows.address_correction import AddressCorrectionWorkflow

async def main():
    workflow = AddressCorrectionWorkflow()

    async with AsyncSessionLocal() as session:
        result = await workflow.execute(
            session=session,
            conversation_id=UUID(
                "b6e3bb0d-b282-4fdc-bb0f-ab559bf237d9"
            ),
            new_address={
                "line1": "Flat 2A, 200 Gandhi Nagar",
                "landmark": "Gandhi Nagar Main Road",
                "city": "Hyderabad",
                "pincode": "500081",
            },
        )

        print("ADDRESS CORRECTION RESULT:")
        print(result)

if __name__ == "__main__":
    asyncio.run(main())
