# NDIS SaaS Database Schema Documentation

## Shared Tables (public + audit schemas)

### Tables List (Count: 14 tables):

- **Audit schema (1):**
  - activity_log

- **Public schema (13):**
  - tenants
  - users
  - user_tenants
  - roles
  - password_reset_tokens
  - otp_verifications
  - pricing_plans
  - tenant_subscriptions
  - app_settings
  - form_templates
  - system_attributes
  - communication_sessions
  - communication_messages

### Detailed Descriptions:

#### audit.activity_log

- Data Stored: Comprehensive audit trail of all database operations including user actions, resource modifications, old/new values, IP addresses, and user agents

- Relationships: No direct foreign keys but references tenant_id and user_id contextually

- Shared/Tenant: Shared across all tenants

- Business Logic: Provides immutable audit trail for compliance, security monitoring, and change tracking. Protected by triggers to prevent modifications or deletions

#### public.tenants

- Data Stored: Registry of all tenant organizations including name, ABN, contact details, subscription status, and resource limits

- Relationships: Referenced by user_tenants, tenant_subscriptions, communication_sessions

- Shared/Tenant: Shared

- Business Logic: Central registry for multi-tenant management, subscription tracking, and tenant-level settings

#### public.users

- Data Stored: Global user accounts with authentication credentials, profile information, MFA settings, and verification status

- Relationships: Referenced by user_tenants, password_reset_tokens, employees, and participants in tenant schemas

- Shared/Tenant: Shared

- Business Logic: Enables single sign-on across multiple tenants, centralized user management. Serves both employees (system users) and participants (portal users) with name synchronization to tenant tables via triggers

#### public.user_tenants

- Data Stored: Many-to-many associations between users and tenants with role assignments

- Relationships: Foreign keys to users and tenants tables, references roles

- Shared/Tenant: Shared

- Business Logic: Allows users to belong to multiple organizations with different roles in each

#### public.roles

- Data Stored: Role definitions with permissions for different user types (admin, provider, manager, worker, participant, coordinator)

- Relationships: Referenced by user_tenants

- Shared/Tenant: Shared

- Business Logic: Standardized role-based access control across all tenants

#### public.password_reset_tokens

- Data Stored: Temporary tokens for password reset functionality with expiry tracking

- Relationships: Foreign key to users

- Shared/Tenant: Shared

- Business Logic: Secure password recovery mechanism

#### public.otp_verifications

- Data Stored: One-time passwords for various verification purposes (login, reset, verify, MFA)

- Relationships: Links to user identifiers (email/phone)

- Shared/Tenant: Shared

- Business Logic: Multi-factor authentication and identity verification

#### public.pricing_plans

- Data Stored: SaaS subscription plan definitions with pricing, limits, and features

- Relationships: Referenced by tenant_subscriptions

- Shared/Tenant: Shared

- Business Logic: Flexible pricing model management for different subscription tiers

#### public.tenant_subscriptions

- Data Stored: Active subscriptions linking tenants to pricing plans with billing details

- Relationships: Foreign keys to tenants and pricing_plans

- Shared/Tenant: Shared

- Business Logic: Subscription lifecycle management, trial periods, billing cycles

#### public.app_settings

- Data Stored: Global application configuration as key-value pairs in JSONB format

- Relationships: None

- Shared/Tenant: Shared

- Business Logic: Centralized configuration management for system-wide settings

#### public.form_templates

- Data Stored: Reusable form schemas for various data collection purposes

- Relationships: References users (created_by)

- Shared/Tenant: Shared

- Business Logic: Standardized data collection forms across tenants

#### public.system_attributes

- Data Stored: Standardized dropdown values and system-wide reference data

- Relationships: None (referenced logically by tenant tables)

- Shared/Tenant: Shared

- Business Logic: Maintains consistency in data entry options across all tenants

#### public.communication_sessions

- Data Stored: Real-time communication session metadata (chat, video, audio, screen share)

- Relationships: References tenants, contains user arrays

- Shared/Tenant: Shared

- Business Logic: Tracks communication sessions between users across tenants

#### public.communication_messages

- Data Stored: Individual messages within communication sessions

- Relationships: Foreign keys to communication_sessions and users

- Shared/Tenant: Shared

- Business Logic: Message history and file sharing within communication sessions

## Tenant-Specific Tables

### Tables List (Count: 37 tables):

1. participants
2. referrals
3. quotations
4. employees
5. candidates
6. training_programs
7. training_sessions
8. training_attendance
9. worklogs
10. tickets
11. documents
12. document_versions
13. rosters
14. care_plans
15. risk_assessments
16. funding
17. case_notes
18. medications
19. medication_administration
20. goals
21. participant_preferences
22. participant_disabilities
23. vaccinations
24. participant_relationships
25. incidents
26. complaints
27. feedback
28. homes
29. rooms
30. home_maintenance
31. vehicles
32. vehicle_maintenance
33. vehicle_usage
34. invoices
35. invoice_payments
36. regions
37. region_assignments

### Detailed Descriptions:

#### Core Participant Management

##### participants

- Data Stored: NDIS participant profiles including personal details, disability information, emergency contacts, preferences, and optional portal access through user accounts

- Relationships: Central table referenced by most other tenant tables (rosters, care_plans, funding, etc.); optionally links to public.users for participant portal access

- Business Logic: Core participant registry for service delivery. Participants with active, inactive, or archived status have user accounts enabling them to access their care plans, rosters, medications, invoices, and communicate with their support team through the participant portal

##### referrals

- Data Stored: Prospective participant referrals with source tracking and conversion status

- Relationships: Can be converted to participants (converted_participant_id), linked to quotations

- Business Logic: Lead management and intake process

##### quotations

- Data Stored: Service quotations for participants or referrals with pricing details

- Relationships: Links to participants and referrals

- Business Logic: Pre-service cost estimates and approval workflow

#### Human Resources

##### employees

- Data Stored: Employee records including full names (for performance), employment details, pay rates, qualifications, bank details

- Relationships: Links to public.users, referenced by rosters, training, worklogs

- Business Logic: HR management for service workers. Includes denormalized full_name field for query performance, automatically synchronized with public.users names via database triggers

##### candidates

- Data Stored: Job applicant tracking through recruitment pipeline

- Relationships: Can be converted to employees

- Business Logic: Recruitment and hiring workflow management

##### training_programs

- Data Stored: Training course definitions with certification requirements

- Relationships: Referenced by training_sessions

- Business Logic: Compliance training management

##### training_sessions

- Data Stored: Scheduled training instances with venue and trainer details

- Relationships: Links to training_programs

- Business Logic: Training event scheduling

##### training_attendance

- Data Stored: Employee attendance and certification records for training

- Relationships: Links employees to training_sessions

- Business Logic: Training compliance tracking

##### worklogs

- Data Stored: Daily work records with time tracking and location verification

- Relationships: Links to employees and rosters

- Business Logic: Timesheet management and payroll support

##### tickets

- Data Stored: Internal issue tracking and task management

- Relationships: Can link to various entities, assigned to users

- Business Logic: Help desk and task management

#### Document Management

##### documents

- Data Stored: File metadata for various entity types with expiry and approval tracking

- Relationships: Polymorphic - can attach to participants, employees, homes, vehicles

- Business Logic: Compliance document management

##### document_versions

- Data Stored: Version history for documents

- Relationships: Links to documents

- Business Logic: Document version control

#### Service Delivery

##### rosters

- Data Stored: Scheduled and delivered services with staff assignments

- Relationships: Links participants to employees, referenced by case_notes, worklogs

- Business Logic: Service scheduling and delivery tracking

##### care_plans

- Data Stored: Participant care objectives, strategies, and outcomes

- Relationships: Links to participants, referenced by goals

- Business Logic: Person-centered planning documentation

##### risk_assessments

- Data Stored: Identified risks and mitigation strategies for participants

- Relationships: Links to participants

- Business Logic: WHS and participant safety management

##### funding

- Data Stored: NDIS plan budgets and spending tracking

- Relationships: Links to participants

- Business Logic: Budget management and utilization tracking

##### case_notes

- Data Stored: Daily observations and progress notes

- Relationships: Links to participants and optionally rosters

- Business Logic: Service delivery documentation

##### medications

- Data Stored: Participant medication prescriptions and schedules

- Relationships: Links to participants

- Business Logic: Medication management

##### medication_administration

- Data Stored: Medication administration records

- Relationships: Links to medications and participants

- Business Logic: Medication compliance tracking

##### goals

- Data Stored: SMART goals with progress tracking

- Relationships: Links to participants and care_plans

- Business Logic: Outcome measurement

#### Participant Details

##### participant_preferences

- Data Stored: Likes, dislikes, allergies, dietary requirements

- Relationships: Links to participants

- Business Logic: Person-centered care delivery

##### participant_disabilities

- Data Stored: Detailed disability diagnoses and support needs

- Relationships: Links to participants

- Business Logic: Support needs assessment

##### vaccinations

- Data Stored: Vaccination records for participants and employees

- Relationships: Links to either participants or employees

- Business Logic: Health compliance tracking

##### participant_relationships

- Data Stored: Family members, guardians, and decision makers

- Relationships: Links between participants and their support network

- Business Logic: Contact and consent management

#### Quality and Safety

##### incidents

- Data Stored: Incident reports with investigation and follow-up tracking

- Relationships: Can link to participants, employees, vehicles

- Business Logic: WHS and reportable incident management

##### complaints

- Data Stored: Formal complaints with resolution tracking

- Relationships: Can link to participants

- Business Logic: Quality improvement and compliance

##### feedback

- Data Stored: General feedback and satisfaction ratings

- Relationships: Can link to participants or employees

- Business Logic: Continuous improvement

#### Property Management

##### homes

- Data Stored: SIL/SDA property details with accessibility features

- Relationships: Referenced by rooms

- Business Logic: Accommodation service management

##### rooms

- Data Stored: Individual room allocations within properties

- Relationships: Links to homes and participants

- Business Logic: Room allocation and occupancy tracking

##### home_maintenance

- Data Stored: Property maintenance requests and history

- Relationships: Links to homes and optionally rooms

- Business Logic: Property maintenance management

#### Fleet Management

##### vehicles

- Data Stored: Vehicle fleet details with registration and insurance tracking

- Relationships: Can be assigned to employees

- Business Logic: Fleet asset management

##### vehicle_maintenance

- Data Stored: Service history and maintenance records

- Relationships: Links to vehicles

- Business Logic: Fleet maintenance compliance

##### vehicle_usage

- Data Stored: Trip logs with odometer readings

- Relationships: Links vehicles, drivers, participants, and rosters

- Business Logic: Vehicle utilization and mileage tracking

#### Financial Management

##### invoices

- Data Stored: Service invoices with line items and payment tracking

- Relationships: Links to participants

- Business Logic: Billing and accounts receivable

##### invoice_payments

- Data Stored: Payment records against invoices

- Relationships: Links to invoices

- Business Logic: Payment reconciliation

#### Organizational Structure

##### regions

- Data Stored: Hierarchical geographical or organizational regions

- Relationships: Self-referential for parent regions

- Business Logic: Service area management

##### region_assignments

- Data Stored: Assignment of entities to regions

- Relationships: Links regions to participants, employees, or homes

- Business Logic: Geographic service allocation

The schema implements a comprehensive NDIS service provider management system with strong separation between shared platform functionality and tenant-specific operational data, enabling scalable multi-tenancy while maintaining data isolation and compliance requirements.

● Complete Schema Component Analysis

  AUDIT TRIGGERS

  1. Main Audit Trigger Function (Lines 48-115)

  CREATE OR REPLACE FUNCTION audit.audit_trigger_function()
  - What it does: Automatically logs all INSERT/UPDATE/DELETE operations to audit.activity_log
  - Why needed: Compliance, security, and accountability tracking
  - Use case: When a service worker updates a participant's care plan, it automatically logs who made the change,
  when, and what changed

  2. Audit Protection Trigger (Lines 117-130)

  CREATE TRIGGER audit_no_update ON audit.activity_log
  BEFORE UPDATE OR DELETE OR TRUNCATE
  - What it does: Prevents modification/deletion of audit logs
  - Why needed: Ensures audit trail integrity and compliance
  - Use case: Even system admins cannot delete audit records, ensuring regulatory compliance

  3. Applied Audit Triggers (Lines 1520-1538)

  Applied to tables: participants, referrals, employees, rosters, care_plans, risk_assessments, funding, case_notes,       
  medications, goals, incidents, complaints, homes, vehicles, invoices
  - What they do: Each table gets automatic audit logging
  - Why needed: Track all changes to critical business data
  - Use case: If a participant's medication is changed, it logs the old dosage, new dosage, who changed it, and when       

  ---
  ROW-LEVEL SECURITY (RLS) POLICIES

  1. users_own_profile (Lines 363-368)

  CREATE POLICY users_own_profile ON public.users
  - What it does: Users can only see their own profile or profiles in their tenant
  - Why needed: Privacy protection and tenant isolation
  - Use case: A service worker can view their own profile and other users in their organization, but not users from other NDIS providers

  2. user_tenants_tenant_isolation (Lines 370-372)

  CREATE POLICY user_tenants_tenant_isolation ON public.user_tenants
  - What it does: Users only see tenant associations for their current tenant
  - Why needed: Prevents cross-tenant data leakage
  - Use case: Staff from "Sunshine Care Services" cannot see which users work for "Harbor Support Group"

  3. password_reset_own_tokens (Lines 374-376)

  CREATE POLICY password_reset_own_tokens ON public.password_reset_tokens
  - What it does: Users can only access their own password reset tokens
  - Why needed: Security - prevents token hijacking
  - Use case: A user requesting password reset can only see/use their own reset token

  4. otp_own_verifications (Lines 378-384)

  CREATE POLICY otp_own_verifications ON public.otp_verifications
  - What it does: Users can only see OTP codes sent to their email/phone
  - Why needed: Prevents OTP interception attacks
  - Use case: During 2FA login, users can only access OTPs sent to their registered contact methods

  5. communication_sessions_tenant (Lines 386-388)

  CREATE POLICY communication_sessions_tenant ON public.communication_sessions
  - What it does: Users only see communication sessions for their tenant
  - Why needed: Tenant isolation for messaging/video calls
  - Use case: Staff can only see internal team communications, not communications from other organizations

  6. communication_messages_participant (Lines 390-397)

  CREATE POLICY communication_messages_participant ON public.communication_messages
  - What it does: Users can only see messages from sessions they participate in
  - Why needed: Message privacy and security
  - Use case: Care coordinators can only see messages in chat sessions they're part of

  ---
  SYSTEM FUNCTIONS

  1. set_tenant_context() (Lines 325-333)

  CREATE OR REPLACE FUNCTION public.set_tenant_context(p_tenant_id TEXT)
  - What it does: Sets the current tenant context for the session
  - Why needed: Enables tenant-specific data filtering
  - Use case: When a user logs in to "Sunshine Care", all subsequent queries only return that tenant's data

  2. get_current_tenant() (Lines 335-341)

  CREATE OR REPLACE FUNCTION public.get_current_tenant()
  - What it does: Returns the currently set tenant ID
  - Why needed: Used by RLS policies to filter data
  - Use case: RLS policies call this to ensure queries only return current tenant's participants

  3. get_current_user_id() (Lines 343-349)

  CREATE OR REPLACE FUNCTION public.get_current_user_id()
  - What it does: Returns the currently set user ID
  - Why needed: Used by audit triggers and RLS policies
  - Use case: When updating a care plan, audit logs capture which specific user made the change

  4. create_tenant() (Lines 403-1541)

  CREATE OR REPLACE FUNCTION public.create_tenant(p_tenant_id TEXT, p_tenant_name TEXT, p_seq_start INT)
  - What it does: Creates complete tenant schema with all tables, constraints, and indexes
  - Why needed: Automates tenant onboarding process
  - Use case: When "Harbor Support Group" signs up, this creates their entire database structure with tenant-specific sequences

  5. get_tenant_stats() (Lines 1603-1627)

  CREATE OR REPLACE FUNCTION public.get_tenant_stats(p_tenant_id TEXT)
  - What it does: Returns aggregated statistics for a specific tenant
  - Why needed: Dashboard and reporting functionality
  - Use case: Management dashboard shows: 45 active participants, 12 employees, 23 scheduled rosters, 8 pending
  invoices

  6. archive_tenant_data() (Lines 1629-1654)

  CREATE OR REPLACE FUNCTION public.archive_tenant_data(p_tenant_id TEXT, p_before_date DATE)
  - What it does: Archives old rosters and inactive participants
  - Why needed: Data lifecycle management and performance
  - Use case: Monthly cleanup archives participants with no services in the last 6 months

  7. sync_employee_names() (Lines 1663-1678)

  CREATE OR REPLACE FUNCTION public.sync_employee_names()
  - What it does: Automatically synchronizes full_name fields in employees and participants tables when user names change
  - Why needed: Maintains data consistency between normalized and denormalized name data
  - Use case: When a user updates their first/last name in their profile, it automatically updates their full_name in both employee and participant records, ensuring consistent display across the application

  NAME SYNCHRONIZATION TRIGGER

  8. sync_names_trigger (Lines 1681-1687)

  CREATE TRIGGER sync_names_trigger ON public.users
  AFTER UPDATE OF first_name, last_name
  - What it does: Triggers name synchronization only when first_name or last_name actually changes
  - Why needed: Provides real-time consistency between user profiles and business records
  - Use case: When "John Smith" changes his name to "John Johnson" in his user profile, the trigger immediately updates his full_name in the employees table from "John Smith" to "John Johnson"

  ---
  
Real-World Application Example

  Scenario: Sarah (Service Coordinator at Sunshine Care) logs into the system to update participant John's medication schedule, and John later logs into the participant portal to view his updated medication information.

  Sarah's Workflow:
  1. Tenant Context: set_tenant_context('sunshine_care') is called
  2. RLS Filtering: Queries automatically filter to only Sunshine Care's data
  3. Data Access: Sarah can only see participants assigned to her organization
  4. Name Display: Sarah sees John's name immediately from employees.full_name (no JOIN required)
  5. Audit Logging: When she updates the medication, the audit trigger records:
    - Who: Sarah's user ID
    - What: Medication change
    - When: Timestamp
    - Old/New values: Previous vs new dosage
  6. Security: Sarah cannot see Harbor Support Group's participants due to RLS policies

  John's Portal Experience:
  1. Portal Access: John logs in using his user account linked to his participant record
  2. Personalized View: John can view his care plans, medication schedules, upcoming rosters
  3. Real-time Updates: John immediately sees the medication changes Sarah made
  4. Communication: John can message his support team about medication concerns
  5. Name Consistency: If John updates his name in the portal, the sync_names_trigger automatically updates his full_name in the participants table

  System Benefits:
  7. Statistics: Dashboard shows Sunshine Care's stats using get_tenant_stats()
  8. Performance: Denormalized names provide fast query performance for lists and reports
  9. Consistency: Name synchronization ensures data integrity across tables

  This multi-layered approach ensures data security, regulatory compliance, operational transparency, and person-centered care through participant portal access in the NDIS management system