#!/usr/bin/env python3
"""
NDIS Multi-Tenant Database Synthetic Data Generator

This script generates realistic synthetic test data for the NDIS SaaS platform.
It populates both public schema (shared) and tenant-specific schemas with
interconnected data that respects foreign key constraints.

Usage:
    python synthetic_generator.py --tenants 3 --participants 50 --employees 20
"""

import asyncio
import argparse
import random
import json
import os
from datetime import datetime, date, time, timedelta
from decimal import Decimal
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

import asyncpg
from faker import Faker
from faker.providers import BaseProvider
from dotenv import load_dotenv


# Load environment variables
load_dotenv()

# Initialize Faker
fake = Faker('en_AU')  # Australian locale


class NDISProvider(BaseProvider):
    """Custom Faker provider for NDIS-specific data"""
    
    disability_types = [
        'Intellectual Disability', 'Autism Spectrum Disorder', 'Physical Disability',
        'Psychosocial Disability', 'Sensory Disability', 'Acquired Brain Injury',
        'Neurological Disorder', 'Multiple Disabilities'
    ]
    
    support_levels = [
        'High Support Needs', 'Medium Support Needs', 'Low Support Needs'
    ]
    
    service_types = [
        'Personal Care', 'Community Access', 'Respite Care', 
        'Supported Independent Living', 'Transport', 'Household Tasks',
        'Social Activities', 'Life Skills Development', 'Therapy Services'
    ]
    
    funding_sources = ['NDIS', 'Private', 'Medicare', 'Department of Health']
    
    def ndis_number(self):
        """Generate fake NDIS number"""
        return f"{random.randint(4300000000, 4399999999)}"
    
    def disability_type(self):
        return self.random_element(self.disability_types)
    
    def support_level(self):
        return self.random_element(self.support_levels)
    
    def service_type(self):
        return self.random_element(self.service_types)
    
    def funding_source(self):
        return self.random_element(self.funding_sources)


# Add custom provider to Faker
fake.add_provider(NDISProvider)


@dataclass
class GenerationStats:
    """Track data generation statistics"""
    tenants_created: int = 0
    tables_populated: Dict[str, int] = None
    
    def __post_init__(self):
        if self.tables_populated is None:
            self.tables_populated = {}


class SyntheticDataGenerator:
    """Main class for generating synthetic NDIS data"""
    
    def __init__(self, connection_pool: asyncpg.Pool):
        self.pool = connection_pool
        self.stats = GenerationStats()
        self.tenant_data = {}  # Store tenant-specific data for relationships
    
    async def set_session_context(self, conn, tenant_id: str, user_id: str = None):
        """Set both tenant and user context for the session"""
        await conn.execute(f"SELECT public.set_tenant_context($1)", tenant_id)
        if user_id:
            await conn.execute(f"SELECT set_config('app.current_user_id', $1, true)", str(user_id))
    
    async def generate_all_data(self, num_tenants: int, participants_per_tenant: int, 
                               employees_per_tenant: int, seed: Optional[int] = None):
        """Generate all synthetic data"""
        if seed:
            fake.seed_instance(seed)
            random.seed(seed)
        
        print(f"   Starting synthetic data generation...")
        print(f"   Tenants: {num_tenants}")
        print(f"   Participants per tenant: {participants_per_tenant}")
        print(f"   Employees per tenant: {employees_per_tenant}")
        if seed:
            print(f"   Seed: {seed}")
        print()
        
        # Step 1: Seed public/shared tables
        await self.seed_public_tables(num_tenants, participants_per_tenant, employees_per_tenant)
        
        # Step 2: Create tenant schemas and seed tenant-specific data
        for i in range(1, num_tenants + 1):
            tenant_id = f"tenant_{i:03d}"
            await self.create_and_seed_tenant(tenant_id, participants_per_tenant, employees_per_tenant)
        
        self.print_summary()
    
    async def seed_public_tables(self, num_tenants: int, participants_per_tenant: int, employees_per_tenant: int):
        """Populate shared public schema tables"""
        print("  Seeding public schema tables...")
        
        async with self.pool.acquire() as conn:
            # Create pricing plans
            plans = []
            for i in range(5):
                plan = {
                    'plan_name': fake.catch_phrase() + ' Plan',
                    'plan_type': random.choice(['participant_based', 'feature_based', 'hybrid']),
                    'base_price': round(random.uniform(50, 500), 2),
                    'participant_limit': random.choice([10, 25, 50, 100, None]),
                    'user_limit': random.choice([5, 10, 20, 50]),
                    'features': json.dumps({
                        'roster_management': True,
                        'invoicing': True,
                        'reporting': random.choice([True, False]),
                        'mobile_app': False
                    }),
                    'billing_cycle': random.choice(['monthly', 'annual']),
                    'stripe_price_id': f"price_{fake.lexify(text='?'*10)}"
                }
                plans.append(plan)
            
            plan_ids = []
            for plan in plans:
                result = await conn.fetchrow("""
                    INSERT INTO public.pricing_plans 
                    (plan_name, plan_type, base_price, participant_limit, user_limit, features, billing_cycle, stripe_price_id)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    RETURNING plan_id
                """, *plan.values())
                plan_ids.append(result)
            
            self.stats.tables_populated['pricing_plans'] = len(plans)
            
            # Create tenants
            tenants = []
            for i in range(1, num_tenants + 1):
                tenant_id = f"tenant_{i:03d}"
                tenant = {
                    'tenant_id': tenant_id,
                    'tenant_name': fake.company(),
                    'abn': fake.numerify('## ### ### ###'),
                    'primary_contact_name': fake.name(),
                    'contact_phone': fake.phone_number(),
                    'contact_email': fake.company_email(),
                    'address': fake.street_address(),
                    'state': fake.state_abbr(),
                    'postcode': fake.postcode(),
                    'settings': json.dumps({
                        'timezone': 'Australia/Sydney',
                        'business_hours': {'start': '08:00', 'end': '17:00'},
                        'notification_preferences': {'email': True, 'sms': False}
                    }),
                    'subscription_status': random.choice(['trial', 'active']),
                    'max_participants': random.choice([50, 100, 200]),
                    'max_users': random.choice([10, 20, 50])
                }
                tenants.append(tenant)
            
            await conn.executemany("""
                INSERT INTO public.tenants 
                (tenant_id, tenant_name, abn, primary_contact_name, contact_phone, contact_email, 
                 address, state, postcode, settings, subscription_status, max_participants, max_users)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
            """, [tuple(tenant.values()) for tenant in tenants])
            
            self.stats.tables_populated['tenants'] = len(tenants)
            self.stats.tenants_created = len(tenants)
            
            # Create tenant subscriptions
            subscriptions = []
            for i, plan_id in enumerate(plan_ids[:num_tenants], 1):  # Fixed to use only as many plans as tenants
                subscription = {
                    'tenant_id': f"tenant_{i:03d}",
                    'plan_id': plan_id['plan_id'],
                    'status': random.choice(['trial', 'active']),
                    'stripe_subscription_id': f"sub_{fake.lexify(text='?'*14)}",
                    'start_date': fake.date_between(start_date='-1y', end_date='today'),
                    'trial_end_date': fake.date_between(start_date='today', end_date='+30d')
                }
                subscription['next_billing_date'] = subscription['start_date'] + timedelta(days=30)
                subscriptions.append(subscription)
            
            await conn.executemany("""
                INSERT INTO public.tenant_subscriptions 
                (tenant_id, plan_id, status, stripe_subscription_id, start_date, trial_end_date, next_billing_date)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
            """, [tuple(sub.values()) for sub in subscriptions])
            
            self.stats.tables_populated['tenant_subscriptions'] = len(subscriptions)
            
            # Create users
            users = []
            user_tenants = []
            
            for i in range(1, num_tenants + 1):
                tenant_id = f"tenant_{i:03d}"
                
                # Calculate required users based on participants and employees that will be created
                # All employees need user accounts, and 75% of participants need accounts (active/inactive/archived)
                required_users = employees_per_tenant + int(participants_per_tenant * 0.75)
                # Add some extra users for flexibility (20% buffer)
                num_users = max(required_users + int(required_users * 0.2), 10)
                tenant_users = []
                
                for j in range(num_users):
                    user = {
                        'email': fake.unique.email(),
                        'phone': fake.phone_number(),
                        'password_hash': fake.sha256(),
                        'first_name': fake.first_name(),
                        'last_name': fake.last_name(),
                        'profile_photo': f"https://example.com/photos/{fake.uuid4()}.jpg",
                        'email_verified_at': fake.date_time_between(start_date='-1y') if random.random() > 0.2 else None,
                        'last_login_at': fake.date_time_between(start_date='-30d') if random.random() > 0.3 else None,
                        'mfa_enabled': random.choice([True, False])
                    }
                    users.append(user)
                    tenant_users.append(len(users) - 1)  # Track index for later reference
                
                # Assign roles to users for this tenant
                for idx, user_idx in enumerate(tenant_users):
                    role_id = random.randint(2, 6)  # Role IDs 2-6 from the schema
                    is_primary = idx == 0  # First user is primary
                    user_tenant = (user_idx, tenant_id, role_id, is_primary)
                    user_tenants.append(user_tenant)
            
            # Insert users
            user_records = []
            for user in users:
                result = await conn.fetchrow("""
                    INSERT INTO public.users 
                    (email, phone, password_hash, first_name, last_name, profile_photo, 
                    email_verified_at, last_login_at, mfa_enabled)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    RETURNING user_id
                """, *user.values())
                user_records.append(result)
            
            self.stats.tables_populated['users'] = len(users)
            
            # Create user-tenant associations
            user_tenant_records = []
            for i, (user_idx, tenant_id, role_id, is_primary) in enumerate(user_tenants):
                user_id = user_records[user_idx]['user_id']
                user_tenant_records.append((user_id, tenant_id, role_id, is_primary))
            
            await conn.executemany("""
                INSERT INTO public.user_tenants (user_id, tenant_id, role_id, is_primary)
                VALUES ($1, $2, $3, $4)
            """, user_tenant_records)
            
            self.stats.tables_populated['user_tenants'] = len(user_tenant_records)
            
            # Store user data for tenant schemas with full user details
            for i in range(1, num_tenants + 1):
                tenant_id = f"tenant_{i:03d}"
                # Get the actual user records that belong to this tenant
                tenant_user_details = []
                for user_idx, (original_idx, tid, _, _) in enumerate(user_tenants):
                    if tid == tenant_id:
                        user_record = user_records[original_idx]
                        user_detail = {
                            'user_id': user_record['user_id'],
                            'first_name': users[original_idx]['first_name'],
                            'last_name': users[original_idx]['last_name'],
                            'full_name': f"{users[original_idx]['first_name']} {users[original_idx]['last_name']}"
                        }
                        tenant_user_details.append(user_detail)
                
                self.tenant_data[tenant_id] = {
                    'user_ids': [u['user_id'] for u in tenant_user_details],
                    'user_details': tenant_user_details
                }
    
    async def create_and_seed_tenant(self, tenant_id: str, num_participants: int, num_employees: int):
        """Create tenant schema and populate with data"""
        print(f"  Creating and seeding tenant: {tenant_id}")
        
        async with self.pool.acquire() as conn:
            # Create tenant schema
            await conn.execute(f"SELECT public.create_tenant($1, $2, $3)", 
                             tenant_id, fake.company(), random.randint(1000, 9999))
            
            # Get tenant user IDs
            user_ids = self.tenant_data[tenant_id]['user_ids']
            
            # Use the first user as the "system user" for this tenant
            system_user_id = user_ids[0] if user_ids else None
            
            # Set tenant and user context
            await self.set_session_context(conn, tenant_id, system_user_id)
            
            # 1. Create participants
            participants = await self.create_participants(conn, tenant_id, num_participants)
            
            # 2. Create employees
            employees = await self.create_employees(conn, tenant_id, num_employees, user_ids)
            
            # 3. Create property and vehicle assets
            homes = await self.create_homes(conn, tenant_id)
            vehicles = await self.create_vehicles(conn, tenant_id, employees)
            
            # 4. Create service delivery data
            await self.create_service_delivery_data(conn, tenant_id, participants, employees)
            
            # 5. Create supporting data
            await self.create_supporting_data(conn, tenant_id, participants, employees)
            
            # 6. Create financial data
            await self.create_financial_data(conn, tenant_id, participants)
            
            # 7. Create incidents and feedback
            await self.create_incidents_and_feedback(conn, tenant_id, participants, employees, vehicles)
    
    async def create_participants(self, conn, tenant_id: str, count: int) -> List[str]:
        """Create participant records"""
        participants = []
        participant_ids = []
        
        # Get available user details for participant assignments
        user_details = self.tenant_data[tenant_id]['user_details']
        # Reserve some users for employees (first half), rest for participants
        participant_user_pool = user_details[len(user_details)//2:].copy() if user_details else []
        
        print(f"    Available users for participants: {len(participant_user_pool)}")
        
        for i in range(count):
            birth_date = fake.date_of_birth(minimum_age=18, maximum_age=80)
            participant_status = random.choice(['prospective', 'active', 'inactive', 'archived'])
            
            # Assign user_id based on participant status - participants who receive services need portal access
            if participant_status in ['active', 'inactive', 'archived'] and participant_user_pool:
                # These participants need portal access to view their care plans, rosters, etc.
                selected_user = participant_user_pool.pop(random.randint(0, len(participant_user_pool) - 1))
                user_id = selected_user['user_id']
                full_name = selected_user['full_name']
            else:
                # Prospective participants or no more users available
                user_id = None
                full_name = fake.name()
            
            participant = {
                'user_id': user_id,
                'full_name': full_name,
                'date_of_birth': birth_date,
                'ndis_number': fake.ndis_number(),
                'participant_status': participant_status,
                'primary_disability': fake.disability_type(),
                'disability_type': fake.disability_type(),
                'support_level': fake.support_level(),
                'contact_phone': fake.phone_number(),
                'contact_email': fake.email(),
                'address': fake.street_address(),
                'state': fake.state_abbr(),
                'postcode': fake.postcode(),
                'emergency_contact_name': fake.name(),
                'emergency_contact_phone': fake.phone_number(),
                'emergency_contact_relationship': random.choice(['Parent', 'Sibling', 'Spouse', 'Friend']),
                'medicare_number': fake.numerify('#### ### ### #'),
                'pension_number': fake.numerify('### ### ###'),
                'preferred_language': random.choice(['English', 'Mandarin', 'Arabic', 'Vietnamese', 'Italian']),
                'cultural_requirements': fake.text(max_nb_chars=200) if random.random() > 0.7 else None,
                'communication_preferences': json.dumps({
                    'method': random.choice(['email', 'phone', 'sms', 'app']),
                    'frequency': random.choice(['daily', 'weekly', 'as_needed']),
                    'accessible_format': random.choice([True, False])
                }),
                'metadata': json.dumps({
                    'notes': fake.text(max_nb_chars=100),
                    'tags': fake.words(nb=3)
                })
            }
            participants.append(participant)
        
        # Insert participants
        records = []
        for participant in participants:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.participants 
                (user_id, full_name, date_of_birth, ndis_number, participant_status, primary_disability, 
                disability_type, support_level, contact_phone, contact_email, address, state, postcode,
                emergency_contact_name, emergency_contact_phone, emergency_contact_relationship,
                medicare_number, pension_number, preferred_language, cultural_requirements,
                communication_preferences, metadata)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22)
                RETURNING participant_id
            """, *participant.values())
            records.append(result)
        
        participant_ids = [r['participant_id'] for r in records]
        self.stats.tables_populated[f'{tenant_id}_participants'] = len(participants)
        
        # Create participant preferences
        await self.create_participant_preferences(conn, tenant_id, participant_ids)
        
        # Create participant disabilities
        await self.create_participant_disabilities(conn, tenant_id, participant_ids)
        
        return participant_ids
    
    async def create_participant_preferences(self, conn, tenant_id: str, participant_ids: List[str]):
        """Create participant preferences"""
        preferences = []
        
        for participant_id in participant_ids:
            # Generate 3-8 preferences per participant
            for _ in range(random.randint(3, 8)):
                category = random.choice(['likes', 'dislikes', 'allergies', 'dietary', 'cultural', 'communication'])
                preference = {
                    'participant_id': participant_id,
                    'category': category,
                    'preference_type': self.get_preference_type(category),
                    'preference_value': self.get_preference_value(category),
                    'importance': random.choice(['low', 'medium', 'high', 'critical']),
                    'notes': fake.text(max_nb_chars=100) if random.random() > 0.5 else None
                }
                preferences.append(preference)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.participant_preferences 
            (participant_id, category, preference_type, preference_value, importance, notes)
            VALUES ($1, $2, $3, $4, $5, $6)
        """, [tuple(p.values()) for p in preferences])
        
        self.stats.tables_populated[f'{tenant_id}_participant_preferences'] = len(preferences)
    
    async def create_participant_disabilities(self, conn, tenant_id: str, participant_ids: List[str]):
        """Create participant disability records"""
        disabilities = []
        
        for participant_id in participant_ids:
            # 1-3 disabilities per participant
            for _ in range(random.randint(1, 3)):
                disability = {
                    'participant_id': participant_id,
                    'disability_type': fake.disability_type(),
                    'disability_category': random.choice(['Primary', 'Secondary', 'Associated']),
                    'diagnosis_date': fake.date_between(start_date='-10y', end_date='-1y'),
                    'severity': random.choice(['mild', 'moderate', 'severe', 'profound']),
                    'impact_areas': json.dumps(fake.words(nb=random.randint(2, 5))),
                    'support_requirements': json.dumps({
                        'personal_care': random.choice([True, False]),
                        'mobility': random.choice([True, False]),
                        'communication': random.choice([True, False]),
                        'medication': random.choice([True, False])
                    }),
                    'medical_evidence_provided': random.choice([True, False])
                }
                disabilities.append(disability)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.participant_disabilities 
            (participant_id, disability_type, disability_category, diagnosis_date, severity, 
             impact_areas, support_requirements, medical_evidence_provided)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        """, [tuple(d.values()) for d in disabilities])
        
        self.stats.tables_populated[f'{tenant_id}_participant_disabilities'] = len(disabilities)
    
    async def create_employees(self, conn, tenant_id: str, count: int, user_ids: List) -> List[int]:
        """Create employee records"""
        employees = []
        employee_ids = []
        
        # Reserve first half of users for employees
        user_details = self.tenant_data[tenant_id]['user_details']
        employee_user_pool = user_details[:len(user_details)//2].copy() if user_details else []
        
        print(f"    Available users for employees: {len(employee_user_pool)}, Required: {count}")
        
        for i in range(count):
            # All employees must have user accounts for system access
            if not employee_user_pool:
                raise ValueError(f"Not enough users available for {count} employees in tenant {tenant_id}. "
                               f"Available users: {len(user_details[:len(user_details)//2])}")
            
            # Assign user_id from employee user pool (ensure unique assignments)
            selected_user = employee_user_pool.pop(random.randint(0, len(employee_user_pool) - 1))
            user_id = selected_user['user_id']
            full_name = selected_user['full_name']
            
            employee = {
                'user_id': user_id,
                'full_name': full_name,
                'employee_code': f"EMP{random.randint(1000, 9999)}",
                'employee_type': random.choice(['worker', 'coordinator', 'manager', 'admin']),
                'hire_date': fake.date_between(start_date='-2y', end_date='today'),
                'employment_status': random.choice(['active', 'inactive', 'on_leave']),
                'employment_contract_type': random.choice(['full_time', 'part_time', 'casual', 'contract']),
                'department': random.choice(['Community Support', 'Residential', 'Admin', 'Management']),
                'position': fake.job(),
                'qualifications': [fake.job() for _ in range(random.randint(1, 3))],
                'certifications': json.dumps([
                    {
                        'name': cert,
                        'expiry': fake.date_between(start_date='today', end_date='+2y').isoformat()
                    } for cert in ['First Aid', 'Manual Handling', 'Medication Administration'][:random.randint(1, 3)]
                ]),
                'pay_rate': round(random.uniform(25, 60), 2),
                'pay_frequency': random.choice(['hourly', 'weekly', 'fortnightly']),
                'bank_account_details': fake.iban(),
                'tax_file_number': fake.numerify('### ### ###'),
                'superannuation_details': json.dumps({
                    'fund_name': fake.company(),
                    'member_number': fake.numerify('###########')
                }),
                'emergency_contact': json.dumps({
                    'name': fake.name(),
                    'phone': fake.phone_number(),
                    'relationship': random.choice(['Partner', 'Parent', 'Sibling', 'Friend'])
                })
            }
            employees.append(employee)
        
        # Insert employees
        records = []
        for employee in employees:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.employees 
                (user_id, full_name, employee_code, employee_type, hire_date, employment_status, 
                employment_contract_type, department, position, qualifications, certifications,
                pay_rate, pay_frequency, bank_account_details, tax_file_number,
                superannuation_details, emergency_contact)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
                RETURNING employee_id
            """, *employee.values())
            records.append(result)
        
        employee_ids = [r['employee_id'] for r in records]
        self.stats.tables_populated[f'{tenant_id}_employees'] = len(employees)
        
        return employee_ids
    
    async def create_homes(self, conn, tenant_id: str) -> List[int]:
        """Create home/property records"""
        homes = []
        home_ids = []
        
        # Create 3-8 homes per tenant
        for i in range(random.randint(3, 8)):
            home = {
                'property_name': f"{fake.street_name()} {random.choice(['House', 'Villa', 'Residence'])}",
                'address': fake.street_address(),
                'suburb': fake.city(),
                'state': fake.state_abbr(),
                'postcode': fake.postcode(),
                'property_type': random.choice(['house', 'apartment', 'unit', 'townhouse']),
                'sda_type': random.choice(['basic', 'improved_liveability', 'fully_accessible', 'robust']),
                'total_rooms': random.randint(3, 8),
                'total_bathrooms': random.randint(1, 3),
                'accessible_bathrooms': random.randint(0, 2),
                'total_parking_spaces': random.randint(1, 4),
                'accessible_parking_spaces': random.randint(0, 2),
                'property_features': json.dumps(fake.words(nb=random.randint(3, 6))),
                'accessibility_features': json.dumps(['Ramp access', 'Wide doorways', 'Accessible bathroom'][:random.randint(1, 3)]),
                'safety_features': json.dumps(['Security system', 'Emergency buttons', 'Fire safety'][:random.randint(1, 3)]),
                'nearby_amenities': json.dumps(['Public transport', 'Shopping center', 'Medical facilities'][:random.randint(1, 3)]),
                'property_manager_name': fake.name(),
                'property_manager_phone': fake.phone_number(),
                'property_manager_email': fake.email(),
                'real_estate_agency': fake.company(),
                'lease_start_date': fake.date_between(start_date='-1y', end_date='today'),
                'lease_end_date': fake.date_between(start_date='today', end_date='+2y'),
                'rent_amount': round(random.uniform(2000, 8000), 2),
                'rent_frequency': random.choice(['weekly', 'fortnightly', 'monthly']),
                'maintenance_schedule': json.dumps({
                    'cleaning': 'weekly',
                    'garden': 'monthly',
                    'inspection': 'quarterly'
                }),
                'status': random.choice(['available', 'occupied', 'maintenance'])
            }
            homes.append(home)
        
        # Insert homes
        records = []
        for home in homes:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.homes 
                (property_name, address, suburb, state, postcode, property_type, sda_type,
                total_rooms, total_bathrooms, accessible_bathrooms, total_parking_spaces,
                accessible_parking_spaces, property_features, accessibility_features,
                safety_features, nearby_amenities, property_manager_name, property_manager_phone,
                property_manager_email, real_estate_agency, lease_start_date, lease_end_date,
                rent_amount, rent_frequency, maintenance_schedule, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26)
                RETURNING home_id
            """, *home.values())
            records.append(result)
        
        home_ids = [r['home_id'] for r in records]
        self.stats.tables_populated[f'{tenant_id}_homes'] = len(homes)
        
        return home_ids
    
    async def create_vehicles(self, conn, tenant_id: str, employee_ids: List[int]) -> List[int]:
        """Create vehicle records"""
        vehicles = []
        
        # Create 2-5 vehicles per tenant
        for i in range(random.randint(2, 5)):
            vehicle = {
                'registration_number': fake.license_plate(),
                'vehicle_name': f"{fake.color_name()} {fake.word().capitalize()}",
                'make': random.choice(['Toyota', 'Ford', 'Holden', 'Mazda', 'Hyundai']),
                'model': fake.word().capitalize(),
                'year': random.randint(2015, 2024),
                'vin': fake.lexify(text='?'*17).upper(),
                'color': fake.color_name(),
                'purchase_date': fake.date_between(start_date='-3y', end_date='today'),
                'purchase_price': round(random.uniform(25000, 80000), 2),
                'current_value': round(random.uniform(15000, 60000), 2),
                'odometer_reading': random.randint(10000, 200000),
                'fuel_type': random.choice(['petrol', 'diesel', 'hybrid']),
                'transmission_type': random.choice(['manual', 'automatic']),
                'seating_capacity': random.choice([5, 7, 8, 12]),
                'wheelchair_accessible': random.choice([True, False]),
                'accessibility_features': ['Wheelchair ramp', 'Hand controls', 'Swivel seats'][:random.randint(0, 3)],
                'safety_features': ['ABS', 'Airbags', 'Reversing camera'][:random.randint(1, 3)],
                'registration_expiry': fake.date_between(start_date='today', end_date='+1y'),
                'insurance_provider': fake.company(),
                'insurance_policy_number': fake.numerify('POL#######'),
                'insurance_expiry': fake.date_between(start_date='today', end_date='+1y'),
                'roadworthy_expiry': fake.date_between(start_date='today', end_date='+1y'),
                'next_service_date': fake.date_between(start_date='today', end_date='+6m'),
                'next_service_km': random.randint(200000, 250000),
                'assigned_driver_id': random.choice(employee_ids) if employee_ids else None,
                'home_base': fake.street_address(),
                'status': random.choice(['available', 'in_use', 'maintenance'])
            }
            vehicles.append(vehicle)
        
        # Insert vehicles
        records = []
        for vehicle in vehicles:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.vehicles 
                (registration_number, vehicle_name, make, model, year, vin, color, purchase_date,
                purchase_price, current_value, odometer_reading, fuel_type, transmission_type,
                seating_capacity, wheelchair_accessible, accessibility_features, safety_features,
                registration_expiry, insurance_provider, insurance_policy_number, insurance_expiry,
                roadworthy_expiry, next_service_date, next_service_km, assigned_driver_id, home_base, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26, $27)
                RETURNING vehicle_id
            """, *vehicle.values())
            records.append(result)
        
        vehicle_ids = [r['vehicle_id'] for r in records]
        self.stats.tables_populated[f'{tenant_id}_vehicles'] = len(vehicles)
        
        return vehicle_ids
    
    async def create_service_delivery_data(self, conn, tenant_id: str, participant_ids: List[str], employee_ids: List[int]):
        """Create service delivery related data"""
        user_ids = self.tenant_data[tenant_id]['user_ids']
        
        # Create funding records
        funding_records = []
        for participant_id in participant_ids:
            if random.random() > 0.2:  # 80% of participants have funding
                total_amount = round(random.uniform(10000, 150000), 2)
                spent_amount = round(random.uniform(0, total_amount * 0.7), 2)
                
                funding = {
                    'participant_id': participant_id,
                    'funding_source': fake.funding_source(),
                    'plan_number': fake.numerify('PLAN#######'),
                    'managed_by': random.choice(['self', 'plan', 'ndia', 'registered']),
                    'start_date': fake.date_between(start_date='-1y', end_date='today'),
                    'end_date': fake.date_between(start_date='today', end_date='+1y'),
                    'review_date': fake.date_between(start_date='today', end_date='+6m'),
                    'total_amount': total_amount,
                    'allocated_amount': round(total_amount * 0.9, 2),
                    'spent_amount': spent_amount,
                    'categories': json.dumps({
                        'core': round(total_amount * 0.6, 2),
                        'capital': round(total_amount * 0.2, 2),
                        'capacity': round(total_amount * 0.2, 2)
                    }),
                    'status': random.choice(['pending', 'active', 'expired']),
                    'notes': fake.text(max_nb_chars=200) if random.random() > 0.5 else None
                }
                funding_records.append(funding)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.funding 
            (participant_id, funding_source, plan_number, managed_by, start_date, end_date,
             review_date, total_amount, allocated_amount, spent_amount, categories, status, notes)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
        """, [tuple(f.values()) for f in funding_records])
        
        self.stats.tables_populated[f'{tenant_id}_funding'] = len(funding_records)
        
        # Create rosters
        rosters = []
        roster_ids = []
        
        # Generate rosters for the past 3 months and next 1 month
        start_date = datetime.now().date() - timedelta(days=90)
        end_date = datetime.now().date() + timedelta(days=30)
        
        for participant_id in participant_ids:
            # Generate 2-5 rosters per week for each participant
            current_date = start_date
            while current_date <= end_date:
                if random.random() > 0.3:  # 70% chance of having roster on any given day
                    roster = {
                        'participant_id': participant_id,
                        'employee_id': random.choice(employee_ids) if employee_ids else None,
                        'staff_name': fake.name(),
                        'service_date': current_date,
                        'start_time': time(random.randint(8, 16), random.choice([0, 30])),
                        'end_time': time(random.randint(10, 20), random.choice([0, 30])),
                        'actual_start_time': fake.date_time_between(start_date=current_date, end_date=current_date) if current_date <= datetime.now().date() else None,
                        'actual_end_time': fake.date_time_between(start_date=current_date, end_date=current_date) if current_date <= datetime.now().date() else None,
                        'duration_hours': round(random.uniform(1, 8), 2),
                        'service_type': fake.service_type(),
                        'service_category': random.choice(['Personal Care', 'Community', 'Domestic', 'Social']),
                        'funding_source': fake.funding_source(),
                        'roster_status': self.get_roster_status(current_date),
                        'is_recurring': random.choice([True, False]),
                        'recurrence_pattern': json.dumps({'frequency': 'weekly', 'days': ['Monday', 'Wednesday']}) if random.random() > 0.7 else None,
                        'is_group_support': random.choice([True, False]),
                        'group_participants': [random.choice(participant_ids)] if random.random() > 0.8 else [],
                        'ratio': random.choice(['1:1', '1:2', '1:3']),
                        'transport_required': random.choice([True, False]),
                        'transport_details': json.dumps({'pickup_time': '09:00', 'return_time': '15:00'}) if random.random() > 0.7 else None,
                        'tasks': json.dumps(fake.words(nb=random.randint(2, 5))),
                        'notes': fake.text(max_nb_chars=200) if random.random() > 0.5 else None,
                        'cancellation_reason': fake.sentence() if random.random() > 0.9 else None,
                        'created_by': random.choice(user_ids)
                    }
                    rosters.append(roster)
                
                current_date += timedelta(days=1)
        
        # Insert rosters in batches
        batch_size = 100
        all_roster_records = []
        for i in range(0, len(rosters), batch_size):
            batch = rosters[i:i + batch_size]
            for roster in batch:
                record = await conn.fetchrow(f"""
                    INSERT INTO {tenant_id}.rosters 
                    (participant_id, employee_id, staff_name, service_date, start_time, end_time,
                    actual_start_time, actual_end_time, duration_hours, service_type, service_category,
                    funding_source, roster_status, is_recurring, recurrence_pattern, is_group_support,
                    group_participants, ratio, transport_required, transport_details, tasks, notes,
                    cancellation_reason, created_by)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24)
                    RETURNING roster_id
                """, *roster.values())
                all_roster_records.append(record)
        
        roster_ids = [r['roster_id'] for r in all_roster_records]
        self.stats.tables_populated[f'{tenant_id}_rosters'] = len(rosters)
        
        # Create care plans
        care_plans = []
        for participant_id in participant_ids[:random.randint(20, len(participant_ids))]:  # Not all participants have care plans
            care_plan = {
                'participant_id': participant_id,
                'plan_name': f"{fake.word().capitalize()} Support Plan",
                'plan_type': random.choice(['initial', 'review', 'specialized']),
                'start_date': fake.date_between(start_date='-6m', end_date='today'),
                'end_date': fake.date_between(start_date='today', end_date='+1y'),
                'review_date': fake.date_between(start_date='today', end_date='+6m'),
                'objectives': json.dumps([fake.sentence() for _ in range(random.randint(2, 5))]),
                'strategies': json.dumps([fake.sentence() for _ in range(random.randint(2, 4))]),
                'outcomes': json.dumps([fake.sentence() for _ in range(random.randint(1, 3))]),
                'status': random.choice(['draft', 'active', 'review']),
                'created_by': random.choice(user_ids),
                'approved_by': random.choice(user_ids) if random.random() > 0.3 else None,
                'approved_at': fake.date_time_between(start_date='-1m') if random.random() > 0.3 else None
            }
            care_plans.append(care_plan)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.care_plans 
            (participant_id, plan_name, plan_type, start_date, end_date, review_date,
             objectives, strategies, outcomes, status, created_by, approved_by, approved_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
        """, [tuple(cp.values()) for cp in care_plans])
        
        self.stats.tables_populated[f'{tenant_id}_care_plans'] = len(care_plans)
        
        # Create case notes
        case_notes = []
        for _ in range(len(participant_ids) * random.randint(5, 15)):  # 5-15 notes per participant
            case_note = {
                'participant_id': random.choice(participant_ids),
                'roster_id': random.choice(roster_ids) if roster_ids and random.random() > 0.5 else None,
                'note_date': fake.date_between(start_date='-3m', end_date='today'),
                'note_time': time(random.randint(0, 23), random.randint(0, 59)),
                'note_type': random.choice(['general', 'progress', 'incident', 'health', 'behavior']),
                'note_category': random.choice(['Daily Living', 'Health', 'Social', 'Behavioral']),
                'note_content': fake.text(max_nb_chars=500),
                'is_urgent': random.choice([True, False]),
                'is_confidential': random.choice([True, False]),
                'follow_up_required': random.choice([True, False]),
                'follow_up_date': fake.date_between(start_date='today', end_date='+1m') if random.random() > 0.7 else None,
                'attachments': json.dumps([f"attachment_{fake.uuid4()}.pdf"] if random.random() > 0.8 else []),
                'author_id': random.choice(user_ids)
            }
            case_notes.append(case_note)
        
        # Insert case notes in batches
        batch_size = 100
        for i in range(0, len(case_notes), batch_size):
            batch = case_notes[i:i + batch_size]
            await conn.executemany(f"""
                INSERT INTO {tenant_id}.case_notes 
                (participant_id, roster_id, note_date, note_time, note_type, note_category,
                 note_content, is_urgent, is_confidential, follow_up_required, follow_up_date,
                 attachments, author_id)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
            """, [tuple(cn.values()) for cn in batch])
        
        self.stats.tables_populated[f'{tenant_id}_case_notes'] = len(case_notes)
        
        return roster_ids
    
    # ... [Rest of the methods remain the same: create_supporting_data, create_financial_data, 
    #      create_incidents_and_feedback, and all helper methods] ...
    
    # Include all the other methods from the original file here unchanged
    # For brevity, I'm not repeating them all, but they should be copied as-is
    
    async def create_supporting_data(self, conn, tenant_id: str, participant_ids: List[str], employee_ids: List[int]):
        """Create supporting data like medications, goals, training"""
        user_ids = self.tenant_data[tenant_id]['user_ids']
        
        # Create medications
        medications = []
        for participant_id in participant_ids:
            if random.random() > 0.4:  # 60% of participants have medications
                for _ in range(random.randint(1, 4)):
                    medication = {
                        'participant_id': participant_id,
                        'medication_name': fake.word().capitalize() + random.choice(['pine', 'xin', 'fen', 'zole']),
                        'generic_name': fake.word().capitalize(),
                        'medication_type': random.choice(['regular', 'prn', 'short_term']),
                        'dosage': f"{random.randint(5, 100)}mg",
                        'strength': f"{random.randint(1, 50)}mg",
                        'route': random.choice(['oral', 'topical', 'injection']),
                        'frequency': random.choice(['Once daily', 'Twice daily', 'Three times daily', 'As needed']),
                        'times_per_day': random.randint(1, 4),
                        'administration_times': [time(random.randint(8, 20), 0) for _ in range(random.randint(1, 3))],
                        'start_date': fake.date_between(start_date='-1y', end_date='today'),
                        'end_date': fake.date_between(start_date='today', end_date='+1y') if random.random() > 0.5 else None,
                        'prescriber_name': f"Dr. {fake.name()}",
                        'prescriber_phone': fake.phone_number(),
                        'pharmacy_name': f"{fake.company()} Pharmacy",
                        'pharmacy_phone': fake.phone_number(),
                        'side_effects': fake.text(max_nb_chars=100) if random.random() > 0.6 else None,
                        'special_instructions': fake.text(max_nb_chars=150) if random.random() > 0.7 else None,
                        'storage_requirements': random.choice(['Room temperature', 'Refrigerate', 'Keep dry'])
                    }
                    medications.append(medication)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.medications 
            (participant_id, medication_name, generic_name, medication_type, dosage, strength,
            route, frequency, times_per_day, administration_times, start_date, end_date,
            prescriber_name, prescriber_phone, pharmacy_name, pharmacy_phone, side_effects,
            special_instructions, storage_requirements)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
        """, [tuple(m.values()) for m in medications])
        
        self.stats.tables_populated[f'{tenant_id}_medications'] = len(medications)
        
        # Create goals
        goals = []
        for participant_id in participant_ids:
            for _ in range(random.randint(1, 4)):
                goal = {
                    'participant_id': participant_id,
                    'goal_category': random.choice(['Personal Care', 'Social Skills', 'Independence', 'Health']),
                    'goal_title': fake.sentence(nb_words=6),
                    'description': fake.text(max_nb_chars=300),
                    'smart_criteria': json.dumps({
                        'specific': fake.sentence(),
                        'measurable': fake.sentence(),
                        'achievable': fake.sentence(),
                        'relevant': fake.sentence(),
                        'timebound': fake.sentence()
                    }),
                    'baseline_measure': fake.sentence(),
                    'target_measure': fake.sentence(),
                    'current_measure': fake.sentence() if random.random() > 0.3 else None,
                    'target_date': fake.date_between(start_date='today', end_date='+1y'),
                    'review_frequency': random.choice(['weekly', 'monthly', 'quarterly']),
                    'progress_percentage': random.randint(0, 100),
                    'status': random.choice(['draft', 'active', 'on_hold', 'achieved']),
                    'strategies': json.dumps(fake.words(nb=random.randint(3, 6))),
                    'barriers': json.dumps(fake.words(nb=random.randint(0, 3)))
                }
                goals.append(goal)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.goals 
            (participant_id, goal_category, goal_title, description, smart_criteria,
             baseline_measure, target_measure, current_measure, target_date, review_frequency,
             progress_percentage, status, strategies, barriers)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
        """, [tuple(g.values()) for g in goals])
        
        self.stats.tables_populated[f'{tenant_id}_goals'] = len(goals)
        
        # Create training programs
        training_programs = []
        for _ in range(random.randint(5, 12)):
            program = {
                'program_name': fake.catch_phrase() + ' Training',
                'program_code': fake.lexify(text='TRG???'),
                'description': fake.text(max_nb_chars=300),
                'category': random.choice(['Safety', 'Skills Development', 'Compliance', 'Professional Development']),
                'target_audience': [random.choice(['worker', 'coordinator', 'manager', 'all'])],
                'duration_hours': round(random.uniform(2, 40), 2),
                'is_mandatory': random.choice([True, False]),
                'certification_name': fake.job() + ' Certificate' if random.random() > 0.5 else None,
                'certification_validity_days': random.choice([365, 730, 1095]) if random.random() > 0.5 else None,
                'max_attendees': random.randint(5, 25),
                'materials': json.dumps([f"material_{i}.pdf" for i in range(random.randint(1, 5))]),
                'created_by': random.choice(user_ids)
            }
            training_programs.append(program)
        
        program_records = []
        for program in training_programs:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.training_programs 
                (program_name, program_code, description, category, target_audience, duration_hours,
                is_mandatory, certification_name, certification_validity_days, max_attendees, materials, created_by)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                RETURNING program_id
            """, *program.values())
            program_records.append(result)
        
        program_ids = [r['program_id'] for r in program_records]
        self.stats.tables_populated[f'{tenant_id}_training_programs'] = len(training_programs)
        
        # Create training sessions
        training_sessions = []
        for program_id in program_ids:
            for _ in range(random.randint(1, 4)):  # 1-4 sessions per program
                session_date = fake.date_between(start_date='-6m', end_date='+3m')
                start_time = time(random.randint(9, 14), random.choice([0, 30]))
                end_time = time(start_time.hour + random.randint(2, 6), random.choice([0, 30]))
                
                session = {
                    'program_id': program_id,
                    'session_name': fake.catch_phrase() + ' Session',
                    'trainer_name': fake.name(),
                    'trainer_id': random.choice(user_ids),
                    'location': fake.street_address(),
                    'session_date': session_date,
                    'start_time': start_time,
                    'end_time': end_time,
                    'session_status': self.get_training_status(session_date),
                    'attendees_registered': random.randint(3, 20),
                    'notes': fake.text(max_nb_chars=200) if random.random() > 0.5 else None
                }
                training_sessions.append(session)
        
        session_records = []
        for session in training_sessions:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.training_sessions 
                (program_id, session_name, trainer_name, trainer_id, location, session_date,
                start_time, end_time, session_status, attendees_registered, notes)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                RETURNING session_id
            """, *session.values())
            session_records.append(result)
        
        session_ids = [r['session_id'] for r in session_records]
        self.stats.tables_populated[f'{tenant_id}_training_sessions'] = len(training_sessions)
        
        # Create training attendance
        training_attendance = []
        for session_id in session_ids:
            # Random subset of employees attend each session
            attending_employees = random.sample(employee_ids, random.randint(2, min(10, len(employee_ids))))
            
            for employee_id in attending_employees:
                attendance = {
                    'session_id': session_id,
                    'employee_id': employee_id,
                    'attendance_status': random.choice(['registered', 'present', 'absent', 'completed']),
                    'arrival_time': time(random.randint(8, 10), random.choice([0, 15, 30, 45])) if random.random() > 0.3 else None,
                    'completion_date': fake.date_between(start_date='-6m', end_date='today') if random.random() > 0.4 else None,
                    'certificate_number': fake.numerify('CERT######') if random.random() > 0.6 else None,
                    'certificate_expiry': fake.date_between(start_date='today', end_date='+2y') if random.random() > 0.6 else None,
                    'score': round(random.uniform(60, 100), 2) if random.random() > 0.3 else None,
                    'feedback': fake.text(max_nb_chars=200) if random.random() > 0.7 else None
                }
                training_attendance.append(attendance)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.training_attendance 
            (session_id, employee_id, attendance_status, arrival_time, completion_date,
             certificate_number, certificate_expiry, score, feedback)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        """, [tuple(ta.values()) for ta in training_attendance])
        
        self.stats.tables_populated[f'{tenant_id}_training_attendance'] = len(training_attendance)
    
    async def create_financial_data(self, conn, tenant_id: str, participant_ids: List[str]):
        """Create financial data including invoices and payments"""
        user_ids = self.tenant_data[tenant_id]['user_ids']
        
        # Create invoices
        invoices = []
        for participant_id in participant_ids:
            # Generate 3-12 invoices per participant over the past year
            for _ in range(random.randint(3, 12)):
                invoice_date = fake.date_between(start_date='-1y', end_date='today')
                service_start = invoice_date - timedelta(days=random.randint(7, 30))
                service_end = invoice_date - timedelta(days=random.randint(1, 7))
                
                # Generate line items
                line_items = []
                subtotal = 0
                for _ in range(random.randint(1, 5)):
                    quantity = random.randint(1, 20)
                    rate = round(random.uniform(45, 120), 2)
                    amount = quantity * rate
                    subtotal += amount
                    
                    line_items.append({
                        'service': fake.service_type(),
                        'description': fake.text(max_nb_chars=100),
                        'quantity': quantity,
                        'rate': rate,
                        'amount': amount
                    })
                
                tax_amount = round(subtotal * 0.1, 2)  # 10% GST
                total_amount = subtotal + tax_amount
                paid_amount = round(total_amount * random.uniform(0, 1.2), 2) if random.random() > 0.3 else 0
                
                invoice = {
                    'participant_id': participant_id,
                    'invoice_date': invoice_date,
                    'service_period_start': service_start,
                    'service_period_end': service_end,
                    'due_date': invoice_date + timedelta(days=30),
                    'line_items': json.dumps(line_items),
                    'subtotal': subtotal,
                    'tax_amount': tax_amount,
                    'total_amount': total_amount,
                    'paid_amount': paid_amount,
                    'payment_method': random.choice(['eft', 'credit_card', 'ndis_portal', 'cheque']) if paid_amount > 0 else None,
                    'payment_reference': fake.lexify(text='PAY???????') if paid_amount > 0 else None,
                    'status': self.get_invoice_status(total_amount, paid_amount, invoice_date),
                    'sent_date': invoice_date + timedelta(days=random.randint(0, 3)),
                    'paid_date': invoice_date + timedelta(days=random.randint(7, 45)) if paid_amount > 0 else None,
                    'xero_invoice_id': fake.lexify(text='XERO???????') if random.random() > 0.5 else None,
                    'notes': fake.text(max_nb_chars=150) if random.random() > 0.6 else None,
                    'created_by': random.choice(user_ids)
                }
                invoices.append(invoice)
        
        invoice_records = []
        for invoice in invoices:
            result = await conn.fetchrow(f"""
                INSERT INTO {tenant_id}.invoices 
                (participant_id, invoice_date, service_period_start, service_period_end, due_date,
                line_items, subtotal, tax_amount, total_amount, paid_amount, payment_method,
                payment_reference, status, sent_date, paid_date, xero_invoice_id, notes, created_by)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18)
                RETURNING invoice_id
            """, *invoice.values())
            invoice_records.append(result)
        
        invoice_ids = [r['invoice_id'] for r in invoice_records]
        self.stats.tables_populated[f'{tenant_id}_invoices'] = len(invoices)
        
        # Create invoice payments for paid invoices
        payments = []
        for i, invoice_id in enumerate(invoice_ids):
            if invoices[i]['paid_amount'] > 0:
                # Sometimes create multiple partial payments
                remaining = invoices[i]['paid_amount']
                payment_count = random.choices([1, 2, 3], weights=[70, 25, 5])[0]
                
                for j in range(payment_count):
                    if remaining <= 0:
                        break
                    
                    if j == payment_count - 1:  # Last payment gets remainder
                        amount = remaining
                    else:
                        amount = round(remaining * random.uniform(0.3, 0.7), 2)
                    
                    remaining -= amount
                    
                    payment = {
                        'invoice_id': invoice_id,
                        'payment_date': invoices[i]['paid_date'] + timedelta(days=j),
                        'amount': amount,
                        'payment_method': random.choice(['eft', 'credit_card', 'ndis_portal', 'cheque']),
                        'reference_number': fake.lexify(text='REF???????'),
                        'notes': fake.text(max_nb_chars=100) if random.random() > 0.7 else None,
                        'processed_by': random.choice(user_ids)
                    }
                    payments.append(payment)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.invoice_payments 
            (invoice_id, payment_date, amount, payment_method, reference_number, notes, processed_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
        """, [tuple(p.values()) for p in payments])
        
        self.stats.tables_populated[f'{tenant_id}_invoice_payments'] = len(payments)
    
    async def create_incidents_and_feedback(self, conn, tenant_id: str, participant_ids: List[str], 
                                          employee_ids: List[int], vehicle_ids: List[int]):
        """Create incidents, complaints, and feedback"""
        user_ids = self.tenant_data[tenant_id]['user_ids']
        
        # Create incidents
        incidents = []
        for _ in range(random.randint(10, 30)):
            incident_date = fake.date_between(start_date='-1y', end_date='today')
            incident = {
                'incident_date': incident_date,
                'incident_time': time(random.randint(0, 23), random.randint(0, 59)),
                'incident_type': random.choice(['Fall', 'Medication Error', 'Behavioral', 'Vehicle', 'Property Damage', 'Injury']),
                'incident_category': random.choice(['Safety', 'Health', 'Behavioral', 'Environmental']),
                'severity': random.choice(['minor', 'moderate', 'severe', 'critical']),
                'participant_id': random.choice(participant_ids) if random.random() > 0.2 else None,
                'employee_id': random.choice(employee_ids) if employee_ids and random.random() > 0.3 else None,
                'vehicle_id': random.choice(vehicle_ids) if vehicle_ids and random.random() > 0.8 else None,
                'location': fake.street_address(),
                'location_type': random.choice(['home', 'community', 'vehicle', 'office']),
                'description': fake.text(max_nb_chars=500),
                'immediate_actions': fake.text(max_nb_chars=300),
                'injuries_occurred': random.choice([True, False]),
                'injury_details': json.dumps({'type': 'Minor bruising', 'body_part': 'arm'}) if random.random() > 0.7 else None,
                'medical_treatment_required': random.choice([True, False]),
                'medical_treatment_details': fake.text(max_nb_chars=200) if random.random() > 0.8 else None,
                'witnesses': json.dumps([fake.name() for _ in range(random.randint(0, 3))]),
                'contributing_factors': json.dumps(fake.words(nb=random.randint(1, 4))),
                'preventive_measures': json.dumps(fake.words(nb=random.randint(1, 4))),
                'notifications_sent': json.dumps(['Family', 'NDIS', 'Management'][:random.randint(1, 3)]),
                'ndis_reportable': random.choice([True, False]),
                'ndis_report_date': incident_date + timedelta(days=random.randint(1, 7)) if random.random() > 0.5 else None,
                'police_involved': random.choice([True, False]),
                'police_report_number': fake.numerify('POL######') if random.random() > 0.9 else None,
                'insurance_claim_made': random.choice([True, False]),
                'insurance_claim_number': fake.numerify('INS######') if random.random() > 0.8 else None,
                'status': random.choice(['open', 'investigating', 'resolved', 'closed']),
                'follow_up_actions': json.dumps(fake.words(nb=random.randint(1, 3))),
                'reported_by': random.choice(user_ids),
                'investigated_by': random.choice(user_ids) if random.random() > 0.3 else None,
                'investigation_notes': fake.text(max_nb_chars=300) if random.random() > 0.4 else None,
                'closed_by': random.choice(user_ids) if random.random() > 0.5 else None,
                'closed_at': fake.date_time_between(start_date=incident_date) if random.random() > 0.5 else None,
                'attachments': json.dumps([f"incident_{fake.uuid4()}.pdf"] if random.random() > 0.7 else [])
            }
            incidents.append(incident)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.incidents 
            (incident_date, incident_time, incident_type, incident_category, severity,
             participant_id, employee_id, vehicle_id, location, location_type, description,
             immediate_actions, injuries_occurred, injury_details, medical_treatment_required,
             medical_treatment_details, witnesses, contributing_factors, preventive_measures,
             notifications_sent, ndis_reportable, ndis_report_date, police_involved,
             police_report_number, insurance_claim_made, insurance_claim_number, status,
             follow_up_actions, reported_by, investigated_by, investigation_notes, closed_by,
             closed_at, attachments)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26, $27, $28, $29, $30, $31, $32, $33, $34)
        """, [tuple(inc.values()) for inc in incidents])
        
        self.stats.tables_populated[f'{tenant_id}_incidents'] = len(incidents)
        
        # Create complaints
        complaints = []
        for _ in range(random.randint(5, 15)):
            complaint_date = fake.date_between(start_date='-1y', end_date='today')
            complaint = {
                'complaint_date': complaint_date,
                'complainant_name': fake.name(),
                'complainant_type': random.choice(['participant', 'family', 'staff', 'public']),
                'complainant_phone': fake.phone_number(),
                'complainant_email': fake.email(),
                'participant_id': random.choice(participant_ids) if random.random() > 0.3 else None,
                'complaint_category': random.choice(['Service Quality', 'Staff Behavior', 'Communication', 'Safety', 'Billing']),
                'complaint_details': fake.text(max_nb_chars=500),
                'severity': random.choice(['low', 'medium', 'high', 'critical']),
                'desired_outcome': fake.text(max_nb_chars=200),
                'investigation_notes': fake.text(max_nb_chars=300) if random.random() > 0.4 else None,
                'resolution_details': fake.text(max_nb_chars=300) if random.random() > 0.6 else None,
                'resolution_date': complaint_date + timedelta(days=random.randint(1, 30)) if random.random() > 0.4 else None,
                'status': random.choice(['open', 'investigating', 'resolved', 'closed']),
                'assigned_to': random.choice(user_ids),
                'follow_up_required': random.choice([True, False]),
                'follow_up_date': complaint_date + timedelta(days=random.randint(7, 30)) if random.random() > 0.6 else None,
                'satisfaction_rating': random.randint(1, 5) if random.random() > 0.5 else None,
                'attachments': json.dumps([f"complaint_{fake.uuid4()}.pdf"] if random.random() > 0.6 else [])
            }
            complaints.append(complaint)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.complaints 
            (complaint_date, complainant_name, complainant_type, complainant_phone, complainant_email,
             participant_id, complaint_category, complaint_details, severity, desired_outcome,
             investigation_notes, resolution_details, resolution_date, status, assigned_to,
             follow_up_required, follow_up_date, satisfaction_rating, attachments)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
        """, [tuple(c.values()) for c in complaints])
        
        self.stats.tables_populated[f'{tenant_id}_complaints'] = len(complaints)
        
        # Create feedback
        feedback_records = []
        for _ in range(random.randint(20, 50)):
            feedback = {
                'feedback_date': fake.date_between(start_date='-1y', end_date='today'),
                'feedback_type': random.choice(['compliment', 'suggestion', 'concern', 'general']),
                'feedback_source': random.choice(['participant', 'family', 'staff', 'survey']),
                'participant_id': random.choice(participant_ids) if random.random() > 0.4 else None,
                'employee_id': random.choice(employee_ids) if employee_ids and random.random() > 0.6 else None,
                'service_type': fake.service_type(),
                'feedback_content': fake.text(max_nb_chars=400),
                'rating': random.randint(1, 5),
                'categories': json.dumps(fake.words(nb=random.randint(1, 3))),
                'action_taken': fake.text(max_nb_chars=200) if random.random() > 0.5 else None,
                'response_sent': random.choice([True, False]),
                'response_date': fake.date_between(start_date='-1y', end_date='today') if random.random() > 0.6 else None
            }
            feedback_records.append(feedback)
        
        await conn.executemany(f"""
            INSERT INTO {tenant_id}.feedback 
            (feedback_date, feedback_type, feedback_source, participant_id, employee_id,
             service_type, feedback_content, rating, categories, action_taken, response_sent, response_date)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
        """, [tuple(f.values()) for f in feedback_records])
        
        self.stats.tables_populated[f'{tenant_id}_feedback'] = len(feedback_records)
    
    def get_preference_type(self, category: str) -> str:
        """Get appropriate preference type based on category"""
        types = {
            'likes': ['Food', 'Activity', 'Music', 'TV Show', 'Color'],
            'dislikes': ['Food', 'Activity', 'Noise', 'Texture', 'Situation'],
            'allergies': ['Food', 'Medication', 'Environmental', 'Skin'],
            'dietary': ['Vegetarian', 'Halal', 'Kosher', 'Gluten-free', 'Dairy-free'],
            'cultural': ['Religious Practice', 'Language', 'Celebration', 'Tradition'],
            'communication': ['Verbal', 'Visual', 'Written', 'Technology']
        }
        return random.choice(types.get(category, ['General']))
    
    def get_preference_value(self, category: str) -> str:
        """Get appropriate preference value based on category"""
        if category == 'likes':
            return random.choice(['Pizza', 'Swimming', 'Classical Music', 'Blue Color', 'Gardening'])
        elif category == 'dislikes':
            return random.choice(['Loud Noises', 'Spicy Food', 'Crowds', 'Bright Lights'])
        elif category == 'allergies':
            return random.choice(['Peanuts', 'Shellfish', 'Penicillin', 'Dust', 'Pollen'])
        elif category == 'dietary':
            return random.choice(['No meat', 'No pork', 'No dairy', 'Low salt', 'Soft foods'])
        elif category == 'cultural':
            return random.choice(['Prayer times', 'Traditional dress', 'Language support', 'Cultural celebrations'])
        else:
            return fake.word()
    
    def get_roster_status(self, service_date: date) -> str:
        """Determine roster status based on service date"""
        today = datetime.now().date()
        if service_date > today:
            return random.choice(['scheduled', 'confirmed'])
        elif service_date == today:
            return random.choice(['confirmed', 'in_progress'])
        else:
            return random.choices(['completed', 'cancelled', 'no_show'], weights=[85, 10, 5])[0]
    
    def get_training_status(self, session_date: date) -> str:
        """Determine training status based on session date"""
        today = datetime.now().date()
        if session_date > today:
            return random.choice(['scheduled'])
        else:
            return random.choices(['completed', 'cancelled'], weights=[90, 10])[0]
    
    def get_invoice_status(self, total: float, paid: float, invoice_date: date) -> str:
        """Determine invoice status based on payment and date"""
        today = datetime.now().date()
        due_date = invoice_date + timedelta(days=30)
        
        if paid >= total:
            return 'paid'
        elif paid > 0:
            return 'partial'
        elif today > due_date:
            return 'overdue'
        elif today > invoice_date:
            return random.choice(['sent', 'viewed'])
        else:
            return 'draft'
    
    def print_summary(self):
        """Print generation summary"""
        print("\n" + "="*60)
        print("SYNTHETIC DATA GENERATION SUMMARY")
        print("="*60)
        
        print(f"Tenants created: {self.stats.tenants_created}")
        print(f"Tables populated: {len(self.stats.tables_populated)}")
        print()
        
        # Group by schema
        public_tables = {k: v for k, v in self.stats.tables_populated.items() 
                        if not k.startswith('tenant_')}
        
        print("Public Schema:")
        for table, count in public_tables.items():
            print(f"   {table}: {count:,} records")
        
        print()
        
        # Tenant schemas
        tenant_tables = {}
        for table, count in self.stats.tables_populated.items():
            if table.startswith('tenant_'):
                parts = table.split('_', 2)  # Split into at most 3 parts
                if len(parts) >= 3:
                    schema = '_'.join(parts[:2])  # tenant_XXX
                    table_name = parts[2]  # the rest is the table name
                    if schema not in tenant_tables:
                        tenant_tables[schema] = {}
                    tenant_tables[schema][table_name] = count
        
        for schema, tables in sorted(tenant_tables.items()):
            print(f"{schema.replace('_', ' ').title()} Schema:")
            for table, count in sorted(tables.items()):
                print(f"   {table}: {count:,} records")
            print()
        
        total_records = sum(self.stats.tables_populated.values())
        print(f"Total records generated: {total_records:,}")
        print("Data generation completed successfully!")


async def create_connection_pool() -> asyncpg.Pool:
    """Create database connection pool"""
    connection_params = {
        'host': os.getenv('POSTGRES_HOST', 'localhost'),
        'port': int(os.getenv('POSTGRES_PORT', 5433)),
        'user': os.getenv('POSTGRES_USER', 'postgres'),
        'password': os.getenv('POSTGRES_PASSWORD', ''),
        'database': os.getenv('POSTGRES_DB', 'ndis_poc')
    }
    
    try:
        pool = await asyncpg.create_pool(**connection_params, min_size=2, max_size=10)
        print(f"Connected to PostgreSQL at {connection_params['host']}:{connection_params['port']}")
        return pool
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        raise


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Generate synthetic test data for NDIS multi-tenant database',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    
    parser.add_argument('--tenants', type=int, default=2,
                       help='Number of tenants to create')
    parser.add_argument('--participants', type=int, default=25,
                       help='Number of participants per tenant')
    parser.add_argument('--employees', type=int, default=10,
                       help='Number of employees per tenant')
    parser.add_argument('--seed', type=int, 
                       help='Random seed for reproducible data generation')
    parser.add_argument('--dry-run', action='store_true',
                       help='Print what would be generated without inserting data')
    
    args = parser.parse_args()
    
    if args.dry_run:
        print("DRY RUN MODE - No data will be inserted")
        print(f"Would generate:")
        print(f"  - {args.tenants} tenants")
        print(f"  - {args.participants} participants per tenant")
        print(f"  - {args.employees} employees per tenant")
        if args.seed:
            print(f"  - Using seed: {args.seed}")
        return
    
    # Validate arguments
    if args.tenants < 1 or args.tenants > 100:
        print("Number of tenants must be between 1 and 100")
        return
    
    if args.participants < 1 or args.participants > 1000:
        print("Number of participants must be between 1 and 1000")
        return
    
    if args.employees < 1 or args.employees > 500:
        print("Number of employees must be between 1 and 500")
        return
    
    try:
        # Create database connection
        pool = await create_connection_pool()
        
        # Initialize generator
        generator = SyntheticDataGenerator(pool)
        
        # Generate all data
        await generator.generate_all_data(
            num_tenants=args.tenants,
            participants_per_tenant=args.participants,
            employees_per_tenant=args.employees,
            seed=args.seed
        )
        
    except KeyboardInterrupt:
        print("\nGeneration interrupted by user")
    except Exception as e:
        print(f"Error during data generation: {e}")
        raise
    finally:
        if 'pool' in locals():
            await pool.close()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")