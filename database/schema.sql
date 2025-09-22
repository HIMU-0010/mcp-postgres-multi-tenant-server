-- NDIS SaaS Multi-Tenant Database Schema - Unified Version
-- Single Database, Separate Schema Architecture with Conversation Support
-- Version 2.1 - Complete Implementation with Conversation History

-- ============================================
-- EXTENSIONS
-- ============================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ============================================
-- CUSTOM TYPES
-- ============================================
CREATE TYPE employment_status AS ENUM ('active', 'inactive', 'terminated', 'on_leave');
CREATE TYPE document_status AS ENUM ('pending', 'approved', 'expired', 'rejected');
CREATE TYPE participant_status AS ENUM ('prospective', 'active', 'inactive', 'archived');
CREATE TYPE roster_status AS ENUM ('scheduled', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show');
CREATE TYPE incident_severity AS ENUM ('minor', 'moderate', 'severe', 'critical');
CREATE TYPE ticket_status AS ENUM ('open', 'assigned', 'in_progress', 'resolved', 'closed');
CREATE TYPE training_status AS ENUM ('scheduled', 'in_progress', 'completed', 'cancelled');
CREATE TYPE application_status AS ENUM ('applied', 'screening', 'interview', 'assessment', 'reference_check', 'offer', 'hired', 'rejected');

-- ============================================
-- AUDIT SCHEMA
-- ============================================
CREATE SCHEMA IF NOT EXISTS audit;

-- Comprehensive audit log table
CREATE TABLE IF NOT EXISTS audit.activity_log (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT,
    resource_id TEXT,
    old_values JSONB,
    new_values JSONB,
    details JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create audit function
-- Create improved audit function
CREATE OR REPLACE FUNCTION audit.audit_trigger_function()
RETURNS TRIGGER AS $$
DECLARE
    pk_column TEXT;
    pk_value TEXT;
BEGIN
    -- Dynamically get the primary key column name for this table
    SELECT a.attname INTO pk_column
    FROM pg_index i
    JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
    WHERE i.indrelid = TG_RELID AND i.indisprimary;
    
    IF TG_OP = 'INSERT' THEN
        -- Get primary key value from NEW record
        EXECUTE format('SELECT ($1).%I::text', pk_column) INTO pk_value USING NEW;
        
        INSERT INTO audit.activity_log (
            tenant_id, user_id, action, resource_type, resource_id, 
            new_values, created_at
        ) VALUES (
            current_setting('app.current_tenant', true),
            current_setting('app.current_user_id', true),
            TG_OP,
            TG_TABLE_NAME,
            pk_value,
            to_jsonb(NEW),
            NOW()
        );
        RETURN NEW;
    ELSIF TG_OP = 'UPDATE' THEN
        -- Get primary key value from NEW record
        EXECUTE format('SELECT ($1).%I::text', pk_column) INTO pk_value USING NEW;
        
        INSERT INTO audit.activity_log (
            tenant_id, user_id, action, resource_type, resource_id,
            old_values, new_values, created_at
        ) VALUES (
            current_setting('app.current_tenant', true),
            current_setting('app.current_user_id', true),
            TG_OP,
            TG_TABLE_NAME,
            pk_value,
            to_jsonb(OLD),
            to_jsonb(NEW),
            NOW()
        );
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        -- Get primary key value from OLD record
        EXECUTE format('SELECT ($1).%I::text', pk_column) INTO pk_value USING OLD;
        
        INSERT INTO audit.activity_log (
            tenant_id, user_id, action, resource_type, resource_id,
            old_values, created_at
        ) VALUES (
            current_setting('app.current_tenant', true),
            current_setting('app.current_user_id', true),
            TG_OP,
            TG_TABLE_NAME,
            pk_value,
            to_jsonb(OLD),
            NOW()
        );
        RETURN OLD;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Audit log protection
CREATE OR REPLACE FUNCTION audit.audit_block_mods()
RETURNS trigger 
LANGUAGE plpgsql 
AS $$
BEGIN
    RAISE EXCEPTION 'Audit log is append-only';
END;
$$;

DROP TRIGGER IF EXISTS audit_no_update ON audit.activity_log;
CREATE TRIGGER audit_no_update
BEFORE UPDATE OR DELETE OR TRUNCATE ON audit.activity_log
FOR EACH STATEMENT EXECUTE FUNCTION audit.audit_block_mods();

-- Indexes for audit log
CREATE INDEX IF NOT EXISTS idx_audit_log_tenant_user ON audit.activity_log(tenant_id, user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_resource ON audit.activity_log(tenant_id, resource_type, resource_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_created ON audit.activity_log(created_at DESC);

-- ============================================
-- PUBLIC SCHEMA - Shared Tables
-- ============================================

-- Global tenants registry
CREATE TABLE IF NOT EXISTS public.tenants (
    tenant_id TEXT PRIMARY KEY,
    tenant_name TEXT NOT NULL,
    abn TEXT UNIQUE,
    primary_contact_name TEXT,
    contact_phone TEXT,
    contact_email CITEXT,
    address TEXT,
    state TEXT,
    postcode TEXT,
    settings JSONB DEFAULT '{}'::jsonb,
    subscription_status TEXT DEFAULT 'trial',
    max_participants INT DEFAULT 50,
    max_users INT DEFAULT 10,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    active BOOLEAN DEFAULT true
);

-- Users (shared user pool)
CREATE TABLE IF NOT EXISTS public.users (
    user_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email CITEXT UNIQUE NOT NULL,
    phone TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    profile_photo TEXT,
    is_active BOOLEAN DEFAULT true,
    email_verified_at TIMESTAMPTZ,
    phone_verified_at TIMESTAMPTZ,
    last_login_at TIMESTAMPTZ,
    mfa_enabled BOOLEAN DEFAULT false,
    mfa_secret TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- User-Tenant associations
CREATE TABLE IF NOT EXISTS public.user_tenants (
    user_id UUID REFERENCES public.users(user_id) ON DELETE CASCADE,
    tenant_id TEXT REFERENCES public.tenants(tenant_id) ON DELETE CASCADE,
    role_id INT NOT NULL,
    is_primary BOOLEAN DEFAULT false,
    joined_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (user_id, tenant_id)
);

-- Global roles definition
CREATE TABLE IF NOT EXISTS public.roles (
    role_id SERIAL PRIMARY KEY,
    role_name TEXT NOT NULL UNIQUE,
    role_type TEXT CHECK (role_type IN ('admin','provider','manager','worker','participant','coordinator')),
    permissions JSONB DEFAULT '[]'::jsonb,
    description TEXT
);

-- Password reset tokens
CREATE TABLE IF NOT EXISTS public.password_reset_tokens (
    token UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES public.users(user_id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- OTP verifications
CREATE TABLE IF NOT EXISTS public.otp_verifications (
    id SERIAL PRIMARY KEY,
    identifier TEXT NOT NULL,
    otp_code TEXT NOT NULL,
    purpose TEXT CHECK (purpose IN ('login','reset','verify','mfa')),
    expires_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ,
    attempts INT DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- SaaS Pricing Plans
CREATE TABLE IF NOT EXISTS public.pricing_plans (
    plan_id SERIAL PRIMARY KEY,
    plan_name TEXT NOT NULL,
    plan_type TEXT CHECK (plan_type IN ('participant_based','feature_based','hybrid')),
    base_price NUMERIC(10,2),
    participant_limit INT,
    user_limit INT,
    features JSONB DEFAULT '{}'::jsonb,
    billing_cycle TEXT CHECK (billing_cycle IN ('monthly','annual','custom')),
    stripe_price_id TEXT,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Tenant Subscriptions
CREATE TABLE IF NOT EXISTS public.tenant_subscriptions (
    subscription_id SERIAL PRIMARY KEY,
    tenant_id TEXT REFERENCES public.tenants(tenant_id) ON DELETE CASCADE,
    plan_id INT REFERENCES public.pricing_plans(plan_id),
    status TEXT CHECK (status IN ('trial','active','suspended','cancelled','expired')),
    stripe_subscription_id TEXT,
    start_date DATE NOT NULL,
    end_date DATE,
    trial_end_date DATE,
    next_billing_date DATE,
    cancelled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Global application settings
CREATE TABLE IF NOT EXISTS public.app_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value JSONB,
    description TEXT,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Form templates (admin-managed)
CREATE TABLE IF NOT EXISTS public.form_templates (
    template_id SERIAL PRIMARY KEY,
    template_name TEXT NOT NULL,
    category TEXT NOT NULL,
    sub_category TEXT,
    form_schema JSONB NOT NULL,
    version INT DEFAULT 1,
    is_active BOOLEAN DEFAULT true,
    created_by UUID REFERENCES public.users(user_id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- System-wide attributes management
CREATE TABLE IF NOT EXISTS public.system_attributes (
    attribute_id SERIAL PRIMARY KEY,
    attribute_type TEXT NOT NULL,
    attribute_value TEXT NOT NULL,
    attribute_code TEXT,
    display_order INT DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(attribute_type, attribute_value)
);

-- Communication sessions
CREATE TABLE IF NOT EXISTS public.communication_sessions (
    session_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id TEXT REFERENCES public.tenants(tenant_id),
    session_type TEXT CHECK (session_type IN ('chat','video','audio','screen_share')),
    participants UUID[],
    started_at TIMESTAMPTZ DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    recording_url TEXT,
    metadata JSONB
);

-- Communication messages
CREATE TABLE IF NOT EXISTS public.communication_messages (
    message_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID REFERENCES public.communication_sessions(session_id),
    sender_id UUID REFERENCES public.users(user_id),
    message_type TEXT CHECK (message_type IN ('text','file','image','system')),
    content TEXT,
    file_url TEXT,
    is_edited BOOLEAN DEFAULT false,
    is_deleted BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    edited_at TIMESTAMPTZ
);

-- Add indexes for public tables
CREATE INDEX IF NOT EXISTS idx_users_email ON public.users(email);
CREATE INDEX IF NOT EXISTS idx_users_phone ON public.users(phone);
CREATE INDEX IF NOT EXISTS idx_user_tenants_user ON public.user_tenants(user_id);
CREATE INDEX IF NOT EXISTS idx_user_tenants_tenant ON public.user_tenants(tenant_id);
CREATE INDEX IF NOT EXISTS idx_otp_verifications_identifier ON public.otp_verifications(identifier, purpose, expires_at);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user ON public.password_reset_tokens(user_id, expires_at);
CREATE INDEX IF NOT EXISTS idx_tenant_subscriptions_tenant ON public.tenant_subscriptions(tenant_id, status);
CREATE INDEX IF NOT EXISTS idx_system_attributes_type ON public.system_attributes(attribute_type, is_active);
CREATE INDEX IF NOT EXISTS idx_communication_messages_session ON public.communication_messages(session_id, created_at);

-- ============================================
-- RLS Helper Functions
-- ============================================

CREATE OR REPLACE FUNCTION public.set_tenant_context(p_tenant_id TEXT)
RETURNS void 
LANGUAGE plpgsql 
SECURITY DEFINER
AS $$
BEGIN
    PERFORM set_config('app.current_tenant', p_tenant_id, true);
END;
$$;

CREATE OR REPLACE FUNCTION public.get_current_tenant()
RETURNS TEXT
LANGUAGE sql
STABLE
AS $$
    SELECT current_setting('app.current_tenant', true);
$$;

CREATE OR REPLACE FUNCTION public.get_current_user_id()
RETURNS UUID
LANGUAGE sql
STABLE
AS $$
    SELECT current_setting('app.current_user_id', true)::UUID;
$$;

-- ============================================
-- Enable RLS on Public Tables
-- ============================================

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.password_reset_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.otp_verifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.communication_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.communication_messages ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY users_own_profile ON public.users
    FOR ALL
    USING (user_id = get_current_user_id()::UUID OR 
           EXISTS (SELECT 1 FROM public.user_tenants ut 
                   WHERE ut.user_id = users.user_id 
                   AND ut.tenant_id = get_current_tenant()));

CREATE POLICY user_tenants_tenant_isolation ON public.user_tenants
    FOR ALL
    USING (tenant_id = get_current_tenant());

CREATE POLICY password_reset_own_tokens ON public.password_reset_tokens
    FOR ALL
    USING (user_id = get_current_user_id()::UUID);

CREATE POLICY otp_own_verifications ON public.otp_verifications
    FOR ALL
    USING (identifier IN (
        SELECT email FROM public.users WHERE user_id = get_current_user_id()::UUID
        UNION
        SELECT phone FROM public.users WHERE user_id = get_current_user_id()::UUID
    ));

CREATE POLICY communication_sessions_tenant ON public.communication_sessions
    FOR ALL
    USING (tenant_id = get_current_tenant());

CREATE POLICY communication_messages_participant ON public.communication_messages
    FOR ALL
    USING (EXISTS (
        SELECT 1 FROM public.communication_sessions cs
        WHERE cs.session_id = communication_messages.session_id
        AND (cs.tenant_id = get_current_tenant() OR 
             get_current_user_id()::UUID = ANY(cs.participants))
    ));

-- ============================================
-- UNIFIED TENANT SCHEMA CREATION FUNCTION
-- ============================================

CREATE OR REPLACE FUNCTION public.create_tenant(p_tenant_id TEXT, p_tenant_name TEXT, p_seq_start INT)
RETURNS void 
LANGUAGE plpgsql
AS $$
DECLARE
    schema_name TEXT := p_tenant_id;
BEGIN
    -- Ensure tenant entry exists
    INSERT INTO public.tenants(tenant_id, tenant_name)
    VALUES (p_tenant_id, p_tenant_name)
    ON CONFLICT (tenant_id) DO NOTHING;

    -- Create schema
    EXECUTE format('CREATE SCHEMA IF NOT EXISTS %I', schema_name);

    -- Create all sequences
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.participant_seq START %s', schema_name, p_seq_start);
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.incident_seq', schema_name);
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.complaint_seq', schema_name);
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.ticket_seq', schema_name);
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.invoice_seq', schema_name);
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.referral_seq', schema_name);
    EXECUTE format('CREATE SEQUENCE IF NOT EXISTS %I.quotation_seq', schema_name);

    -- ============================================
    -- CONVERSATION MANAGEMENT TABLES
    -- ============================================
    
    -- Conversation sessions table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.conversation_sessions (
            session_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            user_id UUID REFERENCES public.users(user_id),
            session_name TEXT,
            session_type TEXT DEFAULT ''chat'' CHECK (session_type IN (''chat'', ''support'', ''emergency'', ''consultation'')),
            started_at TIMESTAMPTZ DEFAULT NOW(),
            last_active_at TIMESTAMPTZ DEFAULT NOW(),
            ended_at TIMESTAMPTZ,
            total_messages INT DEFAULT 0,
            is_active BOOLEAN DEFAULT true,
            is_archived BOOLEAN DEFAULT false,
            session_summary TEXT,
            session_tags TEXT[],
            priority TEXT DEFAULT ''normal'' CHECK (priority IN (''low'', ''normal'', ''high'', ''urgent'')),
            user_satisfaction_rating NUMERIC(3,2),
            session_quality_score NUMERIC(3,2),
            metadata JSONB DEFAULT ''{}'',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Conversation messages table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.conversation_messages (
            message_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            session_id UUID NOT NULL,
            message_type TEXT NOT NULL CHECK (message_type IN (''user'', ''assistant'', ''system'', ''error'', ''info'', ''debug'')),
            content TEXT NOT NULL,
            timestamp TIMESTAMPTZ DEFAULT NOW(),
            
            -- Message classification and processing
            intent_detected TEXT,
            confidence_score NUMERIC(3,2),
            language_code TEXT DEFAULT ''en'',
            sentiment_score NUMERIC(3,2),
            
            -- Agentic processing data
            sql_generated TEXT,
            tools_used JSONB DEFAULT ''[]''::jsonb,
            agent_reasoning JSONB DEFAULT ''[]''::jsonb,
            data_retrieved JSONB DEFAULT ''[]''::jsonb,
            processing_time_ms INT DEFAULT 0,
            
            -- Context and metadata
            context_data JSONB DEFAULT ''{}'',
            user_context JSONB DEFAULT ''{}'',
            system_context JSONB DEFAULT ''{}'',
            
            -- Message properties
            is_edited BOOLEAN DEFAULT false,
            is_deleted BOOLEAN DEFAULT false,
            is_flagged BOOLEAN DEFAULT false,
            flag_reason TEXT,
            edited_at TIMESTAMPTZ,
            deleted_at TIMESTAMPTZ,
            parent_message_id UUID,
            
            -- Response quality metrics
            response_rating INT CHECK (response_rating >= 1 AND response_rating <= 5),
            response_feedback TEXT,
            helpful_vote INT DEFAULT 0,
            
            -- Technical metadata
            client_info JSONB DEFAULT ''{}'',
            error_details JSONB DEFAULT ''{}'',
            metadata JSONB DEFAULT ''{}'',
            
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Message attachments table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.message_attachments (
            attachment_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            message_id UUID NOT NULL,
            file_name TEXT NOT NULL,
            file_type TEXT NOT NULL,
            file_size BIGINT NOT NULL,
            file_path TEXT NOT NULL,
            mime_type TEXT,
            is_image BOOLEAN DEFAULT false,
            is_document BOOLEAN DEFAULT false,
            is_audio BOOLEAN DEFAULT false,
            is_video BOOLEAN DEFAULT false,
            thumbnail_path TEXT,
            alt_text TEXT,
            processing_status TEXT DEFAULT ''uploaded'' CHECK (processing_status IN (''uploaded'', ''processing'', ''processed'', ''error'')),
            virus_scan_status TEXT DEFAULT ''pending'' CHECK (virus_scan_status IN (''pending'', ''clean'', ''infected'', ''error'')),
            metadata JSONB DEFAULT ''{}'',
            uploaded_at TIMESTAMPTZ DEFAULT NOW(),
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Conversation participants table (for multi-user conversations)
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.conversation_participants (
            participant_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            session_id UUID NOT NULL,
            user_id UUID REFERENCES public.users(user_id),
            participant_type TEXT DEFAULT ''user'' CHECK (participant_type IN (''user'', ''admin'', ''system'', ''bot'', ''guest'')),
            role TEXT DEFAULT ''participant'' CHECK (role IN (''participant'', ''moderator'', ''observer'', ''support'', ''owner'')),
            display_name TEXT,
            joined_at TIMESTAMPTZ DEFAULT NOW(),
            left_at TIMESTAMPTZ,
            is_active BOOLEAN DEFAULT true,
            last_seen_at TIMESTAMPTZ DEFAULT NOW(),
            messages_count INT DEFAULT 0,
            permissions JSONB DEFAULT ''{}'',
            notification_settings JSONB DEFAULT ''{}'',
            metadata JSONB DEFAULT ''{}'',
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Conversation analytics table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.conversation_analytics (
            analytics_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
            session_id UUID NOT NULL,
            date DATE DEFAULT CURRENT_DATE,
            hour_of_day INT DEFAULT EXTRACT(HOUR FROM NOW()),
            total_messages INT DEFAULT 0,
            user_messages INT DEFAULT 0,
            assistant_messages INT DEFAULT 0,
            system_messages INT DEFAULT 0,
            avg_response_time_ms NUMERIC(10,2) DEFAULT 0,
            total_response_time_ms BIGINT DEFAULT 0,
            total_session_duration INTERVAL,
            intents_detected JSONB DEFAULT ''[]''::jsonb,
            tools_usage JSONB DEFAULT ''{}'',
            data_queries_count INT DEFAULT 0,
            errors_count INT DEFAULT 0,
            flagged_messages_count INT DEFAULT 0,
            user_satisfaction_rating NUMERIC(3,2),
            session_quality_score NUMERIC(3,2),
            helpful_votes INT DEFAULT 0,
            unhelpful_votes INT DEFAULT 0,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE(session_id, date, hour_of_day)
        )', schema_name);

    -- ============================================
    -- PARTICIPANTS AND CORE TABLES
    -- ============================================
    
    -- Participants table with enhanced fields
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.participants (
            participant_id TEXT PRIMARY KEY
                DEFAULT (''P'' || LPAD(nextval(''%I.participant_seq'')::text, 6, ''0'')),
            user_id UUID REFERENCES public.users(user_id),
            full_name TEXT NOT NULL,
            date_of_birth DATE,
            ndis_number TEXT UNIQUE,
            participant_status participant_status DEFAULT ''active'',
            primary_disability TEXT,
            disability_type TEXT,
            support_level TEXT,
            contact_phone TEXT,
            contact_email CITEXT,
            address TEXT,
            state TEXT,
            postcode TEXT,
            emergency_contact_name TEXT,
            emergency_contact_phone TEXT,
            emergency_contact_relationship TEXT,
            medicare_number TEXT,
            pension_number TEXT,
            preferred_language TEXT,
            cultural_requirements TEXT,
            communication_preferences JSONB,
            metadata JSONB DEFAULT ''{}'',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- Referrals and leads management
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.referrals (
            referral_id TEXT PRIMARY KEY
                DEFAULT (''REF'' || to_char(NOW(), ''YYYYMMDD'') || LPAD(nextval(''%I.referral_seq'')::text, 4, ''0'')),
            referral_date DATE NOT NULL,
            referral_source TEXT,
            referrer_name TEXT,
            referrer_organization TEXT,
            referrer_phone TEXT,
            referrer_email CITEXT,
            participant_name TEXT NOT NULL,
            participant_phone TEXT,
            participant_email CITEXT,
            date_of_birth DATE,
            ndis_number TEXT,
            primary_disability TEXT,
            support_requirements TEXT,
            urgency TEXT CHECK (urgency IN (''low'', ''medium'', ''high'', ''urgent'')),
            status TEXT CHECK (status IN (''new'', ''contacted'', ''assessing'', ''accepted'', ''rejected'', ''waitlist'')),
            assigned_to UUID,
            notes TEXT,
            converted_participant_id TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- Quotations
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.quotations (
            quotation_id TEXT PRIMARY KEY
                DEFAULT (''Q'' || to_char(NOW(), ''YYYYMMDD'') || LPAD(nextval(''%I.quotation_seq'')::text, 4, ''0'')),
            participant_id TEXT,
            referral_id TEXT,
            quotation_date DATE NOT NULL,
            valid_until DATE,
            services JSONB NOT NULL,
            total_amount NUMERIC(12,2),
            discount_amount NUMERIC(12,2) DEFAULT 0,
            final_amount NUMERIC(12,2),
            status TEXT CHECK (status IN (''draft'', ''sent'', ''accepted'', ''rejected'', ''expired'')),
            notes TEXT,
            created_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- ============================================
    -- EMPLOYEE AND HR TABLES
    -- ============================================
    
    -- Employees table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.employees (
            employee_id SERIAL PRIMARY KEY,
            user_id UUID REFERENCES public.users(user_id),
            full_name TEXT NOT NULL,
            employee_code TEXT UNIQUE,
            employee_type TEXT CHECK (employee_type IN (''worker'', ''coordinator'', ''manager'', ''admin'', ''other'')),
            hire_date DATE NOT NULL,
            employment_status employment_status DEFAULT ''active'',
            employment_contract_type TEXT CHECK (employment_contract_type IN (''full_time'', ''part_time'', ''casual'', ''contract'')),
            department TEXT,
            position TEXT,
            qualifications TEXT[],
            certifications JSONB DEFAULT ''[]'',
            pay_rate NUMERIC(10,2),
            pay_frequency TEXT CHECK (pay_frequency IN (''hourly'', ''weekly'', ''fortnightly'', ''monthly'')),
            bank_account_details TEXT,
            tax_file_number TEXT,
            superannuation_details JSONB,
            emergency_contact JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Recruitment/Candidates
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.candidates (
            candidate_id SERIAL PRIMARY KEY,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email CITEXT NOT NULL,
            phone TEXT,
            address TEXT,
            applied_date DATE NOT NULL,
            position_applied TEXT NOT NULL,
            source TEXT,
            resume_url TEXT,
            cover_letter_url TEXT,
            application_status application_status DEFAULT ''applied'',
            screening_score NUMERIC(3,2),
            interview_notes TEXT,
            assessment_results JSONB,
            reference_checks JSONB,
            offer_details JSONB,
            rejection_reason TEXT,
            converted_employee_id INT,
            assigned_recruiter UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Training programs
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.training_programs (
            program_id SERIAL PRIMARY KEY,
            program_name TEXT NOT NULL,
            program_code TEXT UNIQUE,
            description TEXT,
            category TEXT,
            target_audience TEXT[],
            duration_hours NUMERIC(5,2),
            is_mandatory BOOLEAN DEFAULT false,
            certification_name TEXT,
            certification_validity_days INT,
            max_attendees INT,
            materials JSONB,
            created_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Training sessions
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.training_sessions (
            session_id SERIAL PRIMARY KEY,
            program_id INT NOT NULL,
            session_name TEXT NOT NULL,
            trainer_name TEXT,
            trainer_id UUID,
            location TEXT,
            session_date DATE NOT NULL,
            start_time TIME NOT NULL,
            end_time TIME NOT NULL,
            session_status training_status DEFAULT ''scheduled'',
            attendees_registered INT DEFAULT 0,
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Training attendance
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.training_attendance (
            attendance_id SERIAL PRIMARY KEY,
            session_id INT NOT NULL,
            employee_id INT NOT NULL,
            attendance_status TEXT CHECK (attendance_status IN (''registered'', ''present'', ''absent'', ''late'', ''excused'', ''completed'')),
            arrival_time TIME,
            completion_date DATE,
            certificate_number TEXT,
            certificate_expiry DATE,
            score NUMERIC(5,2),
            feedback TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE(session_id, employee_id)
        )', schema_name);

    -- Daily worklogs
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.worklogs (
            worklog_id BIGSERIAL PRIMARY KEY,
            employee_id INT NOT NULL,
            roster_id BIGINT,
            work_date DATE NOT NULL,
            start_time TIMESTAMPTZ NOT NULL,
            end_time TIMESTAMPTZ,
            break_duration INTERVAL,
            total_hours NUMERIC(5,2),
            tasks_completed JSONB,
            location_check_in POINT,
            location_check_out POINT,
            status TEXT CHECK (status IN (''in_progress'', ''completed'', ''approved'', ''rejected'')),
            approved_by UUID,
            approved_at TIMESTAMPTZ,
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Tickets/Issues
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.tickets (
            ticket_id TEXT PRIMARY KEY
                DEFAULT (''TKT'' || to_char(NOW(), ''YYYYMMDD'') || LPAD(nextval(''%I.ticket_seq'')::text, 4, ''0'')),
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT CHECK (priority IN (''low'', ''medium'', ''high'', ''urgent'')),
            ticket_status ticket_status DEFAULT ''open'',
            reporter_id UUID NOT NULL,
            assignee_id UUID,
            related_to_type TEXT,
            related_to_id TEXT,
            resolution TEXT,
            resolved_at TIMESTAMPTZ,
            resolved_by UUID,
            attachments JSONB DEFAULT ''[]'',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- ============================================
    -- DOCUMENT MANAGEMENT
    -- ============================================
    
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.documents (
            document_id SERIAL PRIMARY KEY,
            entity_type TEXT NOT NULL CHECK (entity_type IN (''participant'', ''employee'', ''home'', ''vehicle'', ''organization'')),
            entity_id TEXT NOT NULL,
            document_type TEXT NOT NULL,
            document_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            file_size BIGINT,
            file_type TEXT,
            document_status document_status DEFAULT ''pending'',
            expiry_date DATE,
            is_mandatory BOOLEAN DEFAULT false,
            uploaded_by UUID,
            approved_by UUID,
            approved_at TIMESTAMPTZ,
            visible_to_workers BOOLEAN DEFAULT false,
            metadata JSONB DEFAULT ''{}'',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Document versions
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.document_versions (
            version_id SERIAL PRIMARY KEY,
            document_id INT NOT NULL,
            version_number INT NOT NULL,
            file_path TEXT NOT NULL,
            file_size BIGINT,
            changes_description TEXT,
            uploaded_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- ============================================
    -- SERVICE DELIVERY TABLES
    -- ============================================
    
    -- Enhanced rosters table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.rosters (
            roster_id BIGSERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            employee_id INT,
            staff_name TEXT NOT NULL,
            service_date DATE NOT NULL,
            start_time TIME NOT NULL,
            end_time TIME,
            actual_start_time TIMESTAMPTZ,
            actual_end_time TIMESTAMPTZ,
            duration_hours NUMERIC(4,2),
            service_type TEXT NOT NULL,
            service_category TEXT,
            funding_source TEXT,
            roster_status roster_status DEFAULT ''scheduled'',
            is_recurring BOOLEAN DEFAULT false,
            recurrence_pattern JSONB,
            is_group_support BOOLEAN DEFAULT false,
            group_participants TEXT[],
            ratio TEXT,
            transport_required BOOLEAN DEFAULT false,
            transport_details JSONB,
            tasks JSONB DEFAULT ''[]'',
            notes TEXT,
            cancellation_reason TEXT,
            created_by UUID NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Care plans
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.care_plans (
            care_plan_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            plan_name TEXT NOT NULL,
            plan_type TEXT CHECK (plan_type IN (''initial'', ''review'', ''emergency'', ''specialized'')),
            start_date DATE NOT NULL,
            end_date DATE,
            review_date DATE,
            objectives JSONB,
            strategies JSONB,
            outcomes JSONB,
            status TEXT DEFAULT ''draft'' CHECK (status IN (''draft'', ''active'', ''review'', ''expired'', ''archived'')),
            created_by UUID,
            approved_by UUID,
            approved_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Risk assessments
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.risk_assessments (
            assessment_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            assessment_date DATE NOT NULL,
            assessment_type TEXT CHECK (assessment_type IN (''initial'', ''review'', ''incident'', ''environmental'')),
            risk_categories JSONB,
            identified_risks JSONB,
            risk_level TEXT CHECK (risk_level IN (''low'', ''medium'', ''high'', ''critical'')),
            mitigation_strategies JSONB,
            environmental_factors JSONB,
            review_frequency TEXT,
            next_review_date DATE,
            assessor_id UUID,
            approved_by UUID,
            approved_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Funding management
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.funding (
            funding_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            funding_source TEXT DEFAULT ''NDIS'',
            plan_number TEXT,
            managed_by TEXT CHECK (managed_by IN (''self'', ''plan'', ''ndia'', ''registered'')),
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            review_date DATE,
            total_amount NUMERIC(12,2),
            allocated_amount NUMERIC(12,2) DEFAULT 0,
            spent_amount NUMERIC(12,2) DEFAULT 0,
            remaining_amount NUMERIC(12,2) GENERATED ALWAYS AS (total_amount - spent_amount) STORED,
            categories JSONB,
            status TEXT DEFAULT ''active'' CHECK (status IN (''pending'', ''active'', ''expired'', ''suspended'')),
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Case notes
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.case_notes (
            note_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            roster_id BIGINT,
            note_date DATE NOT NULL,
            note_time TIME NOT NULL,
            note_type TEXT CHECK (note_type IN (''general'', ''progress'', ''incident'', ''health'', ''behavior'', ''communication'')),
            note_category TEXT,
            note_content TEXT NOT NULL,
            is_urgent BOOLEAN DEFAULT false,
            is_confidential BOOLEAN DEFAULT false,
            follow_up_required BOOLEAN DEFAULT false,
            follow_up_date DATE,
            attachments JSONB DEFAULT ''[]'',
            author_id UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Medications
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.medications (
            medication_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            medication_name TEXT NOT NULL,
            generic_name TEXT,
            medication_type TEXT CHECK (medication_type IN (''regular'', ''prn'', ''short_term'', ''emergency'')),
            dosage TEXT,
            strength TEXT,
            route TEXT CHECK (route IN (''oral'', ''topical'', ''injection'', ''inhalation'', ''other'')),
            frequency TEXT,
            times_per_day INT,
            administration_times TIME[],
            start_date DATE,
            end_date DATE,
            prescriber_name TEXT,
            prescriber_phone TEXT,
            pharmacy_name TEXT,
            pharmacy_phone TEXT,
            side_effects TEXT,
            special_instructions TEXT,
            storage_requirements TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Medication administration records
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.medication_administration (
            administration_id SERIAL PRIMARY KEY,
            medication_id INT NOT NULL,
            participant_id TEXT NOT NULL,
            scheduled_time TIMESTAMPTZ NOT NULL,
            administered_time TIMESTAMPTZ,
            administered_by UUID,
            dose_given TEXT,
            status TEXT CHECK (status IN (''pending'', ''given'', ''refused'', ''missed'', ''delayed'')),
            reason_not_given TEXT,
            observations TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Goals
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.goals (
            goal_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            care_plan_id INT,
            goal_category TEXT,
            goal_title TEXT NOT NULL,
            description TEXT,
            smart_criteria JSONB,
            baseline_measure TEXT,
            target_measure TEXT,
            current_measure TEXT,
            target_date DATE,
            review_frequency TEXT,
            progress_percentage INT DEFAULT 0 CHECK (progress_percentage >= 0 AND progress_percentage <= 100),
            status TEXT DEFAULT ''active'' CHECK (status IN (''draft'', ''active'', ''on_hold'', ''achieved'', ''discontinued'')),
            strategies JSONB,
            barriers JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- ============================================
    -- PARTICIPANT PREFERENCES AND HEALTH
    -- ============================================
    
    -- Participant preferences
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.participant_preferences (
            preference_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            category TEXT CHECK (category IN (''likes'', ''dislikes'', ''allergies'', ''dietary'', ''cultural'', ''communication'')),
            preference_type TEXT NOT NULL,
            preference_value TEXT NOT NULL,
            importance TEXT CHECK (importance IN (''low'', ''medium'', ''high'', ''critical'')),
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Participant disabilities
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.participant_disabilities (
            disability_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            disability_type TEXT NOT NULL,
            disability_category TEXT,
            diagnosis_date DATE,
            severity TEXT CHECK (severity IN (''mild'', ''moderate'', ''severe'', ''profound'')),
            impact_areas JSONB,
            support_requirements JSONB,
            medical_evidence_provided BOOLEAN DEFAULT false,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Vaccinations
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.vaccinations (
            vaccination_id SERIAL PRIMARY KEY,
            participant_id TEXT,
            employee_id INT,
            vaccination_type TEXT NOT NULL,
            vaccine_brand TEXT,
            dose_number INT,
            administration_date DATE NOT NULL,
            expiry_date DATE,
            administered_by TEXT,
            clinic_name TEXT,
            batch_number TEXT,
            next_dose_due DATE,
            certificate_number TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Participant relationships
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.participant_relationships (
            relationship_id SERIAL PRIMARY KEY,
            participant_id TEXT NOT NULL,
            related_participant_id TEXT,
            related_person_name TEXT,
            relationship_type TEXT NOT NULL,
            is_emergency_contact BOOLEAN DEFAULT false,
            is_decision_maker BOOLEAN DEFAULT false,
            has_power_of_attorney BOOLEAN DEFAULT false,
            contact_phone TEXT,
            contact_email CITEXT,
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- ============================================
    -- INCIDENTS AND FEEDBACK
    -- ============================================
    
    -- Enhanced incidents table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.incidents (
            incident_id SERIAL PRIMARY KEY,
            incident_number TEXT UNIQUE NOT NULL 
                DEFAULT (''INC'' || to_char(NOW(), ''YYYYMMDD'') || LPAD(nextval(''%I.incident_seq'')::text, 4, ''0'')),
            incident_date DATE NOT NULL,
            incident_time TIME NOT NULL,
            incident_type TEXT NOT NULL,
            incident_category TEXT,
            severity incident_severity DEFAULT ''minor'',
            participant_id TEXT,
            employee_id INT,
            vehicle_id INT,
            location TEXT,
            location_type TEXT CHECK (location_type IN (''home'', ''community'', ''vehicle'', ''office'', ''other'')),
            description TEXT NOT NULL,
            immediate_actions TEXT,
            injuries_occurred BOOLEAN DEFAULT false,
            injury_details JSONB,
            medical_treatment_required BOOLEAN DEFAULT false,
            medical_treatment_details TEXT,
            witnesses JSONB,
            contributing_factors JSONB,
            preventive_measures JSONB,
            notifications_sent JSONB,
            ndis_reportable BOOLEAN DEFAULT false,
            ndis_report_date DATE,
            police_involved BOOLEAN DEFAULT false,
            police_report_number TEXT,
            insurance_claim_made BOOLEAN DEFAULT false,
            insurance_claim_number TEXT,
            status TEXT DEFAULT ''open'' CHECK (status IN (''open'', ''investigating'', ''resolved'', ''closed'', ''escalated'')),
            follow_up_actions JSONB,
            reported_by UUID,
            investigated_by UUID,
            investigation_notes TEXT,
            closed_by UUID,
            closed_at TIMESTAMPTZ,
            attachments JSONB DEFAULT ''[]'',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- Complaints
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.complaints (
            complaint_id TEXT PRIMARY KEY
                DEFAULT (''CMP'' || to_char(NOW(), ''YYYYMMDD'') || LPAD(nextval(''%I.complaint_seq'')::text, 4, ''0'')),
            complaint_date DATE NOT NULL,
            complainant_name TEXT NOT NULL,
            complainant_type TEXT CHECK (complainant_type IN (''participant'', ''family'', ''staff'', ''public'', ''other'')),
            complainant_phone TEXT,
            complainant_email CITEXT,
            participant_id TEXT,
            complaint_category TEXT NOT NULL,
            complaint_details TEXT NOT NULL,
            severity TEXT CHECK (severity IN (''low'', ''medium'', ''high'', ''critical'')),
            desired_outcome TEXT,
            investigation_notes TEXT,
            resolution_details TEXT,
            resolution_date DATE,
            status TEXT DEFAULT ''open'' CHECK (status IN (''open'', ''investigating'', ''resolved'', ''closed'', ''escalated'')),
            assigned_to UUID,
            follow_up_required BOOLEAN DEFAULT false,
            follow_up_date DATE,
            satisfaction_rating INT CHECK (satisfaction_rating >= 1 AND satisfaction_rating <= 5),
            attachments JSONB DEFAULT ''[]'',
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- Feedback
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.feedback (
            feedback_id SERIAL PRIMARY KEY,
            feedback_date DATE NOT NULL,
            feedback_type TEXT CHECK (feedback_type IN (''compliment'', ''suggestion'', ''concern'', ''general'')),
            feedback_source TEXT CHECK (feedback_source IN (''participant'', ''family'', ''staff'', ''survey'', ''other'')),
            participant_id TEXT,
            employee_id INT,
            service_type TEXT,
            feedback_content TEXT NOT NULL,
            rating INT CHECK (rating >= 1 AND rating <= 5),
            categories JSONB,
            action_taken TEXT,
            response_sent BOOLEAN DEFAULT false,
            response_date DATE,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- ============================================
    -- PROPERTY AND VEHICLE MANAGEMENT
    -- ============================================
    
    -- Homes/SIL properties
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.homes (
            home_id SERIAL PRIMARY KEY,
            property_name TEXT NOT NULL,
            address TEXT NOT NULL,
            suburb TEXT,
            state TEXT,
            postcode TEXT,
            property_type TEXT CHECK (property_type IN (''house'', ''apartment'', ''unit'', ''townhouse'', ''villa'', ''other'')),
            sda_type TEXT CHECK (sda_type IN (''basic'', ''improved_liveability'', ''fully_accessible'', ''robust'', ''high_physical_support'')),
            total_rooms INT,
            total_bathrooms INT,
            accessible_bathrooms INT,
            total_parking_spaces INT,
            accessible_parking_spaces INT,
            property_features JSONB,
            accessibility_features JSONB,
            safety_features JSONB,
            nearby_amenities JSONB,
            property_manager_name TEXT,
            property_manager_phone TEXT,
            property_manager_email CITEXT,
            real_estate_agency TEXT,
            lease_start_date DATE,
            lease_end_date DATE,
            rent_amount NUMERIC(10,2),
            rent_frequency TEXT,
            maintenance_schedule JSONB,
            status TEXT DEFAULT ''available'' CHECK (status IN (''available'', ''occupied'', ''maintenance'', ''unavailable'')),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Rooms
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.rooms (
            room_id SERIAL PRIMARY KEY,
            home_id INT NOT NULL,
            room_number TEXT NOT NULL,
            room_type TEXT CHECK (room_type IN (''bedroom'', ''shared_bedroom'', ''respite'', ''other'')),
            floor_level INT DEFAULT 0,
            room_size_sqm NUMERIC(6,2),
            participant_id TEXT,
            occupancy_start_date DATE,
            occupancy_end_date DATE,
            rent_amount NUMERIC(10,2),
            rent_frequency TEXT,
            features JSONB,
            furniture_provided JSONB,
            accessibility_features JSONB,
            maintenance_notes TEXT,
            condition_on_entry JSONB,
            condition_on_exit JSONB,
            status TEXT DEFAULT ''available'' CHECK (status IN (''available'', ''occupied'', ''maintenance'', ''reserved'')),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Home maintenance
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.home_maintenance (
            maintenance_id SERIAL PRIMARY KEY,
            home_id INT NOT NULL,
            room_id INT,
            maintenance_type TEXT CHECK (maintenance_type IN (''routine'', ''repair'', ''emergency'', ''inspection'', ''upgrade'')),
            description TEXT NOT NULL,
            priority TEXT CHECK (priority IN (''low'', ''medium'', ''high'', ''urgent'')),
            reported_date DATE NOT NULL,
            reported_by UUID,
            scheduled_date DATE,
            completed_date DATE,
            contractor_name TEXT,
            contractor_phone TEXT,
            cost NUMERIC(10,2),
            invoice_number TEXT,
            warranty_period_months INT,
            status TEXT DEFAULT ''pending'' CHECK (status IN (''pending'', ''scheduled'', ''in_progress'', ''completed'', ''cancelled'')),
            attachments JSONB DEFAULT ''[]'',
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Vehicles
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.vehicles (
            vehicle_id SERIAL PRIMARY KEY,
            registration_number TEXT UNIQUE NOT NULL,
            vehicle_name TEXT,
            make TEXT,
            model TEXT,
            year INT,
            vin TEXT,
            color TEXT,
            purchase_date DATE,
            purchase_price NUMERIC(10,2),
            current_value NUMERIC(10,2),
            odometer_reading INT,
            fuel_type TEXT CHECK (fuel_type IN (''petrol'', ''diesel'', ''hybrid'', ''electric'', ''lpg'')),
            transmission_type TEXT CHECK (transmission_type IN (''manual'', ''automatic'')),
            seating_capacity INT,
            wheelchair_accessible BOOLEAN DEFAULT false,
            accessibility_features TEXT[],
            safety_features TEXT[],
            registration_expiry DATE,
            insurance_provider TEXT,
            insurance_policy_number TEXT,
            insurance_expiry DATE,
            roadworthy_expiry DATE,
            next_service_date DATE,
            next_service_km INT,
            assigned_driver_id INT,
            home_base TEXT,
            status TEXT DEFAULT ''available'' CHECK (status IN (''available'', ''in_use'', ''maintenance'', ''unavailable'', ''disposed'')),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Vehicle maintenance
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.vehicle_maintenance (
            maintenance_id SERIAL PRIMARY KEY,
            vehicle_id INT NOT NULL,
            maintenance_type TEXT CHECK (maintenance_type IN (''service'', ''repair'', ''inspection'', ''registration'', ''insurance'')),
            description TEXT NOT NULL,
            service_date DATE NOT NULL,
            odometer_reading INT,
            service_provider TEXT,
            cost NUMERIC(10,2),
            invoice_number TEXT,
            next_service_date DATE,
            next_service_km INT,
            warranty_expiry DATE,
            parts_replaced JSONB,
            attachments JSONB DEFAULT ''[]'',
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- Vehicle usage log
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.vehicle_usage (
            usage_id SERIAL PRIMARY KEY,
            vehicle_id INT NOT NULL,
            driver_id INT NOT NULL,
            participant_id TEXT,
            roster_id BIGINT,
            start_datetime TIMESTAMPTZ NOT NULL,
            end_datetime TIMESTAMPTZ,
            start_odometer INT NOT NULL,
            end_odometer INT,
            start_location TEXT,
            end_location TEXT,
            purpose TEXT,
            fuel_added NUMERIC(6,2),
            fuel_cost NUMERIC(8,2),
            notes TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- ============================================
    -- FINANCIAL MANAGEMENT
    -- ============================================
    
    -- Enhanced invoices table
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.invoices (
            invoice_id SERIAL PRIMARY KEY,
            invoice_number TEXT UNIQUE NOT NULL
                DEFAULT (''INV'' || to_char(NOW(), ''YYYYMMDD'') || LPAD(nextval(''%I.invoice_seq'')::text, 5, ''0'')),
            participant_id TEXT NOT NULL,
            invoice_date DATE NOT NULL,
            service_period_start DATE,
            service_period_end DATE,
            due_date DATE,
            line_items JSONB NOT NULL,
            subtotal NUMERIC(12,2),
            tax_amount NUMERIC(12,2) DEFAULT 0,
            total_amount NUMERIC(12,2),
            paid_amount NUMERIC(12,2) DEFAULT 0,
            balance_due NUMERIC(12,2) GENERATED ALWAYS AS (total_amount - paid_amount) STORED,
            payment_method TEXT,
            payment_reference TEXT,
            status TEXT DEFAULT ''draft'' CHECK (status IN (''draft'', ''sent'', ''viewed'', ''partial'', ''paid'', ''overdue'', ''cancelled'', ''refunded'')),
            sent_date DATE,
            paid_date DATE,
            xero_invoice_id TEXT,
            myob_invoice_id TEXT,
            notes TEXT,
            created_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name, schema_name);

    -- Invoice payments
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.invoice_payments (
            payment_id SERIAL PRIMARY KEY,
            invoice_id INT NOT NULL,
            payment_date DATE NOT NULL,
            amount NUMERIC(12,2) NOT NULL,
            payment_method TEXT CHECK (payment_method IN (''cash'', ''cheque'', ''eft'', ''credit_card'', ''ndis_portal'', ''other'')),
            reference_number TEXT,
            notes TEXT,
            processed_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    -- ============================================
    -- REGIONAL MANAGEMENT
    -- ============================================
    
    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.regions (
            region_id SERIAL PRIMARY KEY,
            region_name TEXT NOT NULL,
            parent_region_id INT,
            region_code TEXT UNIQUE,
            description TEXT,
            geographic_boundary JSONB,
            manager_id UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        )', schema_name);

    EXECUTE format('
        CREATE TABLE IF NOT EXISTS %I.region_assignments (
            assignment_id SERIAL PRIMARY KEY,
            region_id INT NOT NULL,
            entity_type TEXT CHECK (entity_type IN (''participant'', ''employee'', ''home'')),
            entity_id TEXT NOT NULL,
            assigned_date DATE NOT NULL,
            assigned_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE(region_id, entity_type, entity_id)
        )', schema_name);

    -- ============================================
    -- CREATE FOREIGN KEY CONSTRAINTS
    -- ============================================
    
    -- Conversation table constraints first
    EXECUTE format('ALTER TABLE %I.conversation_messages ADD CONSTRAINT conv_messages_session_fk 
        FOREIGN KEY (session_id) REFERENCES %I.conversation_sessions(session_id) ON DELETE CASCADE', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.conversation_messages ADD CONSTRAINT conv_messages_parent_fk 
        FOREIGN KEY (parent_message_id) REFERENCES %I.conversation_messages(message_id) ON DELETE SET NULL', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.message_attachments ADD CONSTRAINT attachments_message_fk 
        FOREIGN KEY (message_id) REFERENCES %I.conversation_messages(message_id) ON DELETE CASCADE', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.conversation_participants ADD CONSTRAINT participants_session_fk 
        FOREIGN KEY (session_id) REFERENCES %I.conversation_sessions(session_id) ON DELETE CASCADE', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.conversation_analytics ADD CONSTRAINT analytics_session_fk 
        FOREIGN KEY (session_id) REFERENCES %I.conversation_sessions(session_id) ON DELETE CASCADE', schema_name, schema_name);

    -- Participants related
    EXECUTE format('ALTER TABLE %I.referrals ADD CONSTRAINT referrals_participant_fk 
        FOREIGN KEY (converted_participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.quotations ADD CONSTRAINT quotations_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.quotations ADD CONSTRAINT quotations_referral_fk 
        FOREIGN KEY (referral_id) REFERENCES %I.referrals(referral_id)', schema_name, schema_name);

    -- Employee related
    EXECUTE format('ALTER TABLE %I.candidates ADD CONSTRAINT candidates_employee_fk 
        FOREIGN KEY (converted_employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.training_sessions ADD CONSTRAINT training_program_fk 
        FOREIGN KEY (program_id) REFERENCES %I.training_programs(program_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.training_attendance ADD CONSTRAINT attendance_session_fk 
        FOREIGN KEY (session_id) REFERENCES %I.training_sessions(session_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.training_attendance ADD CONSTRAINT attendance_employee_fk 
        FOREIGN KEY (employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.worklogs ADD CONSTRAINT worklogs_employee_fk 
        FOREIGN KEY (employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.worklogs ADD CONSTRAINT worklogs_roster_fk 
        FOREIGN KEY (roster_id) REFERENCES %I.rosters(roster_id)', schema_name, schema_name);

    -- Service delivery related
    EXECUTE format('ALTER TABLE %I.rosters ADD CONSTRAINT rosters_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.rosters ADD CONSTRAINT rosters_employee_fk 
        FOREIGN KEY (employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.care_plans ADD CONSTRAINT care_plans_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.risk_assessments ADD CONSTRAINT risk_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.funding ADD CONSTRAINT funding_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.case_notes ADD CONSTRAINT case_notes_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.case_notes ADD CONSTRAINT case_notes_roster_fk 
        FOREIGN KEY (roster_id) REFERENCES %I.rosters(roster_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.medications ADD CONSTRAINT medications_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.medication_administration ADD CONSTRAINT med_admin_medication_fk 
        FOREIGN KEY (medication_id) REFERENCES %I.medications(medication_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.medication_administration ADD CONSTRAINT med_admin_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.goals ADD CONSTRAINT goals_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.goals ADD CONSTRAINT goals_care_plan_fk 
        FOREIGN KEY (care_plan_id) REFERENCES %I.care_plans(care_plan_id)', schema_name, schema_name);

    -- Participant preferences and health
    EXECUTE format('ALTER TABLE %I.participant_preferences ADD CONSTRAINT preferences_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.participant_disabilities ADD CONSTRAINT disabilities_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vaccinations ADD CONSTRAINT vaccinations_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vaccinations ADD CONSTRAINT vaccinations_employee_fk 
        FOREIGN KEY (employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.participant_relationships ADD CONSTRAINT relationships_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.participant_relationships ADD CONSTRAINT relationships_related_fk 
        FOREIGN KEY (related_participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);

    -- Incidents and feedback
    EXECUTE format('ALTER TABLE %I.incidents ADD CONSTRAINT incidents_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.incidents ADD CONSTRAINT incidents_employee_fk 
        FOREIGN KEY (employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.incidents ADD CONSTRAINT incidents_vehicle_fk 
        FOREIGN KEY (vehicle_id) REFERENCES %I.vehicles(vehicle_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.complaints ADD CONSTRAINT complaints_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.feedback ADD CONSTRAINT feedback_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.feedback ADD CONSTRAINT feedback_employee_fk 
        FOREIGN KEY (employee_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);

    -- Property and vehicle
    EXECUTE format('ALTER TABLE %I.rooms ADD CONSTRAINT rooms_home_fk 
        FOREIGN KEY (home_id) REFERENCES %I.homes(home_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.rooms ADD CONSTRAINT rooms_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.home_maintenance ADD CONSTRAINT maintenance_home_fk 
        FOREIGN KEY (home_id) REFERENCES %I.homes(home_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.home_maintenance ADD CONSTRAINT maintenance_room_fk 
        FOREIGN KEY (room_id) REFERENCES %I.rooms(room_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vehicle_maintenance ADD CONSTRAINT vehicle_maintenance_fk 
        FOREIGN KEY (vehicle_id) REFERENCES %I.vehicles(vehicle_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vehicle_usage ADD CONSTRAINT usage_vehicle_fk 
        FOREIGN KEY (vehicle_id) REFERENCES %I.vehicles(vehicle_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vehicle_usage ADD CONSTRAINT usage_driver_fk 
        FOREIGN KEY (driver_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vehicle_usage ADD CONSTRAINT usage_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vehicle_usage ADD CONSTRAINT usage_roster_fk 
        FOREIGN KEY (roster_id) REFERENCES %I.rosters(roster_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.vehicles ADD CONSTRAINT vehicles_driver_fk 
        FOREIGN KEY (assigned_driver_id) REFERENCES %I.employees(employee_id)', schema_name, schema_name);

    -- Financial
    EXECUTE format('ALTER TABLE %I.invoices ADD CONSTRAINT invoices_participant_fk 
        FOREIGN KEY (participant_id) REFERENCES %I.participants(participant_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.invoice_payments ADD CONSTRAINT payments_invoice_fk 
        FOREIGN KEY (invoice_id) REFERENCES %I.invoices(invoice_id)', schema_name, schema_name);

    -- Documents
    EXECUTE format('ALTER TABLE %I.document_versions ADD CONSTRAINT versions_document_fk 
        FOREIGN KEY (document_id) REFERENCES %I.documents(document_id)', schema_name, schema_name);

    -- Regional
    EXECUTE format('ALTER TABLE %I.regions ADD CONSTRAINT regions_parent_fk 
        FOREIGN KEY (parent_region_id) REFERENCES %I.regions(region_id)', schema_name, schema_name);
    
    EXECUTE format('ALTER TABLE %I.region_assignments ADD CONSTRAINT assignments_region_fk 
        FOREIGN KEY (region_id) REFERENCES %I.regions(region_id)', schema_name, schema_name);

    -- ============================================
    -- CREATE INDEXES FOR PERFORMANCE
    -- ============================================
    
    -- Conversation indexes
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_sessions_user_active ON %I.conversation_sessions(user_id, is_active, last_active_at DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_sessions_active ON %I.conversation_sessions(is_active, last_active_at DESC) WHERE is_active = true', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_sessions_type ON %I.conversation_sessions(session_type, created_at DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_sessions_tags ON %I.conversation_sessions USING gin(session_tags)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_session_time ON %I.conversation_messages(session_id, timestamp DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_type ON %I.conversation_messages(message_type, timestamp DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_intent ON %I.conversation_messages(intent_detected, timestamp DESC) WHERE intent_detected IS NOT NULL', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_content_search ON %I.conversation_messages USING gin(to_tsvector(''english'', content))', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_tools ON %I.conversation_messages USING gin(tools_used)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_flagged ON %I.conversation_messages(is_flagged, timestamp DESC) WHERE is_flagged = true', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_messages_parent ON %I.conversation_messages(parent_message_id, timestamp DESC) WHERE parent_message_id IS NOT NULL', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_attachments_message ON %I.message_attachments(message_id, uploaded_at DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_attachments_type ON %I.message_attachments(file_type, uploaded_at DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_attachments_status ON %I.message_attachments(processing_status, virus_scan_status)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_participants_session ON %I.conversation_participants(session_id, joined_at DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_participants_user ON %I.conversation_participants(user_id, joined_at DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_participants_active ON %I.conversation_participants(is_active, last_seen_at DESC) WHERE is_active = true', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_analytics_session_date ON %I.conversation_analytics(session_id, date DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_analytics_date ON %I.conversation_analytics(date DESC)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_conv_analytics_hour ON %I.conversation_analytics(date, hour_of_day)', schema_name, schema_name);
    
    -- Original table indexes
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_participants_status ON %I.participants(participant_status)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_participants_ndis ON %I.participants(ndis_number)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_referrals_status ON %I.referrals(status, referral_date)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_referrals_converted ON %I.referrals(converted_participant_id)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_employees_user ON %I.employees(user_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_employees_status ON %I.employees(employment_status)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_rosters_participant ON %I.rosters(participant_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_rosters_employee ON %I.rosters(employee_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_rosters_date ON %I.rosters(service_date)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_rosters_status ON %I.rosters(roster_status)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_documents_entity ON %I.documents(entity_type, entity_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_documents_expiry ON %I.documents(expiry_date) WHERE expiry_date IS NOT NULL', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_documents_status ON %I.documents(document_status)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_case_notes_participant ON %I.case_notes(participant_id, note_date)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_case_notes_urgent ON %I.case_notes(is_urgent) WHERE is_urgent = true', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_funding_participant ON %I.funding(participant_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_funding_dates ON %I.funding(start_date, end_date)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_invoices_participant ON %I.invoices(participant_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_invoices_status ON %I.invoices(status)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_invoices_date ON %I.invoices(invoice_date)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_incidents_participant ON %I.incidents(participant_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_incidents_date ON %I.incidents(incident_date)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_incidents_severity ON %I.incidents(severity)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_training_sessions_date ON %I.training_sessions(session_date)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_training_attendance_employee ON %I.training_attendance(employee_id)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_vehicles_status ON %I.vehicles(status)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_vehicle_usage_date ON %I.vehicle_usage(start_datetime)', schema_name, schema_name);
    
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_homes_status ON %I.homes(status)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_rooms_home ON %I.rooms(home_id)', schema_name, schema_name);
    EXECUTE format('CREATE INDEX IF NOT EXISTS idx_%I_rooms_participant ON %I.rooms(participant_id)', schema_name, schema_name);

    -- ============================================
    -- CREATE CONVERSATION TRIGGERS
    -- ============================================
    
    -- Auto-update session activity when messages are added
    EXECUTE format('
        CREATE OR REPLACE FUNCTION %I.update_session_activity()
        RETURNS TRIGGER AS $func$
        BEGIN
            UPDATE %I.conversation_sessions 
            SET 
                last_active_at = NOW(),
                total_messages = total_messages + 1,
                updated_at = NOW()
            WHERE session_id = NEW.session_id;
            
            -- Update participant activity if user_context contains user info
            IF NEW.user_context ? ''user_id'' THEN
                UPDATE %I.conversation_participants
                SET 
                    last_seen_at = NOW(),
                    messages_count = messages_count + 1
                WHERE session_id = NEW.session_id 
                AND user_id = (NEW.user_context->>''user_id'')::UUID;
            END IF;
            
            RETURN NEW;
        END;
        $func$ LANGUAGE plpgsql;
    ', schema_name, schema_name, schema_name);
    
    EXECUTE format('
        CREATE TRIGGER update_session_activity_trigger
        AFTER INSERT ON %I.conversation_messages
        FOR EACH ROW
        EXECUTE FUNCTION %I.update_session_activity();
    ', schema_name, schema_name);
    
    -- Update conversation analytics
    EXECUTE format('
        CREATE OR REPLACE FUNCTION %I.update_conversation_analytics()
        RETURNS TRIGGER AS $func$
        DECLARE
            current_hour INT := EXTRACT(HOUR FROM NOW());
        BEGIN
            INSERT INTO %I.conversation_analytics (
                session_id, date, hour_of_day, total_messages, 
                user_messages, assistant_messages, system_messages,
                total_response_time_ms
            ) VALUES (
                NEW.session_id, 
                CURRENT_DATE,
                current_hour,
                1,
                CASE WHEN NEW.message_type = ''user'' THEN 1 ELSE 0 END,
                CASE WHEN NEW.message_type = ''assistant'' THEN 1 ELSE 0 END,
                CASE WHEN NEW.message_type IN (''system'', ''info'', ''debug'') THEN 1 ELSE 0 END,
                COALESCE(NEW.processing_time_ms, 0)
            )
            ON CONFLICT (session_id, date, hour_of_day) DO UPDATE SET
                total_messages = conversation_analytics.total_messages + 1,
                user_messages = conversation_analytics.user_messages + CASE WHEN NEW.message_type = ''user'' THEN 1 ELSE 0 END,
                assistant_messages = conversation_analytics.assistant_messages + CASE WHEN NEW.message_type = ''assistant'' THEN 1 ELSE 0 END,
                system_messages = conversation_analytics.system_messages + CASE WHEN NEW.message_type IN (''system'', ''info'', ''debug'') THEN 1 ELSE 0 END,
                total_response_time_ms = conversation_analytics.total_response_time_ms + COALESCE(NEW.processing_time_ms, 0),
                data_queries_count = conversation_analytics.data_queries_count + CASE WHEN NEW.sql_generated IS NOT NULL THEN 1 ELSE 0 END,
                errors_count = conversation_analytics.errors_count + CASE WHEN NEW.message_type = ''error'' THEN 1 ELSE 0 END,
                flagged_messages_count = conversation_analytics.flagged_messages_count + CASE WHEN NEW.is_flagged THEN 1 ELSE 0 END,
                updated_at = NOW();
            RETURN NEW;
        END;
        $func$ LANGUAGE plpgsql;
    ', schema_name, schema_name);
    
    EXECUTE format('
        CREATE TRIGGER update_analytics_trigger
        AFTER INSERT ON %I.conversation_messages
        FOR EACH ROW
        EXECUTE FUNCTION %I.update_conversation_analytics();
    ', schema_name, schema_name);

    -- ============================================
    -- CREATE AUDIT TRIGGERS FOR ALL TABLES
    -- ============================================
    
    -- List of all tables to audit (including conversation tables)
    DECLARE
        tables_to_audit TEXT[] := ARRAY[
            'conversation_sessions', 'conversation_messages', 'message_attachments',
            'conversation_participants', 'conversation_analytics',
            'participants', 'referrals', 'employees', 'rosters', 'care_plans',
            'risk_assessments', 'funding', 'case_notes', 'medications', 'goals',
            'incidents', 'complaints', 'homes', 'vehicles', 'invoices'
        ];
        table_name TEXT;
    BEGIN
        FOREACH table_name IN ARRAY tables_to_audit
        LOOP
            EXECUTE format('
                CREATE TRIGGER audit_%I
                AFTER INSERT OR UPDATE OR DELETE ON %I.%I
                FOR EACH ROW EXECUTE FUNCTION audit.audit_trigger_function()',
                table_name, schema_name, table_name
            );
        END LOOP;
    END;

END;
$$;

-- ============================================
-- DEFAULT DATA INSERTION
-- ============================================

-- Insert default roles
INSERT INTO public.roles (role_name, role_type, permissions, description) VALUES
    ('System Admin', 'admin', '["*"]', 'Full system access'),
    ('Service Provider', 'provider', '["manage_tenant", "manage_users", "view_reports"]', 'Service provider administrator'),
    ('Service Manager', 'manager', '["manage_participants", "manage_rosters", "view_reports"]', 'Manages participants and services'),
    ('Service Worker', 'worker', '["view_rosters", "add_case_notes", "view_participants"]', 'Direct service delivery'),
    ('Support Coordinator', 'coordinator', '["manage_funding", "manage_care_plans", "view_participants"]', 'Coordinates participant support'),
    ('Participant', 'participant', '["view_own_profile", "view_own_rosters", "communicate"]', 'Service recipient')
ON CONFLICT (role_name) DO NOTHING;

-- Insert default app settings
INSERT INTO public.app_settings (setting_key, setting_value) VALUES
    ('app_name', '"NDIS Management System"'),
    ('maintenance_mode', 'false'),
    ('default_timezone', '"Australia/Sydney"'),
    ('session_timeout', '3600'),
    ('password_policy', '{"min_length": 8, "require_uppercase": true, "require_number": true, "require_special": true}'),
    ('document_expiry_warning_days', '30'),
    ('roster_advance_days', '14'),
    ('invoice_due_days', '30'),
    ('conversation_max_history', '100'),
    ('conversation_cleanup_days', '365')
ON CONFLICT (setting_key) DO NOTHING;

-- Insert default system attributes
INSERT INTO public.system_attributes (attribute_type, attribute_value, display_order) VALUES
    -- Disability types
    ('disability_type', 'Intellectual Disability', 1),
    ('disability_type', 'Autism Spectrum Disorder', 2),
    ('disability_type', 'Physical Disability', 3),
    ('disability_type', 'Psychosocial Disability', 4),
    ('disability_type', 'Sensory Disability', 5),
    ('disability_type', 'Acquired Brain Injury', 6),
    -- Service types
    ('service_type', 'Personal Care', 1),
    ('service_type', 'Community Access', 2),
    ('service_type', 'Respite Care', 3),
    ('service_type', 'Supported Independent Living', 4),
    ('service_type', 'Transport', 5),
    -- Vaccination types
    ('vaccination_type', 'COVID-19', 1),
    ('vaccination_type', 'Influenza', 2),
    ('vaccination_type', 'Hepatitis B', 3),
    ('vaccination_type', 'Tetanus', 4),
    -- Relationship types
    ('relationship_type', 'Parent', 1),
    ('relationship_type', 'Sibling', 2),
    ('relationship_type', 'Spouse/Partner', 3),
    ('relationship_type', 'Child', 4),
    ('relationship_type', 'Friend', 5),
    ('relationship_type', 'Guardian', 6),
    ('relationship_type', 'Advocate', 7),
    -- Conversation types
    ('conversation_intent', 'data_query', 1),
    ('conversation_intent', 'general_conversation', 2),
    ('conversation_intent', 'help_request', 3),
    ('conversation_intent', 'support_request', 4)
ON CONFLICT (attribute_type, attribute_value) DO NOTHING;

-- ============================================
-- UTILITY FUNCTIONS WITH CONVERSATION SUPPORT
-- ============================================

-- Get comprehensive tenant statistics including conversations
CREATE OR REPLACE FUNCTION public.get_tenant_stats(p_tenant_id TEXT)
RETURNS TABLE (
    participant_count BIGINT,
    employee_count BIGINT,
    active_rosters BIGINT,
    pending_invoices BIGINT,
    open_incidents BIGINT,
    expired_documents BIGINT,
    active_conversations BIGINT,
    total_messages BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    EXECUTE format('
        SELECT 
            (SELECT COUNT(*) FROM %I.participants WHERE participant_status = ''active''),
            (SELECT COUNT(*) FROM %I.employees WHERE employment_status = ''active''),
            (SELECT COUNT(*) FROM %I.rosters WHERE service_date >= CURRENT_DATE AND roster_status = ''scheduled''),
            (SELECT COUNT(*) FROM %I.invoices WHERE status IN (''sent'', ''viewed'', ''overdue'')),
            (SELECT COUNT(*) FROM %I.incidents WHERE status IN (''open'', ''investigating'')),
            (SELECT COUNT(*) FROM %I.documents WHERE expiry_date < CURRENT_DATE AND document_status != ''expired''),
            (SELECT COUNT(*) FROM %I.conversation_sessions WHERE is_active = true),
            (SELECT COUNT(*) FROM %I.conversation_messages WHERE created_at >= CURRENT_DATE - INTERVAL ''30 days'')
    ', p_tenant_id, p_tenant_id, p_tenant_id, p_tenant_id, p_tenant_id, p_tenant_id, p_tenant_id, p_tenant_id);
END;
$$;

-- Get detailed conversation statistics
CREATE OR REPLACE FUNCTION public.get_conversation_stats(p_tenant_id TEXT, p_days_back INT DEFAULT 30)
RETURNS TABLE (
    total_sessions BIGINT,
    active_sessions BIGINT,
    total_messages BIGINT,
    daily_avg_messages NUMERIC,
    avg_session_duration INTERVAL,
    avg_response_time_ms NUMERIC,
    most_common_intents JSONB,
    user_satisfaction NUMERIC,
    session_quality NUMERIC
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    EXECUTE format('
        WITH session_stats AS (
            SELECT 
                COUNT(*) as total_sessions,
                COUNT(*) FILTER (WHERE is_active = true) as active_sessions,
                AVG(total_messages) as avg_messages_per_session,
                AVG(EXTRACT(EPOCH FROM (last_active_at - started_at))/60) as avg_duration_minutes
            FROM %I.conversation_sessions
            WHERE created_at >= NOW() - INTERVAL ''%s days''
        ),
        message_stats AS (
            SELECT 
                COUNT(*) as total_messages,
                COUNT(*) / GREATEST(%s, 1)::numeric as daily_avg_messages,
                AVG(processing_time_ms) as avg_response_time
            FROM %I.conversation_messages 
            WHERE created_at >= NOW() - INTERVAL ''%s days''
        ),
        intent_stats AS (
            SELECT jsonb_agg(
                jsonb_build_object(''intent'', intent_detected, ''count'', count)
                ORDER BY count DESC
            ) as common_intents
            FROM (
                SELECT intent_detected, COUNT(*) as count 
                FROM %I.conversation_messages 
                WHERE intent_detected IS NOT NULL 
                AND created_at >= NOW() - INTERVAL ''%s days''
                GROUP BY intent_detected 
                ORDER BY count DESC 
                LIMIT 10
            ) intent_counts
        ),
        quality_stats AS (
            SELECT 
                AVG(user_satisfaction_rating) as avg_satisfaction,
                AVG(session_quality_score) as avg_quality
            FROM %I.conversation_sessions
            WHERE user_satisfaction_rating IS NOT NULL
            AND created_at >= NOW() - INTERVAL ''%s days''
        )
        SELECT 
            s.total_sessions,
            s.active_sessions,
            m.total_messages,
            m.daily_avg_messages,
            (s.avg_duration_minutes * INTERVAL ''1 minute'')::INTERVAL,
            m.avg_response_time,
            COALESCE(i.common_intents, ''[]''::jsonb),
            q.avg_satisfaction,
            q.avg_quality
        FROM session_stats s
        CROSS JOIN message_stats m
        CROSS JOIN intent_stats i  
        CROSS JOIN quality_stats q
    ', p_tenant_id, p_days_back, p_days_back, p_tenant_id, p_days_back, 
       p_tenant_id, p_days_back, p_tenant_id, p_days_back);
END;
$$;

-- Archive old tenant data including conversations
CREATE OR REPLACE FUNCTION public.archive_tenant_data(p_tenant_id TEXT, p_before_date DATE)
RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
    -- Archive old rosters
    EXECUTE format('
        UPDATE %I.rosters 
        SET roster_status = ''completed'' 
        WHERE service_date < %L AND roster_status = ''scheduled''
    ', p_tenant_id, p_before_date);
    
    -- Archive old participants
    EXECUTE format('
        UPDATE %I.participants 
        SET participant_status = ''archived'' 
        WHERE participant_id IN (
            SELECT DISTINCT participant_id 
            FROM %I.rosters 
            WHERE service_date > %L
            HAVING MAX(service_date) < %L
        )
    ', p_tenant_id, p_tenant_id, p_before_date, p_before_date);
    
    -- Archive old conversation sessions
    EXECUTE format('
        UPDATE %I.conversation_sessions 
        SET is_archived = true, updated_at = NOW()
        WHERE is_active = false 
        AND last_active_at < %L
        AND is_archived = false
    ', p_tenant_id, p_before_date);
END;
$$;

-- Clean up old conversation data
CREATE OR REPLACE FUNCTION public.cleanup_old_conversations(p_tenant_id TEXT, p_archive_days INT DEFAULT 365, p_delete_days INT DEFAULT 1095)
RETURNS TABLE (
    archived_sessions INT,
    deleted_attachments INT,
    deleted_analytics INT
)
LANGUAGE plpgsql
AS $$
DECLARE
    archived_count INT;
    deleted_attachments_count INT;
    deleted_analytics_count INT;
BEGIN
    -- Archive old inactive sessions
    EXECUTE format('
        UPDATE %I.conversation_sessions 
        SET is_archived = true, updated_at = NOW()
        WHERE is_active = false 
        AND last_active_at < NOW() - INTERVAL ''%s days''
        AND is_archived = false
    ', p_tenant_id, p_archive_days);
    
    GET DIAGNOSTICS archived_count = ROW_COUNT;
    
    -- Delete old message attachments (but keep message records)
    EXECUTE format('
        DELETE FROM %I.message_attachments 
        WHERE attachment_id IN (
            SELECT ma.attachment_id 
            FROM %I.message_attachments ma
            JOIN %I.conversation_messages cm ON ma.message_id = cm.message_id
            JOIN %I.conversation_sessions cs ON cm.session_id = cs.session_id
            WHERE cs.is_archived = true 
            AND ma.uploaded_at < NOW() - INTERVAL ''%s days''
        )
    ', p_tenant_id, p_tenant_id, p_tenant_id, p_tenant_id, p_delete_days);
    
    GET DIAGNOSTICS deleted_attachments_count = ROW_COUNT;
    
    -- Delete very old analytics data
    EXECUTE format('
        DELETE FROM %I.conversation_analytics 
        WHERE date < CURRENT_DATE - INTERVAL ''%s days''
    ', p_tenant_id, p_delete_days);
    
    GET DIAGNOSTICS deleted_analytics_count = ROW_COUNT;
    
    RETURN QUERY SELECT archived_count, deleted_attachments_count, deleted_analytics_count;
END;
$$;

-- ============================================
-- NAME SYNCHRONIZATION TRIGGERS
-- ============================================

-- Trigger to sync full_name when users table is updated
CREATE OR REPLACE FUNCTION public.sync_employee_names()
RETURNS TRIGGER AS $$
BEGIN
    -- Update employees table when user names change
    UPDATE employees 
    SET full_name = NEW.first_name || ' ' || NEW.last_name
    WHERE user_id = NEW.user_id;
    
    -- Update participants table when user names change
    UPDATE participants 
    SET full_name = NEW.first_name || ' ' || NEW.last_name
    WHERE user_id = NEW.user_id;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger on users table
DROP TRIGGER IF EXISTS sync_names_trigger ON public.users;
CREATE TRIGGER sync_names_trigger
    AFTER UPDATE OF first_name, last_name ON public.users
    FOR EACH ROW 
    WHEN (OLD.first_name IS DISTINCT FROM NEW.first_name OR 
          OLD.last_name IS DISTINCT FROM NEW.last_name)
    EXECUTE FUNCTION public.sync_employee_names();

-- ============================================
-- SAMPLE TENANT CREATION (COMMENTED)
-- ============================================
-- Uncomment to create sample tenants with conversation support
-- SELECT public.create_tenant('tenant_001', 'Sunshine Care Services', 1000);
-- SELECT public.create_tenant('tenant_002', 'Harbor Support Group', 2000);

-- ============================================
-- USAGE INSTRUCTIONS
-- ============================================

-- To create a new tenant with full functionality (including conversations):
-- SELECT public.create_tenant('your_tenant_id', 'Your Tenant Name', 1000);

-- To get comprehensive statistics including conversations:
-- SELECT * FROM public.get_tenant_stats('your_tenant_id');

-- To get detailed conversation statistics:
-- SELECT * FROM public.get_conversation_stats('your_tenant_id', 30);

-- To cleanup old data including conversations:
-- SELECT * FROM public.cleanup_old_conversations('your_tenant_id', 365, 1095);

-- ============================================
-- END OF UNIFIED SCHEMA
-- ============================================