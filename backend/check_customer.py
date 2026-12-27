import asyncio
from sqlalchemy import select
from app.database.session import AsyncSessionLocal
from app.models.customer import Customer

CUSTOMER_ID = "b66c8c60-9972-492a-92ee-9ab3eec588ac"

async def main():
    async with AsyncSessionLocal() as session:
        customer = await session.get(Customer, CUSTOMER_ID)

        if customer:
            print("Customer found:", True)
            print("Phone length:", len(customer.phone or ""))
            print("Phone format valid:", bool(
                customer.phone and customer.phone.isdigit()
                and len(customer.phone) == 10
            ))
            print("Registered phone:", customer.phone)
        else:
            print("Customer found:", False)

asyncio.run(main())