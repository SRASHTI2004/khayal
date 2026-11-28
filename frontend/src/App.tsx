import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { BottomNav } from "./components/BottomNav";
import { ReminderModal } from "./components/ReminderModal";
import { StripCameraModal } from "./components/StripCameraModal";
import { TopBar } from "./components/TopBar";
import { FamilyScreen } from "./screens/FamilyScreen";
import { HomeScreen } from "./screens/HomeScreen";
import { ScheduleScreen } from "./screens/ScheduleScreen";
import { TodayScreen } from "./screens/TodayScreen";
import { WeeklySummaryScreen } from "./screens/WeeklySummaryScreen";
import type {
  AuditLogItem,
  DoseEvent,
  FamilyContact,
  FamilyOutboxItem,
  Medicine,
  TabId,
  UserProfile,
  VoiceResponse,
  WeeklySummary,
} from "./types";
import { playGentleChime, speakText, startVoiceCapture } from "./utils/speech";

export function App() {
  const [tab, setTab] = useState<TabId>("home");
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [effectiveNow, setEffectiveNow] = useState<string>("");
  const [todayEvents, setTodayEvents] = useState<DoseEvent[]>([]);
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [contact, setContact] = useState<FamilyContact | null>(null);
  const [outbox, setOutbox] = useState<FamilyOutboxItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [summary, setSummary] = useState<WeeklySummary | null>(null);

  const [error, setError] = useState("");
  const [confidence, setConfidence] = useState<number | null>(null);
  const reportError = () => setError("जानकारी अपडेट नहीं हुई • Could not update Khayal. Check the connection and retry.");
  const [listening, setListening] = useState(false);
  const stopListeningRef = useRef<(() => void) | null>(null);
  const [lastHeard, setLastHeard] = useState("");
  const [lastResponse, setLastResponse] = useState<VoiceResponse | null>(null);
  const [pendingSetup, setPendingSetup] = useState<Record<string, unknown> | null>(null);
  const [pendingDisambiguation, setPendingDisambiguation] = useState<Record<string, unknown> | null>(null);

  const [modalEvent, setModalEvent] = useState<DoseEvent | null>(null);
  const [modalLouder, setModalLouder] = useState(false);

  const [cameraTarget, setCameraTarget] = useState<{ medicineId?: number; medicineName: string } | null>(null);
  const [demoRunning, setDemoRunning] = useState(false);
  const [demoStepLabel, setDemoStepLabel] = useState("");
  const demoTimersRef = useRef<number[]>([]);
  const knownDoseStatesRef = useRef<Map<number, { status: string; attempt: number; louder: boolean }>>(new Map());

  const clearDemoTimers = useCallback(() => {
    demoTimersRef.current.forEach((id) => window.clearTimeout(id));
    demoTimersRef.current = [];
    setDemoRunning(false);
  }, []);

  const announceReminder = useCallback(
    (ev: DoseEvent, louder = false) => {
      playGentleChime();
      const lang = profile?.preferred_language === "en" ? "en" : "hi";
      const text =
        lang === "en"
          ? `Namaste, it is time for ${ev.medicine_name} ${ev.strength}, ${ev.food_instruction}.`
          : `Namaste, ${ev.medicine_name} ${ev.strength} ki dawai ka samay ho gaya hai, ${ev.food_instruction}.`;
      window.setTimeout(() => speakText(text, lang, { louder }), 550);
      setModalEvent(ev);
      setModalLouder(louder);
    },
    [profile?.preferred_language]
  );

  const refreshAll = useCallback(async () => {
    const [prof, today, meds, famContact, famOutbox, logs, sum] = await Promise.all([
      api.getProfile(),
      api.getToday(),
      api.getMedicines(),
      api.getFamilyContact(),
      api.getFamilyOutbox(),
      api.getAuditLog(),
      api.getWeeklySummary(),
    ]);
    setError("");
    setProfile(prof);
    setEffectiveNow(today.effective_now);
    setTodayEvents(today.events);
    setMedicines(meds);
    setContact(famContact);
    setOutbox(famOutbox);
    setAuditLogs(logs);
    setSummary(sum);
  }, []);

  useEffect(() => {
    refreshAll().catch(reportError);
    return () => clearDemoTimers();
  }, [refreshAll, clearDemoTimers]);

  useEffect(() => {
    let stopped = false;
    let inFlight = false;
    const pollToday = async () => {
      if (stopped || inFlight) return;
      inFlight = true;
      try {
        const today = await api.getToday();
        if (stopped) return;
        const previous = knownDoseStatesRef.current;
        const changedToDue = today.events.find((event) => {
          const was = previous.get(event.id);
          return event.status === "due" &&
            (was === undefined || was.status !== "due" || event.reminder_attempt > was.attempt ||
              (event.louder_repeated && !was.louder));
        });
        knownDoseStatesRef.current = new Map(today.events.map((event) => [
          event.id,
          { status: event.status, attempt: event.reminder_attempt, louder: event.louder_repeated },
        ]));
        setEffectiveNow(today.effective_now);
        setTodayEvents(today.events);
        if (changedToDue && !modalEvent) announceReminder(changedToDue, changedToDue.louder_repeated);
      } catch (error) {
        console.error("Unable to refresh today's reminders", error);
      } finally {
        inFlight = false;
      }
    };
    void pollToday();
    const timer = window.setInterval(pollToday, 10000);
    return () => {
      stopped = true;
      window.clearInterval(timer);
    };
  }, [announceReminder, modalEvent]);

  const dueEvents = todayEvents.filter((e) => e.status === "due" || e.status === "snoozed");
  const activeDueEvent = dueEvents.find((e) => e.id === lastResponse?.active_dose_event?.id)
    ?? (dueEvents.length === 1 ? dueEvents[0] : null);

  const handleVoiceTranscript = useCallback(
    async (transcript: string, confidence = 0.9) => {
      if (transcript === "__REPLAY_SPOKEN__" && lastResponse) {
        speakText(lastResponse.spoken_text, lastResponse.reply_lang);
        return;
      }
      setLastHeard(transcript);
      setConfidence(confidence);
      const res = await api.processVoice({
        transcript,
        confidence,
        active_dose_event_id: modalEvent?.id,
        pending_setup: pendingSetup,
        pending_disambiguation: pendingDisambiguation,
      });
      setLastResponse(res);
      setPendingSetup(res.pending_setup);
      setPendingDisambiguation(res.pending_disambiguation);
      speakText(res.spoken_text, res.reply_lang);

      if (res.intent === "dose_taken" || res.intent === "dose_snooze" || res.intent === "dose_skip") {
        clearDemoTimers();
        setModalEvent(null);
      }
      await refreshAll();
    },
    [clearDemoTimers, lastResponse, modalEvent?.id, pendingDisambiguation, pendingSetup, refreshAll]
  );

  const handleMicTap = () => {
    if (listening) {
      stopListeningRef.current?.();
      setListening(false);
      return;
    }
    setListening(true);
    setLastHeard("");
    setConfidence(null);
    const lang = profile?.preferred_language || "hi";
    stopListeningRef.current = startVoiceCapture(
      lang,
      (transcript, confidence) => {
        setListening(false);
        handleVoiceTranscript(transcript, confidence).catch(reportError);
      },
      (err) => {
        setListening(false);
        if (err === "not_supported") {
          speakText(
            "Browser microphone is not supported here. Please use the text box below.",
            lang === "en" ? "en" : "hi"
          );
        } else {
          handleVoiceTranscript("", 0.2).catch(reportError);
        }
      },
      setLastHeard
    );
  };

  const handleDoseAction = async (
    eventId: number,
    action: "taken" | "snooze" | "skip",
    words = ""
  ) => {
    clearDemoTimers();
    const res = await api.actOnDose(eventId, action, words);
    setModalEvent(null);
    const lang = profile?.preferred_language === "en" ? "en" : "hi";
    const msg = lang === "en" ? res.message_en : res.message_hi;
    speakText(msg, lang);
    setLastResponse({
      intent: `dose_${action}`,
      reply_text: msg,
      reply_lang: lang,
      spoken_text: msg,
      needs_confirmation: false,
      needs_repeat: false,
      show_noise_buttons: false,
      ask_strip_photo: false,
      offer_message_son: action === "skip",
      pending_setup: null,
      pending_disambiguation:
        action === "skip"
          ? { type: "offer_message_son", question: `Skipped ${res.event.medicine_name}` }
          : null,
      candidates: [],
      updated_language: null,
      active_dose_event: res.event,
    });
    if (action === "skip") {
      setPendingDisambiguation({
        type: "offer_message_son",
        question: `Skipped ${res.event.medicine_name}`,
      });
    }
    await refreshAll();
  };

  const handleLoadDemo = async () => {
    clearDemoTimers();
    setModalEvent(null);
    setPendingSetup(null);
    setPendingDisambiguation(null);
    await api.loadDemo();
    knownDoseStatesRef.current.clear();
    await refreshAll();
    const msg =
      "Kamla ji (72) ka demo data load ho gaya hai: Telma 40, Metformin 500, Thyronorm 50 aur Ecosprin 75.";
    speakText(msg, "hi");
    setLastResponse({
      intent: "demo_loaded",
      reply_text: msg,
      reply_lang: "hi",
      spoken_text: msg,
      needs_confirmation: false,
      needs_repeat: false,
      show_noise_buttons: false,
      ask_strip_photo: false,
      offer_message_son: false,
      pending_setup: null,
      pending_disambiguation: null,
      candidates: [],
      updated_language: null,
      active_dose_event: null,
    });
  };

  const handleAdvanceClock = async (minutes: number) => {
    const res = await api.advanceDemoClock({ minutes });
    setEffectiveNow(res.demo_time_iso);
    if (res.louder_repeats.length > 0) {
      announceReminder(res.louder_repeats[0], true);
    } else if (res.repeat_reminders.length > 0) {
      announceReminder(res.repeat_reminders[0], false);
    } else if (res.newly_due.length > 0) {
      announceReminder(res.newly_due[0], false);
    }
    if (res.family_alerts_count > 0) {
      setModalEvent(null);
      speakText("Family Outbox mein reminder save ho gaya hai.", "hi");
    }
    await refreshAll();
  };

  const handleJumpSunday = async () => {
    const now = new Date(effectiveNow || Date.now());
    const daysUntilSunday = (7 - now.getDay()) % 7 || 7;
    now.setDate(now.getDate() + daysUntilSunday);
    now.setHours(10, 0, 0, 0);
    await api.advanceDemoClock({ set_iso: now.toISOString().slice(0, 19) });
    await refreshAll();
    setTab("summary");
    speakText("Ravivaar ki weekly summary parivar ke outbox mein bhej di gayi hai.", "hi");
  };

  const handleRunOneMinuteDemo = async () => {
    clearDemoTimers();
    await api.loadDemo();
    knownDoseStatesRef.current.clear();
    await refreshAll();
    setDemoRunning(true);
    setDemoStepLabel("Step 1/6: 08:00 AM — Initial Reminder + Gentle Chime");

    // Step 1 (0s): +1m -> 08:00 Telma 40 due
    await handleAdvanceClock(1);

    const scheduleStep = (delayMs: number, label: string, minutes: number, isFinal = false) => {
      const id = window.setTimeout(async () => {
        setDemoStepLabel(label);
        await handleAdvanceClock(minutes);
        if (isFinal) {
          setDemoRunning(false);
          setDemoStepLabel("Done (<1 min): Family Outbox alert created!");
          setTab("family");
        }
      }, delayMs);
      demoTimersRef.current.push(id);
    };

    scheduleStep(6000, "Step 2/6: +2m (08:02) — No answer, repeating once LOUDER", 2);
    scheduleStep(14000, "Step 3/6: +15m (08:15) — Repeat Reminder 1 of 3", 13);
    scheduleStep(22000, "Step 4/6: +15m (08:30) — Repeat Reminder 2 of 3", 15);
    scheduleStep(30000, "Step 5/6: +15m (08:45) — Repeat Reminder 3 of 3", 15);
    scheduleStep(40000, "Step 6/6: +60m (09:45) — Family Outbox Alert Created", 60, true);
  };

  const handleReadHomeScreen = () => {
    const lang = profile?.preferred_language === "en" ? "en" : "hi";
    const dueCount = todayEvents.filter((e) => e.status === "due" || e.status === "snoozed").length;
    const text =
      lang === "en"
        ? `Namaste ${profile?.name || ""}. You have ${dueCount} medicine due right now, and ${medicines.length} medicines saved. Tap the big microphone button to speak.`
        : `Namaste ${profile?.name || ""}. Abhi ${dueCount} dawai ka samay hai, aur kul ${medicines.length} dawaiyan save hain. Bolne ke liye bada mic button dabayein.`;
    speakText(text, lang);
  };

  const handleSaveStripPhoto = async (dataUrl: string) => {
    if (!cameraTarget) return;
    if (cameraTarget.medicineId) {
      await api.updateMedicine(cameraTarget.medicineId, { photo: dataUrl });
      await refreshAll();
    } else if (pendingSetup) {
      setPendingSetup({ ...pendingSetup, photo: dataUrl });
    }
    setCameraTarget(null);
  };

  return (
    <div className="app-shell">
      <TopBar
        profile={profile}
        effectiveNow={effectiveNow}
        demoRunning={demoRunning}
        demoStepLabel={demoStepLabel}
        onTestNoise={() => { setTab("home"); void handleVoiceTranscript("shor tv cooker aawaz unclear", 0.3).catch(reportError); }}
        onLoadDemo={() => handleLoadDemo().catch(reportError)}
        onToggleDemoClock={() =>
          api.advanceDemoClock({ enable: !profile?.demo_clock_enabled, minutes: 0 }).then(refreshAll).catch(reportError)
        }
        onAdvanceMinutes={minutes => handleAdvanceClock(minutes).catch(reportError)}
        onJumpSunday={() => handleJumpSunday().catch(reportError)}
        onRunOneMinuteDemo={() => handleRunOneMinuteDemo().catch(reportError)}
        onToggleLanguage={(lang) =>
          api.updateProfile({ preferred_language: lang }).then(refreshAll).catch(reportError)
        }
      />

      <main className="container" style={{ flex: 1 }}>
        {error && <div role="alert" className="card error">{error} <button className="btn btn-outline" onClick={() => refreshAll().catch(reportError)}>दोबारा • Retry</button></div>}
        {!profile && !error && <div role="status" className="card">लोड हो रहा है • Loading Khayal…</div>}
        {profile && tab === "home" && (
          <HomeScreen
            name={profile.name}
            age={profile.age}
            now={effectiveNow}
            events={todayEvents}
            medicines={medicines}
            confidence={confidence}
            listening={listening}
            lastHeard={lastHeard}
            lastResponse={lastResponse}
            activeDueEvent={activeDueEvent}
            pendingSetup={pendingSetup}
            pendingDisambiguation={pendingDisambiguation}
            onMicTap={handleMicTap}
            onReadScreen={handleReadHomeScreen}
            onSendTextCommand={(txt, conf) => handleVoiceTranscript(txt, conf).catch(reportError)}
            onConfirmSetupYes={() => handleVoiceTranscript("Haan", 0.95).catch(reportError)}
            onConfirmSetupNo={() => handleVoiceTranscript("Nahi", 0.95).catch(reportError)}
            onOpenStripCamera={() =>
              setCameraTarget({ medicineName: String(pendingSetup?.name || "Medicine") })
            }
            onDoseAction={(id, action, words) => handleDoseAction(id, action, words).catch(reportError)}
            onSelectCandidate={(name) => handleVoiceTranscript(name, 0.95).catch(reportError)}
            onConfirmMessageSon={(yes) =>
              handleVoiceTranscript(yes ? "Haan bhej do" : "Nahi", 0.95).catch(reportError)
            }
          />
        )}

        {profile && tab === "today" && (
          <TodayScreen
            events={todayEvents}
            onDoseAction={(id, action) => handleDoseAction(id, action).catch(reportError)}
            onReadAloud={() => {
              const summaryText = todayEvents
                .map((e) => `${e.medicine_name} ${e.scheduled_time}, ${e.status}`)
                .join(". ");
              speakText(
                summaryText || "Aaj ke liye koi dawai nahi hai.",
                profile?.preferred_language === "en" ? "en" : "hi"
              );
            }}
          />
        )}

        {profile && tab === "schedule" && (
          <ScheduleScreen
            medicines={medicines}
            onAddMedicine={async (data) => {
              await api.createMedicine(data);
              await refreshAll();
            }}
            onUpdateStock={async (id, stockCount) => {
              await api.updateStock(id, stockCount);
              await refreshAll();
            }}
            onDeleteMedicine={async (id) => {
              await api.deleteMedicine(id);
              await refreshAll();
            }}
            onOpenStripCamera={(id, name) => setCameraTarget({ medicineId: id, medicineName: name })}
            onReadAloud={() => {
              const txt = medicines
                .map((m) => `${m.name} ${m.strength}, ${m.stock_count} tablets left`)
                .join(". ");
              speakText(txt || "No medicines saved.", profile?.preferred_language === "en" ? "en" : "hi");
            }}
          />
        )}

        {profile && tab === "family" && (
          <FamilyScreen
            contact={contact}
            outbox={outbox}
            auditLogs={auditLogs}
            onSaveContact={async (data) => {
              await api.saveFamilyContact(data);
              await refreshAll();
            }}
            onReadAloud={() => {
              const msg = outbox[0]?.message || "Parivar ke outbox mein abhi koi naya alert nahi hai.";
              speakText(msg, profile?.preferred_language === "en" ? "en" : "hi");
            }}
          />
        )}

        {profile && tab === "summary" && (
          <WeeklySummaryScreen
            summary={summary}
            onSendSundayAlert={async () => {
              try {
                await api.sendSundaySummary();
                await refreshAll();
                setTab("family");
              } catch { reportError(); }
            }}
            onReadAloud={() => {
              if (!summary) return;
              const lang = profile?.preferred_language === "en" ? "en" : "hi";
              speakText(lang === "en" ? summary.summary_text_en : summary.summary_text_hi, lang);
            }}
          />
        )}
      </main>

      <BottomNav
        activeTab={tab}
        onSelect={setTab}
        dueCount={todayEvents.filter((e) => e.status === "due" || e.status === "snoozed").length}
        outboxCount={outbox.length}
      />

      {modalEvent && (
        <ReminderModal
          event={modalEvent}
          louder={modalLouder}
          onTaken={() => handleDoseAction(modalEvent.id, "taken", "Le li").catch(reportError)}
          onSnooze={() => handleDoseAction(modalEvent.id, "snooze", "Baad mein").catch(reportError)}
          onSkip={() => handleDoseAction(modalEvent.id, "skip", "Nahi leni").catch(reportError)}
          onSpeakReminder={() => announceReminder(modalEvent, modalLouder)}
          onVoiceReply={() => {
            setModalEvent(null);
            setTab("home");
            handleMicTap();
          }}
          onDismiss={() => setModalEvent(null)}
        />
      )}

      {cameraTarget && (
        <StripCameraModal
          medicineName={cameraTarget.medicineName}
          onSavePhoto={photo => handleSaveStripPhoto(photo).catch(reportError)}
          onClose={() => setCameraTarget(null)}
        />
      )}
    </div>
  );
}

export default App;
