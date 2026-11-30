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
import { formatFoodLabel, formatStatusLabel } from "./utils/i18n";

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
  const [capture, setCapture] = useState<"idle" | "starting" | "listening">("idle");
  const [processing, setProcessing] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const voiceRequestRef = useRef(false);
  const captureActive = useRef(false);
  const speechVersion = useRef(0);
  const navigationVersion = useRef(0);
  const audioBusy = useRef(false);
  const stopAudioRef = useRef<(() => void) | null>(null);
  const reminderReplyRef = useRef<number | undefined>();
  const modalRef = useRef<DoseEvent | null>(null);
  const profileRef = useRef<UserProfile | null>(null);
  const stopSpeech = useCallback(() => {
    speechVersion.current += 1;
    stopAudioRef.current?.();
    stopAudioRef.current = null;
    audioBusy.current = false;
    setSpeaking(false);
  }, []);

  const speakReply = useCallback((text: string, lang: string, louder = false, chime = false) => {
    if (captureActive.current) return;
    stopSpeech();
    const version = speechVersion.current;
    audioBusy.current = true;
    const play = () => {
      if (version !== speechVersion.current || captureActive.current) return;
      stopAudioRef.current = speakText(text, lang, {
        louder,
        onStart: () => { if (version === speechVersion.current) setSpeaking(true); },
        onEnd: () => {
          if (version !== speechVersion.current) return;
          audioBusy.current = false;
          setSpeaking(false);
        },
      });
    };
    if (chime) {
      const stopChime = playGentleChime();
      const timer = window.setTimeout(() => { stopChime(); play(); }, 1100);
      stopAudioRef.current = () => { window.clearTimeout(timer); stopChime(); };
    } else play();
  }, [stopSpeech]);
  const stopListeningRef = useRef<(() => void) | null>(null);
  const [lastHeard, setLastHeard] = useState("");
  const [lastResponse, setLastResponse] = useState<VoiceResponse | null>(null);
  const [pendingSetup, setPendingSetup] = useState<Record<string, unknown> | null>(null);
  const [pendingDisambiguation, setPendingDisambiguation] = useState<Record<string, unknown> | null>(null);

  const [modalEvent, setModalEventState] = useState<DoseEvent | null>(null);
  const setModalEvent = useCallback((event: DoseEvent | null) => {
    modalRef.current = event;
    setModalEventState(event);
  }, []);
  const [modalLouder, setModalLouder] = useState(false);

  const [cameraTarget, setCameraTarget] = useState<{ medicineId?: number; medicineName: string } | null>(null);
  const [demoRunning, setDemoRunning] = useState(false);
  const [demoStepLabel, setDemoStepLabel] = useState("");
  const demoRun = useRef<{ cancelled: boolean; cancelWait?: () => void } | null>(null);
  const demoTarget = useRef<number | undefined>();
  const reminderEpoch = useRef(0);
  const knownDoseStatesRef = useRef<Map<number, string>>(new Map());
  const pendingReminders = useRef(new Map<number, DoseEvent>());

  const clearDemoTimers = useCallback(() => {
    if (demoRun.current) {
      demoRun.current.cancelled = true;
      demoRun.current.cancelWait?.();
      demoRun.current = null;
    }
    demoTarget.current = undefined;
    setDemoRunning(false);
  }, []);

  const doseState = (ev: DoseEvent) => [ev.status, ev.reminder_attempt, ev.louder_repeated].join(":");
  const announceReminder = useCallback((ev: DoseEvent, louder = false, replay = false) => {
    if (!replay && (captureActive.current || voiceRequestRef.current || audioBusy.current ||
      (modalRef.current && modalRef.current.id !== ev.id))) {
      pendingReminders.current.set(ev.id, ev);
      return;
    }
    pendingReminders.current.delete(ev.id);
    knownDoseStatesRef.current.set(ev.id, doseState(ev));
    const lang = profileRef.current?.preferred_language === "en" ? "en" : "hi";
    const count = new Intl.NumberFormat(lang === "en" ? "en-IN" : "hi-IN-u-nu-deva").format(ev.dose);
    const food = formatFoodLabel(ev.food_instruction).split(" • ");
    const label = lang === "en" ? food[food.length - 1] : food[0];
    const text = lang === "en"
      ? `It is time for ${ev.medicine_name} ${ev.strength}. ${count} ${ev.dose_unit}, ${label}. Scheduled for ${ev.spoken_time_en}.`
      : `${ev.medicine_name} ${ev.strength} की खुराक का समय है। ${count} गोली, ${label}। तय समय ${ev.spoken_time_hi}।`;
    setModalEvent(ev);
    setModalLouder(louder);
    speakReply(text, lang, louder, !replay);
  }, [setModalEvent, speakReply]);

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
    profileRef.current = prof;
    setProfile(prof);
    setEffectiveNow(today.effective_now);
    setTodayEvents(today.events);
    setMedicines(meds);
    setContact(famContact);
    setOutbox(famOutbox);
    setAuditLogs(logs);
    setSummary(sum);
    return today;
  }, []);

  useEffect(() => {
    refreshAll().catch(reportError);
    return () => {
      navigationVersion.current += 1;
      stopListeningRef.current?.();
      captureActive.current = false;
      stopSpeech();
      clearDemoTimers();
      pendingReminders.current.clear();
    };
  }, [refreshAll, clearDemoTimers, stopSpeech]);

  useEffect(() => {
    let stopped = false;
    let inFlight = false;
    const pollToday = async () => {
      if (stopped || inFlight || !profileRef.current || demoRun.current) return;
      inFlight = true;
      const epoch = reminderEpoch.current;
      try {
        const today = await api.getToday();
        if (stopped || demoRun.current || epoch !== reminderEpoch.current) return;
        const previous = knownDoseStatesRef.current;
        const open = modalRef.current;
        const dueIds = new Set(today.events.filter(event => event.status === "due").map(event => event.id));
        for (const id of pendingReminders.current.keys()) {
          if (!dueIds.has(id)) pendingReminders.current.delete(id);
        }
        for (const event of today.events) {
          if (event.status !== "due") pendingReminders.current.delete(event.id);
          else if (previous.get(event.id) !== doseState(event)) pendingReminders.current.set(event.id, event);
        }
        knownDoseStatesRef.current = new Map(today.events.map(event => [event.id, doseState(event)]));
        setEffectiveNow(today.effective_now);
        setTodayEvents(today.events);
        if (open && !today.events.some(event => event.id === open.id && event.status === "due")) {
          stopSpeech();
          setModalEvent(null);
        }
        const next = [...pendingReminders.current.values()].find(event => !modalRef.current || event.id === modalRef.current.id);
        if (next) announceReminder(next, next.louder_repeated);
        if (today.family_alerts_count) void refreshAll().catch(reportError);
      } catch {
        // A clock/network interruption must not enqueue a duplicate announcement.
      } finally {
        inFlight = false;
      }
    };
    const timer = window.setInterval(pollToday, 4000);
    return () => { stopped = true; window.clearInterval(timer); };
  }, [announceReminder, refreshAll, setModalEvent, stopSpeech]);

  const dueEvents = todayEvents.filter((e) => e.status === "due" || e.status === "snoozed");
  const activeDueEvent = dueEvents.find((e) => e.id === lastResponse?.active_dose_event?.id)
    ?? dueEvents.find(e => e.id === reminderReplyRef.current) ?? null;

  const cancelCapture = () => {
    captureActive.current = false;
    stopListeningRef.current?.();
    stopListeningRef.current = null;
    setCapture("idle");
  };

  const handleVoiceTranscript = useCallback(
    async (transcript: string, confidence = 0.9, reminderId?: number) => {
      if (voiceRequestRef.current) return;
      if (transcript === "__REPLAY_SPOKEN__" && lastResponse) {
        speakReply(lastResponse.spoken_text, lastResponse.reply_lang);
        return;
      }
      const version = navigationVersion.current;
      voiceRequestRef.current = true;
      setProcessing(true);
      setVoiceError("");
      stopSpeech();
      setLastHeard(transcript);
      setConfidence(confidence);
      try {
        const res = await api.processVoice({
          transcript,
          confidence,
          preferred_language: profileRef.current?.preferred_language,
          active_dose_event_id: reminderId,
          pending_setup: reminderId === undefined ? pendingSetup : null,
          pending_disambiguation: reminderId === undefined ? pendingDisambiguation : null,
        });
        setLastResponse(res);
        if (reminderId === undefined) setPendingSetup(res.pending_setup);
        if (reminderId === undefined || res.pending_disambiguation) setPendingDisambiguation(res.pending_disambiguation);
        if (res.updated_language && profileRef.current) {
          const next = {...profileRef.current, preferred_language: res.updated_language};
          profileRef.current = next;
          setProfile(next);
        }

        if (["dose_taken", "dose_snooze", "dose_skip"].includes(res.intent)) {
          if (reminderId !== undefined) reminderReplyRef.current = undefined;
          if (res.active_dose_event?.id === demoTarget.current && res.intent !== "dose_snooze") clearDemoTimers();
          if (res.active_dose_event) pendingReminders.current.delete(res.active_dose_event.id);
          if (!modalRef.current || res.active_dose_event?.id === modalRef.current.id) setModalEvent(null);
        }
        if (version === navigationVersion.current) speakReply(res.spoken_text, res.reply_lang);
        void refreshAll().catch(reportError);
      } catch {
        setVoiceError("जवाब नहीं मिला। • Check your connection and try again.");
      } finally {
        voiceRequestRef.current = false;
        setProcessing(false);
      }
    },
    [clearDemoTimers, lastResponse, pendingDisambiguation, pendingSetup, refreshAll, setModalEvent, speakReply, stopSpeech]
  );

  const handleMicTap = (eventId?: number) => {
    if (voiceRequestRef.current) return;
    if (captureActive.current) {
      cancelCapture();
      return;
    }
    stopSpeech();
    if (eventId !== undefined) reminderReplyRef.current = eventId;
    const exactId = eventId ?? reminderReplyRef.current;
    captureActive.current = true;
    setCapture("starting");
    setVoiceError("");
    setLastHeard("");
    setConfidence(null);
    stopListeningRef.current = startVoiceCapture(
      profile?.preferred_language || "hi",
      (transcript, confidence) => {
        cancelCapture();
        void handleVoiceTranscript(transcript, confidence, exactId);
      },
      (reason) => {
        cancelCapture();
        const message = reason === "not_supported"
          ? "इस ब्राउज़र में माइक उपलब्ध नहीं है। • Type your request below."
          : ["not-allowed", "service-not-allowed"].includes(reason)
            ? "माइक की अनुमति दें। • Allow microphone access in browser settings, or type below."
            : ["no-speech", "no_speech"].includes(reason)
              ? "आवाज़ सुनाई नहीं दी। • Try speaking again, or type below."
              : "माइक काम नहीं कर पाया। • Try again, or type below.";
        setVoiceError(message);
      },
      setLastHeard,
      () => setCapture("listening"),
    );
  };

  const navigate = (next: TabId) => {
    navigationVersion.current += 1;
    cancelCapture();
    stopSpeech();
    clearDemoTimers();
    reminderReplyRef.current = undefined;
    setModalEvent(null);
    setTab(next);
    window.scrollTo(0, 0);
  };

  const handleDoseAction = async (
    eventId: number,
    action: "taken" | "snooze" | "skip",
    words = ""
  ) => {
    if (voiceRequestRef.current) return;
    cancelCapture();
    stopSpeech();
    voiceRequestRef.current = true;
    let res;
    try { res = await api.actOnDose(eventId, action, words); }
    finally { voiceRequestRef.current = false; }
    if (eventId === demoTarget.current && action !== "snooze") clearDemoTimers();
    reminderReplyRef.current = undefined;
    pendingReminders.current.delete(eventId);
    setModalEvent(null);
    const lang = profile?.preferred_language === "en" ? "en" : "hi";
    const msg = lang === "en" ? res.message_en : res.message_hi;
    speakReply(msg, lang);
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
    cancelCapture();
    stopSpeech();
    setVoiceError("");
    setLastHeard("");
    setConfidence(null);
    clearDemoTimers();
    pendingReminders.current.clear();
    reminderReplyRef.current = undefined;
    setModalEvent(null);
    setPendingSetup(null);
    setPendingDisambiguation(null);
    await api.loadDemo();
    knownDoseStatesRef.current.clear();
    await refreshAll();
    const lang = profileRef.current?.preferred_language === "en" ? "en" : "hi";
    const msg = lang === "en" ? "Kamla’s demo schedule is ready." : "कमला जी की डेमो समय-सारणी तैयार है।";
    speakReply(msg, lang);
    setLastResponse({
      intent: "demo_loaded",
      reply_text: msg,
      reply_lang: lang,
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

  const handleAdvanceClock = async (minutes: number, target?: number) => {
    const res = await api.advanceDemoClock({ minutes });
    setEffectiveNow(res.demo_time_iso);
    const candidates = [...res.louder_repeats, ...res.repeat_reminders, ...res.newly_due];
    const event = target === undefined ? candidates[0] : candidates.find(dose => dose.id === target);
    if (event && !res.missed_dose_event_ids.includes(event.id)) {
      announceReminder(event, res.louder_repeats.some(dose => dose.id === event.id));
    }
    if (modalRef.current && res.missed_dose_event_ids.includes(modalRef.current.id)) setModalEvent(null);
    const today = await refreshAll();
    return { ...res, events: today.events };
  };

  const handleJumpSunday = async () => {
    cancelCapture();
    stopSpeech();
    const now = new Date((effectiveNow || new Date().toISOString().slice(0, 19)) + "Z");
    const daysUntilSunday = (7 - now.getUTCDay()) % 7 || 7;
    now.setUTCDate(now.getUTCDate() + daysUntilSunday);
    now.setUTCHours(10, 0, 0, 0);
    await api.advanceDemoClock({ set_iso: now.toISOString().slice(0, 19) });
    await refreshAll();
    setTab("summary");
  };

  const handleRunOneMinuteDemo = async () => {
    if (demoRun.current) return;
    cancelCapture();
    stopSpeech();
    setModalEvent(null);
    reminderReplyRef.current = undefined;
    setPendingSetup(null);
    setPendingDisambiguation(null);
    pendingReminders.current.clear();
    reminderEpoch.current += 1;
    const run: { cancelled: boolean; cancelWait?: () => void } = {cancelled: false};
    demoRun.current = run;
    setDemoRunning(true);
    const wait = (milliseconds: number) => new Promise<void>(resolve => {
      const timer = window.setTimeout(resolve, milliseconds);
      run.cancelWait = () => { window.clearTimeout(timer); resolve(); };
    });
    try {
      await api.loadDemo();
      if (run.cancelled) return;
      knownDoseStatesRef.current.clear();
      await refreshAll();
      if (run.cancelled) return;
      const initial = (await api.getToday()).events.find(dose => dose.scheduled_time === "08:00" && dose.status === "pending");
      if (!initial) throw new Error("Demo dose unavailable");
      demoTarget.current = initial.id;
      const steps = [
        [1, "Initial reminder"], [2, "Louder reminder"], [13, "First repeat"],
        [15, "Second repeat"], [15, "Third repeat"], [60, "Checking for an unanswered reminder"],
      ] as const;
      let finalEvents: DoseEvent[] = [];
      const closeCycleReminders = () => {
        reminderEpoch.current += 1;
        knownDoseStatesRef.current = new Map(finalEvents.map(event => [event.id, doseState(event)]));
        pendingReminders.current.clear();
        reminderReplyRef.current = undefined;
        stopSpeech();
        setModalEvent(null);
      };
      for (const [index, [minutes, label]] of steps.entries()) {
        if (index) await wait(index === 5 ? 9000 : 6500);
        while (!run.cancelled && (captureActive.current || voiceRequestRef.current || audioBusy.current)) await wait(250);
        if (run.cancelled) return;
        setDemoStepLabel(`Step ${index + 1}/${steps.length} · ${label}`);
        const result = await handleAdvanceClock(minutes, initial.id);
        if (run.cancelled) return;
        finalEvents = result.events;
        if (result.missed_dose_event_ids.includes(initial.id)) {
          closeCycleReminders();
          setDemoStepLabel("Family Outbox alert created. A WhatsApp draft is ready to review.");
          setTab("family");
          return;
        }
      }
      closeCycleReminders();
      setDemoStepLabel("Demo finished. No missed-dose draft was created for this reminder.");
    } finally {
      if (demoRun.current === run) clearDemoTimers();
    }
  };

  const handleReadHomeScreen = () => {
    cancelCapture();
    const lang = profile?.preferred_language === "en" ? "en" : "hi";
    const dueCount = todayEvents.filter((e) => e.status === "due" || e.status === "snoozed").length;
    const text =
      lang === "en"
        ? `Namaste ${profile?.name || ""}. You have ${dueCount} medicine due right now, and ${medicines.length} medicines saved. Tap the big microphone button to speak.`
        : `नमस्ते ${profile?.name || ""}। अभी ${dueCount} खुराकें बाकी हैं। कुल ${medicines.length} दवाएँ दर्ज हैं। बोलने के लिए माइक दबाएँ।`;
    speakReply(text, lang);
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
      <a className="skip-link" href="#main-content">मुख्य भाग • Skip to content</a>
      <TopBar
        profile={profile}
        effectiveNow={effectiveNow}
        demoRunning={demoRunning}
        demoStepLabel={demoStepLabel}
        onTestNoise={() => { navigate("home"); void handleVoiceTranscript("shor tv cooker aawaz unclear", 0.3); }}
        onLoadDemo={() => handleLoadDemo().catch(reportError)}
        onToggleDemoClock={() =>
          { clearDemoTimers(); cancelCapture(); stopSpeech(); setModalEvent(null); void api.advanceDemoClock({ enable: !profile?.demo_clock_enabled, minutes: 0 }).then(refreshAll).catch(reportError); }
        }
        onAdvanceMinutes={minutes => handleAdvanceClock(minutes).catch(reportError)}
        onJumpSunday={() => handleJumpSunday().catch(reportError)}
        onRunOneMinuteDemo={() => handleRunOneMinuteDemo().catch(reportError)}
        onToggleLanguage={(lang) => {
          cancelCapture();
          stopSpeech();
          void api.updateProfile({ preferred_language: lang }).then(next => {
            profileRef.current = next;
            setProfile(next);
          }).catch(reportError);
        }}
      />

      <BottomNav
        activeTab={tab}
        onSelect={navigate}
        dueCount={todayEvents.filter((e) => e.status === "due" || e.status === "snoozed").length}
        outboxCount={outbox.length}
      />

      <main id="main-content" className="container" style={{ flex: 1 }}>
        {error && <div role="alert" className="card error">{error} <button className="btn btn-outline" onClick={() => refreshAll().catch(reportError)}>दोबारा • Retry</button></div>}
        {!profile && !error && <div role="status" className="card">लोड हो रहा है • Loading Khayal…</div>}
        {profile && tab === "home" && (
          <HomeScreen
            name={profile.name}
            now={effectiveNow}
            events={todayEvents}
            medicines={medicines}
            confidence={confidence}
            capture={capture}
            processing={processing}
            speaking={speaking}
            voiceError={voiceError}
            onNavigate={navigate}
            lastHeard={lastHeard}
            lastResponse={lastResponse}
            activeDueEvent={activeDueEvent}
            pendingSetup={pendingSetup}
            pendingDisambiguation={pendingDisambiguation}
            onMicTap={() => handleMicTap()}
            onReadScreen={handleReadHomeScreen}
            onSendTextCommand={(txt, conf) => { cancelCapture(); void handleVoiceTranscript(txt, conf, txt === "__REPLAY_SPOKEN__" ? undefined : reminderReplyRef.current); }}
            onConfirmSetupYes={() => { cancelCapture(); void handleVoiceTranscript("Haan", 0.95); }}
            onConfirmSetupNo={() => { cancelCapture(); void handleVoiceTranscript("Nahi", 0.95); }}
            onOpenStripCamera={() =>
              setCameraTarget({ medicineName: String(pendingSetup?.name || "Medicine") })
            }
            onDoseAction={(id, action, words) => handleDoseAction(id, action, words).catch(reportError)}
            onSelectCandidate={(name) => { cancelCapture(); void handleVoiceTranscript(name, 0.95); }}
            onConfirmMessageSon={(yes) =>
              { cancelCapture(); void handleVoiceTranscript(yes ? "Haan bhej do" : "Nahi", 0.95); }
            }
          />
        )}

        {profile && tab === "today" && (
          <TodayScreen
            events={todayEvents}
            onDoseAction={(id, action) => handleDoseAction(id, action).catch(reportError)}
            onReadAloud={() => {
              const lang = profile.preferred_language === "en" ? "en" : "hi";
              const summaryText = todayEvents.map(e => {
                const status = formatStatusLabel(e.status);
                return `${e.medicine_name}, ${lang === "en" ? e.spoken_time_en : e.spoken_time_hi}, ${lang === "en" ? status.en : status.hi}`;
              }).join(lang === "en" ? ". " : "। ");
              speakReply(summaryText || (lang === "en" ? "No medicine is scheduled today." : "आज कोई दवा तय नहीं है।"), lang);
            }}
          />
        )}

        {profile && tab === "schedule" && (
          <ScheduleScreen
            medicines={medicines}
            demoMode={profile.demo_clock_enabled}
            onVoiceSetup={() => { navigate("home"); handleMicTap(); window.requestAnimationFrame(() => document.querySelector<HTMLButtonElement>(".mic-ring")?.focus()); }}
            onEditMedicine={async (id, data) => { await api.updateMedicine(id, data); await refreshAll(); }}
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
              const lang = profile.preferred_language === "en" ? "en" : "hi";
              const txt = medicines.map(m => lang === "en"
                ? `${m.name} ${m.strength}, ${m.spoken_times_en.join(" and ")}. ${m.stock_count} tablets left`
                : `${m.name} ${m.strength}, ${m.spoken_times_hi.join(" और ")}। ${m.stock_count} गोली बची हैं`
              ).join(lang === "en" ? ". " : "। ");
              speakReply(txt || (lang === "en" ? "No medicines saved." : "अभी कोई दवा दर्ज नहीं है।"), lang);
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
              const draft = outbox.find(item => item.actionable);
              if (draft) speakReply(draft.current_message || draft.message, "en");
              else speakReply(profile.preferred_language === "en" ? "There are no current family drafts." : "अभी परिवार के लिए कोई नया मसौदा नहीं है।", profile.preferred_language === "en" ? "en" : "hi");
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
              const language = profile.preferred_language;
              const text = language === "en" ? summary.spoken_summary_en
                : language === "hinglish" ? summary.spoken_summary_hinglish : summary.spoken_summary_hi;
              speakReply(text, language === "en" ? "en" : "hi");
            }}
          />
        )}
      </main>

      {modalEvent && (
        <ReminderModal
          event={modalEvent}
          louder={modalLouder}
          onTaken={() => handleDoseAction(modalEvent.id, "taken", "Le li").catch(reportError)}
          onSnooze={() => handleDoseAction(modalEvent.id, "snooze", "Baad mein").catch(reportError)}
          onSkip={() => handleDoseAction(modalEvent.id, "skip", "Nahi leni").catch(reportError)}
          onSpeakReminder={() => announceReminder(modalEvent, modalLouder, true)}
          onVoiceReply={() => {
            if (voiceRequestRef.current) return;
            setModalEvent(null);
            setTab("home");
            handleMicTap(modalEvent.id);
          }}
          onDismiss={() => { stopSpeech(); setModalEvent(null); }}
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
