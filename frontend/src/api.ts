import type {
  AuditLogItem,
  DoseEvent,
  FamilyContact,
  FamilyOutboxItem,
  Medicine,
  TodayPayload,
  UserProfile,
  VoiceResponse,
  WeeklySummary,
} from "./types";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getProfile: () => req<UserProfile>("/api/profile"),
  updateProfile: (data: Partial<UserProfile>) =>
    req<UserProfile>("/api/profile", { method: "PATCH", body: JSON.stringify(data) }),

  loadDemo: () => req<{ profile: string; medicines_count: number; demo_time_iso: string }>("/api/demo/load", { method: "POST" }),
  advanceDemoClock: (payload: { minutes?: number; set_iso?: string; enable?: boolean }) =>
    req<TodayPayload & { demo_time_iso: string; sunday_summary_sent: boolean; missed_dose_event_ids: number[] }>("/api/demo/clock", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getToday: () => req<TodayPayload>("/api/today"),
  actOnDose: (eventId: number, action: "taken" | "snooze" | "skip", words_heard = "") =>
    req<{ event: DoseEvent; message_hi: string; message_en: string; low_stock?: boolean }>(`/api/doses/${eventId}/action`, {
      method: "POST",
      body: JSON.stringify({ action, words_heard }),
    }),

  getMedicines: () => req<Medicine[]>("/api/medicines"),
  createMedicine: (data: {
    name: string;
    strength: string;
    dose: number;
    dose_unit?: string;
    times: string[];
    food_instruction: string;
    stock_count: number;
    photo?: string | null;
    aliases?: string;
  }) => req<Medicine>("/api/medicines", { method: "POST", body: JSON.stringify(data) }),
  updateMedicine: (id: number, data: Partial<Medicine>) =>
    req<Medicine>(`/api/medicines/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteMedicine: (id: number) => req<{ deleted: boolean }>(`/api/medicines/${id}`, { method: "DELETE" }),
  updateStock: (id: number, stock_count: number, words_heard = "") =>
    req<Medicine>(`/api/medicines/${id}/stock`, {
      method: "POST",
      body: JSON.stringify({ stock_count, words_heard }),
    }),

  getFamilyContact: () => req<FamilyContact | null>("/api/family/contact"),
  saveFamilyContact: (data: Omit<FamilyContact, "id">) =>
    req<FamilyContact>("/api/family/contact", { method: "PUT", body: JSON.stringify(data) }),
  getFamilyOutbox: () => req<FamilyOutboxItem[]>("/api/family/outbox"),
  getAuditLog: () => req<AuditLogItem[]>("/api/audit-log"),

  getWeeklySummary: () => req<WeeklySummary>("/api/summary/weekly"),
  sendSundaySummary: () => req<FamilyOutboxItem>("/api/summary/weekly/send-sunday", { method: "POST" }),

  processVoice: (payload: {
    transcript: string;
    confidence?: number;
    active_dose_event_id?: number;
    preferred_language?: UserProfile["preferred_language"];
    pending_setup?: Record<string, unknown> | null;
    pending_disambiguation?: Record<string, unknown> | null;
  }) => req<VoiceResponse>("/api/voice/process", { method: "POST", body: JSON.stringify(payload), signal: AbortSignal.timeout(12000) }),
};
