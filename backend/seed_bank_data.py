"""Seed bank system with test data."""

import asyncio
import random
from datetime import datetime, timedelta
from app.core.database import async_session
from app.core.security import hash_password
from app.models.bank_institution import BankInstitution
from app.models.bank_user import BankUser
from app.models.bank_customer import BankCustomer
from app.models.user import User
from sqlalchemy import select

NIGERIAN_BANKS = [
    {"name": "Access Bank", "code": "000014"},
    {"name": "GTBank", "code": "000013"},
    {"name": "UBA", "code": "000018"},
    {"name": "Zenith Bank", "code": "000015"},
]

FIRST_NAMES = ["Chukwuemeka", "Adebayo", "Oluwaseun", "Ibrahim", "Nnamdi", "Funke", "Blessing", "Emeka"]
LAST_NAMES = ["Okonkwo", "Adeyemi", "Okafor", "Mohammed", "Eze", "Abubakar"]

def random_phone():
    prefixes = ["0803", "0806", "0703", "0813"]
    return f"+234{random.choice(prefixes)}{random.randint(1000000, 9999999)}"

def random_nin():
    return f"{random.randint(10000000000, 99999999999)}"

async def seed():
    async with async_session() as db:
        print("🌱 Seeding bank system...")
        
        # Create bank institutions
        institutions = []
        for bank_data in NIGERIAN_BANKS:
            result = await db.execute(
                select(BankInstitution).where(BankInstitution.bank_name == bank_data["name"])
            )
            existing = result.scalar_one_or_none()
            if not existing:
                bank = BankInstitution(
                    bank_name=bank_data["name"],
                    bank_code=bank_data["code"],
                    partnership_status="active",
                    commission_rate=2.5
                )
                db.add(bank)
                await db.flush()
                institutions.append(bank)
                print(f"  ✅ Created: {bank_data['name']}")
            else:
                institutions.append(existing)
                print(f"  ⏭️  Already exists: {bank_data['name']}")
        
        # Create bank users (2 per bank)
        bank_users = []
        for bank in institutions:
            for i in range(2):
                first_name = random.choice(FIRST_NAMES)
                last_name = random.choice(LAST_NAMES)
                email = f"{first_name.lower()}.{last_name.lower()}@{bank.bank_name.lower().replace(' ', '')}.com"
                
                result = await db.execute(select(BankUser).where(BankUser.email == email))
                existing = result.scalar_one_or_none()
                if not existing:
                    user = BankUser(
                        bank_institution_id=bank.id,
                        first_name=first_name,
                        last_name=last_name,
                        email=email,
                        phone=random_phone(),
                        hashed_password=hash_password("password123"),
                        role="bank_staff",
                        is_active=True
                    )
                    db.add(user)
                    await db.flush()
                    bank_users.append(user)
                    print(f"  ✅ Created bank user: {first_name} {last_name} ({bank.bank_name})")
        
        # Create bank customers (mixed verified/pending)
        verified_count = 0
        pending_count = 0
        
        for bank_user in bank_users:
            # Each bank user creates 3-5 customers
            for _ in range(random.randint(3, 5)):
                is_verified = random.random() < 0.7  # 70% verified
                
                customer = BankCustomer(
                    bank_institution_id=bank_user.bank_institution_id,
                    onboarded_by_bank_user_id=bank_user.id,
                    first_name=random.choice(FIRST_NAMES),
                    last_name=random.choice(LAST_NAMES),
                    phone=random_phone(),
                    email=f"customer{random.randint(1,1000)}@email.com",
                    nin=random_nin(),
                    nin_verified=is_verified,
                    verification_status="verified" if is_verified else "pending",
                    verified_at=datetime.now() - timedelta(days=random.randint(1, 10)) if is_verified else None,
                    created_at=datetime.now() - timedelta(days=random.randint(1, 30))
                )
                db.add(customer)
                
                if is_verified:
                    verified_count += 1
                else:
                    pending_count += 1
        
        await db.commit()
        
        print(f"\n📊 SEED COMPLETE!")
        print(f"  🏦 Banks: {len(institutions)}")
        print(f"  👥 Bank Users: {len(bank_users)}")
        print(f"  👤 Bank Customers:")
        print(f"     ✅ Verified: {verified_count}")
        print(f"     ⏳ Pending: {pending_count}")
        print(f"\n🔐 Bank User Login: password123")
        print(f"👑 Admin Login: admin@evfleet.ng / admin123")

if __name__ == "__main__":
    asyncio.run(seed())