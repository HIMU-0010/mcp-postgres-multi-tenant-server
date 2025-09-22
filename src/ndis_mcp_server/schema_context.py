"""
Enhanced schema context provider for NDIS database.
Provides comprehensive database context to help LLMs generate accurate SQL queries.
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class NDISSchemaContext:
    """Provides comprehensive NDIS database schema context and examples."""
    
    @staticmethod
    def get_schema_overview(tenant_id: str) -> str:
        """Get comprehensive schema overview with business context."""
        return f"""
NDIS Database Schema Overview for {tenant_id}
=============================================

CONVERSATION MANAGEMENT (AI CHATBOT SUPPORT):
• {tenant_id}.conversation_sessions - AI chat session tracking
  - session_id (PK), user_id, session_name, session_type
  - started_at, last_active_at, ended_at, total_messages
  - session_type: 'chat', 'support', 'emergency', 'consultation'
  - is_active, is_archived, session_summary, priority

• {tenant_id}.conversation_messages - Individual chat messages
  - message_id (PK), session_id (FK), message_type, content
  - message_type: 'user', 'assistant', 'system', 'error', 'info'
  - intent_detected, confidence_score, sentiment_score
  - sql_generated, tools_used, agent_reasoning, processing_time_ms
  - user_context, system_context, response_rating

• {tenant_id}.message_attachments - File attachments in conversations
  - attachment_id (PK), message_id (FK), file_name, file_type
  - file_size, file_path, mime_type, processing_status

• {tenant_id}.conversation_participants - Multi-user conversation support
  - participant_id (PK), session_id (FK), user_id, participant_type
  - role, display_name, joined_at, is_active, permissions

• {tenant_id}.conversation_analytics - Session analytics and metrics
  - analytics_id (PK), session_id (FK), date, hour_of_day
  - total_messages, avg_response_time_ms, user_satisfaction_rating
  - intents_detected, tools_usage, errors_count

CORE TABLES & RELATIONSHIPS:

PARTICIPANTS & STAFF:
• {tenant_id}.participants - NDIS participant profiles
  - participant_id (PK), full_name, date_of_birth, ndis_number
  - participant_status: 'prospective', 'active', 'inactive', 'archived'
  - contact_phone, contact_email, emergency_contact_name
  - primary_disability, disability_type, support_level
  - cultural_requirements, communication_preferences

• {tenant_id}.employees - Staff members  
  - employee_id (PK), full_name, position, employment_status
  - user_id (FK to public.users), pay_rate, qualifications
  - employment_status: 'active', 'inactive', 'terminated', 'on_leave'
  - employment_contract_type: 'full_time', 'part_time', 'casual', 'contract'

• {tenant_id}.rosters - Service schedules (MAIN SCHEDULING TABLE)
  - roster_id (PK), service_date, start_time, end_time
  - participant_id (FK), employee_id (FK), staff_name
  - service_type, service_category, roster_status
  - duration_hours, cancellation_reason, notes
  - roster_status: 'scheduled', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show'
  - is_recurring, recurrence_pattern, is_group_support, transport_required

REFERRALS & INTAKE:
• {tenant_id}.referrals - Prospective participant referrals
  - referral_id (PK), referral_date, referral_source, participant_name
  - status: 'new', 'contacted', 'assessing', 'accepted', 'rejected', 'waitlist'
  - urgency, assigned_to, converted_participant_id

• {tenant_id}.quotations - Service quotes and pricing
  - quotation_id (PK), participant_id, quotation_date, services
  - status: 'draft', 'sent', 'accepted', 'rejected', 'expired'

HR MANAGEMENT:
• {tenant_id}.candidates - Job applicant tracking
  - candidate_id (PK), application_status, position_applied
  - application_status: 'applied', 'screening', 'interview', 'assessment', 'hired', 'rejected'

• {tenant_id}.training_programs - Training course definitions
• {tenant_id}.training_sessions - Scheduled training instances
• {tenant_id}.training_attendance - Employee training records
• {tenant_id}.worklogs - Daily work records with time tracking

SERVICE DELIVERY:
• {tenant_id}.case_notes - Daily service documentation
• {tenant_id}.care_plans - Participant care objectives and strategies
• {tenant_id}.goals - SMART goals with progress tracking
• {tenant_id}.risk_assessments - Safety assessments and mitigation

HEALTH & MEDICATION:
• {tenant_id}.medications - Prescription management
• {tenant_id}.medication_administration - Administration records
• {tenant_id}.vaccinations - Health compliance tracking

PARTICIPANT DETAILS:
• {tenant_id}.participant_preferences - Likes, dislikes, allergies, cultural needs
• {tenant_id}.participant_disabilities - Detailed disability information
• {tenant_id}.participant_relationships - Family, guardians, decision makers

FINANCIAL:
• {tenant_id}.funding - NDIS plan budgets and spending tracking
• {tenant_id}.invoices - Service billing and accounts receivable
• {tenant_id}.invoice_payments - Payment reconciliation

QUALITY & SAFETY:
• {tenant_id}.incidents - Incident reports with investigation tracking
• {tenant_id}.complaints - Formal complaints and resolution
• {tenant_id}.feedback - Satisfaction ratings and feedback
• {tenant_id}.tickets - Internal issue tracking and task management

PROPERTY & FLEET:
• {tenant_id}.homes - SIL/SDA accommodation properties
• {tenant_id}.rooms - Individual room allocations within properties
• {tenant_id}.home_maintenance - Property maintenance tracking
• {tenant_id}.vehicles - Fleet management and assignments
• {tenant_id}.vehicle_maintenance - Service history and maintenance
• {tenant_id}.vehicle_usage - Trip logs with odometer readings

DOCUMENT MANAGEMENT:
• {tenant_id}.documents - File metadata for compliance documents
• {tenant_id}.document_versions - Document version control

REGIONAL MANAGEMENT:
• {tenant_id}.regions - Hierarchical geographical regions
• {tenant_id}.region_assignments - Entity assignment to regions
"""

    @staticmethod
    def get_common_queries(tenant_id: str) -> str:
        """Get common query patterns with correct syntax."""
        return f"""
COMMON QUERY PATTERNS & CORRECT SYNTAX:

CONVERSATION MANAGEMENT QUERIES:

ACTIVE CHAT SESSIONS:
SELECT cs.session_id, cs.session_name, cs.session_type, cs.priority,
       cs.started_at, cs.last_active_at, cs.total_messages,
       u.first_name || ' ' || u.last_name as user_name
FROM {tenant_id}.conversation_sessions cs
JOIN public.users u ON cs.user_id = u.user_id
WHERE cs.is_active = true
ORDER BY cs.last_active_at DESC

RECENT CONVERSATION MESSAGES:
SELECT cm.message_id, cm.message_type, cm.content, cm.timestamp,
       cm.intent_detected, cm.confidence_score, cm.processing_time_ms,
       cs.session_name
FROM {tenant_id}.conversation_messages cm
JOIN {tenant_id}.conversation_sessions cs ON cm.session_id = cs.session_id
WHERE cm.timestamp >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY cm.timestamp DESC
LIMIT 50

CONVERSATION ANALYTICS SUMMARY:
SELECT ca.date, SUM(ca.total_messages) as daily_messages,
       AVG(ca.avg_response_time_ms) as avg_response_time,
       AVG(ca.user_satisfaction_rating) as avg_satisfaction
FROM {tenant_id}.conversation_analytics ca
WHERE ca.date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY ca.date
ORDER BY ca.date DESC

CORE BUSINESS QUERIES:

TODAY'S ROSTER (Most Common Query):
SELECT r.roster_id, r.staff_name, e.position, p.full_name as participant_name,
       r.service_type, r.start_time, r.end_time, r.roster_status
FROM {tenant_id}.rosters r
LEFT JOIN {tenant_id}.employees e ON r.employee_id = e.employee_id
JOIN {tenant_id}.participants p ON r.participant_id = p.participant_id
WHERE r.service_date = CURRENT_DATE
ORDER BY r.start_time, r.staff_name

IMPORTANT: Use 'service_date' NOT 'date' in rosters table!

ACTIVE PARTICIPANTS WITH STATUS:
SELECT participant_id, full_name, ndis_number, contact_phone, 
       participant_status, primary_disability, support_level
FROM {tenant_id}.participants
WHERE participant_status = 'active'
ORDER BY full_name

REFERRAL PIPELINE:
SELECT r.referral_id, r.participant_name, r.referral_date, r.referral_source,
       r.status, r.urgency, r.assigned_to
FROM {tenant_id}.referrals r
WHERE r.status IN ('new', 'contacted', 'assessing')
ORDER BY r.referral_date DESC, r.urgency DESC

SERVICE SUMMARY (Last 30 Days):
SELECT service_type, COUNT(*) as service_count,
       COUNT(DISTINCT participant_id) as unique_participants,
       SUM(duration_hours) as total_hours
FROM {tenant_id}.rosters
WHERE service_date >= CURRENT_DATE - INTERVAL '30 days'
  AND roster_status = 'completed'
GROUP BY service_type
ORDER BY service_count DESC

UPCOMING SERVICES:
SELECT r.service_date, r.start_time, r.staff_name, p.full_name,
       r.service_type, r.roster_status, r.transport_required
FROM {tenant_id}.rosters r
JOIN {tenant_id}.participants p ON r.participant_id = p.participant_id
WHERE r.service_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
  AND r.roster_status IN ('scheduled', 'confirmed')
ORDER BY r.service_date, r.start_time

CANCELLED SERVICES:
SELECT r.service_date, r.staff_name, p.full_name, r.service_type,
       r.cancellation_reason, r.updated_at
FROM {tenant_id}.rosters r
JOIN {tenant_id}.participants p ON r.participant_id = p.participant_id
WHERE r.roster_status = 'cancelled'
  AND r.service_date >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY r.service_date DESC

PARTICIPANT MEDICATIONS:
SELECT p.full_name, m.medication_name, m.medication_type,
       m.dosage, m.frequency, m.start_date, m.end_date
FROM {tenant_id}.participants p
JOIN {tenant_id}.medications m ON p.participant_id = m.participant_id
WHERE p.participant_status = 'active'
  AND (m.end_date IS NULL OR m.end_date > CURRENT_DATE)
ORDER BY p.full_name, m.medication_name

INCIDENT REPORTS (Recent):
SELECT i.incident_number, i.incident_date, i.incident_type, i.severity,
       p.full_name as participant_name, i.status, i.ndis_reportable
FROM {tenant_id}.incidents i
LEFT JOIN {tenant_id}.participants p ON i.participant_id = p.participant_id
WHERE i.incident_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY i.incident_date DESC, i.severity DESC

FUNDING UTILIZATION:
SELECT p.full_name, f.funding_source, f.total_amount, f.spent_amount,
       f.remaining_amount, f.start_date, f.end_date
FROM {tenant_id}.funding f
JOIN {tenant_id}.participants p ON f.participant_id = p.participant_id
WHERE f.status = 'active'
  AND f.end_date > CURRENT_DATE
ORDER BY f.remaining_amount ASC
"""

    @staticmethod
    def get_key_relationships(tenant_id: str) -> str:
        """Get key table relationships and foreign keys."""
        return f"""
KEY TABLE RELATIONSHIPS:

CONVERSATION MANAGEMENT RELATIONSHIPS:
• conversation_messages.session_id → conversation_sessions.session_id
• conversation_sessions.user_id → public.users.user_id
• message_attachments.message_id → conversation_messages.message_id
• conversation_participants.session_id → conversation_sessions.session_id
• conversation_participants.user_id → public.users.user_id
• conversation_analytics.session_id → conversation_sessions.session_id

PRIMARY BUSINESS RELATIONSHIPS:
• rosters.participant_id → participants.participant_id
• rosters.employee_id → employees.employee_id
• participants.user_id → public.users.user_id (optional portal access)
• employees.user_id → public.users.user_id (required)

REFERRAL & INTAKE RELATIONSHIPS:
• referrals.converted_participant_id → participants.participant_id
• quotations.participant_id → participants.participant_id
• quotations.referral_id → referrals.referral_id
• candidates.converted_employee_id → employees.employee_id

SERVICE DELIVERY RELATIONSHIPS:
• funding.participant_id → participants.participant_id
• care_plans.participant_id → participants.participant_id
• case_notes.participant_id → participants.participant_id
• case_notes.roster_id → rosters.roster_id (optional)
• medications.participant_id → participants.participant_id
• medication_administration.medication_id → medications.medication_id
• medication_administration.participant_id → participants.participant_id
• goals.participant_id → participants.participant_id
• goals.care_plan_id → care_plans.care_plan_id
• risk_assessments.participant_id → participants.participant_id

HR & TRAINING RELATIONSHIPS:
• training_sessions.program_id → training_programs.program_id
• training_attendance.session_id → training_sessions.session_id
• training_attendance.employee_id → employees.employee_id
• worklogs.employee_id → employees.employee_id
• worklogs.roster_id → rosters.roster_id

PARTICIPANT DETAIL RELATIONSHIPS:
• participant_preferences.participant_id → participants.participant_id
• participant_disabilities.participant_id → participants.participant_id
• participant_relationships.participant_id → participants.participant_id
• participant_relationships.related_participant_id → participants.participant_id
• vaccinations.participant_id → participants.participant_id (optional)
• vaccinations.employee_id → employees.employee_id (optional)

OPERATIONAL RELATIONSHIPS:
• invoices.participant_id → participants.participant_id
• invoice_payments.invoice_id → invoices.invoice_id
• incidents.participant_id → participants.participant_id (optional)
• incidents.employee_id → employees.employee_id (optional)
• incidents.vehicle_id → vehicles.vehicle_id (optional)
• complaints.participant_id → participants.participant_id (optional)
• feedback.participant_id → participants.participant_id (optional)
• feedback.employee_id → employees.employee_id (optional)
• tickets.related_to_id → [various entity types] (polymorphic)

PROPERTY & FLEET RELATIONSHIPS:
• rooms.home_id → homes.home_id
• rooms.participant_id → participants.participant_id
• home_maintenance.home_id → homes.home_id
• home_maintenance.room_id → rooms.room_id
• vehicles.assigned_driver_id → employees.employee_id
• vehicle_maintenance.vehicle_id → vehicles.vehicle_id
• vehicle_usage.vehicle_id → vehicles.vehicle_id
• vehicle_usage.driver_id → employees.employee_id
• vehicle_usage.participant_id → participants.participant_id
• vehicle_usage.roster_id → rosters.roster_id

DOCUMENT MANAGEMENT RELATIONSHIPS:
• documents.entity_id → [participants, employees, homes, vehicles] (polymorphic)
• document_versions.document_id → documents.document_id

REGIONAL RELATIONSHIPS:
• regions.parent_region_id → regions.region_id (self-referential)
• region_assignments.region_id → regions.region_id
• region_assignments.entity_id → [participants, employees, homes] (polymorphic)

IMPORTANT JOIN PATTERNS:
• Always JOIN participants for participant names
• LEFT JOIN employees for staff details (roster might not have assigned staff)
• JOIN public.users for user profile information in conversations
• Use participant_status = 'active' to filter active participants
• Use roster_status for service filtering ('scheduled', 'completed', etc.)
• Use is_active = true for active conversation sessions
• Use message_type for filtering conversation messages by type
"""

    @staticmethod
    def get_important_notes(tenant_id: str) -> str:
        """Get critical notes for query generation."""
        return f"""
CRITICAL QUERY GENERATION NOTES:

COMMON MISTAKES TO AVOID:
• DON'T use 'date' - use 'service_date' in rosters table
• DON'T use 'tenant_id' as a column - it's the schema prefix
• DON'T forget to prefix tables with {tenant_id}.
• DON'T use 'roster' - table name is 'rosters' (plural)
• DON'T use 'participant' - table name is 'participants' (plural)
• DON'T confuse conversation_participants with NDIS participants

CORRECT PATTERNS:
• Table prefix: {tenant_id}.table_name (e.g., {tenant_id}.participants)
• Date filtering: WHERE service_date = CURRENT_DATE
• Time filtering: WHERE timestamp >= CURRENT_DATE for conversations
• Status filtering: WHERE participant_status = 'active'
• Session filtering: WHERE is_active = true for conversations
• Time ranges: WHERE service_date BETWEEN date1 AND date2

KEY STATUS VALUES:
• participant_status: 'prospective', 'active', 'inactive', 'archived'
• roster_status: 'scheduled', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show'
• employment_status: 'active', 'inactive', 'terminated', 'on_leave'
• session_type: 'chat', 'support', 'emergency', 'consultation'
• message_type: 'user', 'assistant', 'system', 'error', 'info', 'debug'
• referral_status: 'new', 'contacted', 'assessing', 'accepted', 'rejected', 'waitlist'
• incident_severity: 'minor', 'moderate', 'severe', 'critical'
• ticket_status: 'open', 'assigned', 'in_progress', 'resolved', 'closed'

CONVERSATION MANAGEMENT SPECIFICS:
• Use 'timestamp' NOT 'created_at' in conversation_messages for time filtering
• Join conversation_sessions with public.users for user information
• Use session_id to link messages to sessions
• Filter active sessions with is_active = true
• Use message_type to filter by user/assistant/system messages
• processing_time_ms shows AI response performance

ENHANCED TABLE FEATURES:
• participants now includes support_level, cultural_requirements
• rosters includes transport_required, is_group_support, recurrence_pattern
• employees includes employment_contract_type (full_time, part_time, casual, contract)
• All status enums are expanded with additional values
• Comprehensive audit logging via triggers on all tables

PERFORMANCE TIPS:
• Use indexes on participant_id, employee_id, service_date
• Use indexes on session_id, timestamp for conversation queries
• Limit date ranges for large queries
• Use LIMIT for exploratory queries
• Consider using conversation_analytics for aggregated data

QUERY EXAMPLES FOR CONTEXT:
• "Today's roster" → Use service_date = CURRENT_DATE
• "Active participants" → Use participant_status = 'active'
• "Completed services" → Use roster_status = 'completed'
• "Recent conversations" → Use timestamp >= CURRENT_DATE - INTERVAL '7 days'
• "Active chat sessions" → Use is_active = true
• "AI response times" → Use processing_time_ms and message_type = 'assistant'

BUSINESS CONTEXT:
• Participants are NDIS clients receiving disability support services
• Employees are support workers, coordinators, and staff providing services
• Rosters are the scheduled/delivered services with enhanced group and transport support
• Conversations track AI chatbot interactions for support and data queries
• Each tenant is a separate NDIS service provider organization
• Referrals track prospective participants through the intake process
• The system supports complex scenarios like group services, transport, recurring schedules
• Comprehensive compliance tracking through incidents, complaints, and documentation
"""

    @staticmethod
    def get_full_context(tenant_id: str) -> str:
        """Get complete comprehensive context."""
        return "\n\n".join([
            NDISSchemaContext.get_schema_overview(tenant_id),
            NDISSchemaContext.get_common_queries(tenant_id),
            NDISSchemaContext.get_key_relationships(tenant_id),
            NDISSchemaContext.get_important_notes(tenant_id)
        ])

    @staticmethod
    def get_context_by_type(tenant_id: str, schema_type: str = "overview") -> str:
        """Get context based on requested type."""
        if schema_type == "overview":
            return NDISSchemaContext.get_schema_overview(tenant_id)
        elif schema_type == "examples":
            return NDISSchemaContext.get_common_queries(tenant_id)
        elif schema_type == "relationships":
            return NDISSchemaContext.get_key_relationships(tenant_id)
        elif schema_type == "notes":
            return NDISSchemaContext.get_important_notes(tenant_id)
        elif schema_type == "full":
            return NDISSchemaContext.get_full_context(tenant_id)
        else:
            return NDISSchemaContext.get_schema_overview(tenant_id)