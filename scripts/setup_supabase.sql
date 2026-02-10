-- Voice to Money - Supabase Database Schema
-- Run this in the Supabase SQL Editor

-- ============================================================
-- USERS
-- ============================================================
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone_number VARCHAR(20) NOT NULL UNIQUE,
    whatsapp_id VARCHAR(20),
    profile_name VARCHAR(255),
    country_code VARCHAR(5),
    campaign_source VARCHAR(255),
    ctwa_click_id VARCHAR(255),
    referral_ad_id VARCHAR(255),
    referral_headline TEXT,
    first_contact_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_active_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_phone ON users(phone_number);
CREATE INDEX idx_users_ctwa ON users(ctwa_click_id) WHERE ctwa_click_id IS NOT NULL;

-- ============================================================
-- CONVERSATIONS
-- ============================================================
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    state VARCHAR(50) NOT NULL DEFAULT 'GREETING',
    previous_state VARCHAR(50),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    idle_reminder_sent BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_conversations_user ON conversations(user_id);
CREATE INDEX idx_conversations_active ON conversations(user_id, is_active) WHERE is_active = TRUE;

-- ============================================================
-- MESSAGES
-- ============================================================
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    direction VARCHAR(10) NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    message_type VARCHAR(20) NOT NULL DEFAULT 'text'
        CHECK (message_type IN ('text', 'voice_note', 'image', 'document', 'system')),
    body TEXT,
    twilio_sid VARCHAR(50),
    media_url TEXT,
    media_content_type VARCHAR(100),
    profile_name VARCHAR(255),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_timestamp ON messages(conversation_id, timestamp);

-- ============================================================
-- VOICE NOTES
-- ============================================================
CREATE TABLE voice_notes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    storage_bucket VARCHAR(100) NOT NULL DEFAULT 'voice-notes',
    original_url TEXT,
    file_size_bytes INTEGER,
    duration_seconds FLOAT,
    mime_type VARCHAR(50) DEFAULT 'audio/ogg',
    transcription_text TEXT,
    transcription_provider VARCHAR(50),
    transcription_language VARCHAR(10),
    transcription_confidence FLOAT,
    transcribed_at TIMESTAMPTZ,
    processing_status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (processing_status IN ('pending', 'downloading', 'transcribing', 'analyzing', 'completed', 'failed')),
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_voice_notes_user ON voice_notes(user_id);
CREATE INDEX idx_voice_notes_status ON voice_notes(processing_status);

-- ============================================================
-- LOAN APPLICATIONS
-- ============================================================
CREATE TABLE loan_applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    voice_note_id UUID REFERENCES voice_notes(id),

    -- Extracted structured data
    applicant_name VARCHAR(255),
    occupation VARCHAR(255),
    occupation_detail TEXT,
    amount_requested DECIMAL(12,2),
    amount_currency VARCHAR(3) DEFAULT 'MXN',
    loan_purpose TEXT,
    loan_purpose_category VARCHAR(50),
    repayment_plan TEXT,
    repayment_period_days INTEGER,
    monthly_income_estimate DECIMAL(12,2),

    -- AI analysis metadata
    ai_provider VARCHAR(50),
    ai_model VARCHAR(100),
    ai_raw_response JSONB,
    ai_confidence_score FLOAT,
    ai_flags JSONB,
    missing_fields TEXT[],

    -- Application status
    status VARCHAR(30) NOT NULL DEFAULT 'pending_review'
        CHECK (status IN (
            'pending_review',
            'info_incomplete',
            'approved',
            'rejected',
            'disbursed'
        )),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_loan_applications_user ON loan_applications(user_id);
CREATE INDEX idx_loan_applications_status ON loan_applications(status);

-- ============================================================
-- ROW LEVEL SECURITY
-- ============================================================
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE loan_applications ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Service role full access" ON users FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role full access" ON conversations FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role full access" ON messages FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role full access" ON voice_notes FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role full access" ON loan_applications FOR ALL USING (auth.role() = 'service_role');

-- ============================================================
-- UPDATED_AT TRIGGER
-- ============================================================
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER conversations_updated_at BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER voice_notes_updated_at BEFORE UPDATE ON voice_notes
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER loan_applications_updated_at BEFORE UPDATE ON loan_applications
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
