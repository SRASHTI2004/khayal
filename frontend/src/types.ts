export type TabId = "home" | "today" | "schedule" | "family" | "summary";

export interface UserProfile {
  id: number;
  name: string;
  age: number;
  preferred_language: "hi" | "en" | "hinglish";
  demo_clock_enabled: boolean;
  demo_time_iso: string | null;
  ai_enabled: boolean;
}

export interface Medicine {
  id: number;
  name: string;
  strength: string;
  dose: number;
  dose_unit: string;
  times: string[];
  spoken_times_hi: string[];
  spoken_times_en: string[];
  food_instruction: string;
  stock_count: number;
  days_left: number;
  low_stock: boolean;
  photo: string | null;
  aliases: string;
  active: boolean;
  created_at: string;
}

export interface DoseEvent {
  id: number;
  medicine_id: number;
  medicine_name: string;
  strength: string;
  dose: number;
  dose_unit: string;
  food_instruction: string;
  photo: string | null;
  dose_date: string;
  scheduled_time: string;
  spoken_time_hi: string;
  spoken_time_en: string;
  scheduled_at: string;
  status: "pending" | "due" | "snoozed" | "taken" | "skipped" | "missed";
  words_heard: string;
  confidence: number | null;
  reminder_attempt: number;
  louder_repeated: boolean;
  last_reminded_at: string | null;
  next_reminder_at: string | null;
  alert_sent: boolean;
  confirmed_at: string | null;
}

export interface FamilyContact {
  id: number;
  name: string;
  relation: string;
  phone: string;
  is_primary: boolean;
}

export interface FamilyOutboxItem {
  actionable: boolean;
  current_message: string | null;
  current_wa_link: string | null;
  id: number;
  recipient_name: string;
  recipient_phone: string;
  alert_type: string;
  medicine_name: string | null;
  message: string;
  wa_link: string;
  created_at: string;
}

export interface AuditLogItem {
  id: number;
  event_type: string;
  medicine_name: string | null;
  status: string | null;
  words_heard: string | null;
  reply_text: string | null;
  created_at: string;
}

export interface WeeklySummary {
  days: {date:string; elapsed:number; on_time:number}[];
  start_date: string;
  end_date: string;
  elapsed_count: number;
  total_scheduled: number;
  taken_on_time: number;
  taken_total: number;
  missed_count: number;
  skipped_count: number;
  pending_count: number;
  adherence_percent: number;
  refill_medicines: Medicine[];
  summary_text_hi: string;
  summary_text_en: string;
  spoken_summary_en: string;
  spoken_summary_hi: string;
  spoken_summary_hinglish: string;
}

export interface VoiceResponse {
  intent: string;
  reply_text: string;
  reply_lang: string;
  spoken_text: string;
  needs_confirmation: boolean;
  needs_repeat: boolean;
  show_noise_buttons: boolean;
  ask_strip_photo: boolean;
  offer_message_son: boolean;
  pending_setup: Record<string, unknown> | null;
  pending_disambiguation: Record<string, unknown> | null;
  candidates: string[];
  updated_language: UserProfile["preferred_language"] | null;
  active_dose_event: DoseEvent | null;
}

export interface TodayPayload {
  effective_now: string;
  events: DoseEvent[];
  newly_due: DoseEvent[];
  louder_repeats: DoseEvent[];
  repeat_reminders: DoseEvent[];
  family_alerts_count: number;
}
