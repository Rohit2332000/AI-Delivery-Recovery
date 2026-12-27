import asyncio
from app.integrations.tms_client import TMSClient


async def main():
    async with TMSClient() as client:
        result = await client.get_shipment("DLV5217100013")
        print(result)


if __name__ == "__main__":
    asyncio.run(main())