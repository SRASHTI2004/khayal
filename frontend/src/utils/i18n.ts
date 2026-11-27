export function formatFoodLabel(food: string): string {
  const map: Record<string, string> = {
    "before breakfast": "नाश्ते से पहले • Before Breakfast",
    "after breakfast": "नाश्ते के बाद • After Breakfast",
    "before meals": "खाने से पहले • Before Meals",
    "after meals": "खाने के बाद • After Meals",
    "after dinner": "रात के खाने के बाद • After Dinner",
  };
  return map[food.toLowerCase()] || food;
}

export function formatStatusLabel(status: string): { hi: string; en: string; cls: string } {
  switch (status) {
    case "taken":
      return { hi: "ले ली", en: "Taken", cls: "badge-taken" };
    case "due":
      return { hi: "अभी का समय", en: "Due Now", cls: "badge-due" };
    case "snoozed":
      return { hi: "15 मि. बाद", en: "Snoozed", cls: "badge-due" };
    case "skipped":
      return { hi: "छोड़ी गई", en: "Skipped", cls: "badge-pending" };
    case "missed":
      return { hi: "चूक गई • परिवार को सूचना", en: "Missed • Family Alerted", cls: "badge-missed" };
    default:
      return { hi: "बाकी है", en: "Upcoming", cls: "badge-pending" };
  }
}

export function formatTimeDisplay(hhmm: string): string {
  const [hStr, mStr] = hhmm.split(":");
  const h = Number(hStr);
  const m = Number(mStr || 0);
  if (Number.isNaN(h)) return hhmm;
  const suffix = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${String(m).padStart(2, "0")} ${suffix}`;
}
