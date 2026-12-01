import { useCallback, useEffect, useState } from "react";
import { commissionPoint, getCommissioning, listRooms } from "../services/twin";
import type { ApiError, CommissioningSummary, Room, RoomPoint } from "../types";
import { inputClass } from "./Field";

interface CommissioningTabProps {
  propertyCode: string;
}

const small = "rounded px-2 py-0.5 text-xs";

function stateOf(point: RoomPoint): string {
  if (point.commissioning === "passed") {
    return "bestanden";
  }
  if (point.commissioning === "failed") {
    return point.commissioning_note ? `Fehler: ${point.commissioning_note}` : "Fehler";
  }
  return "offen";
}

/** Point-to-point test of every data point at commissioning (HT-246). */
export default function CommissioningTab({ propertyCode }: CommissioningTabProps) {
  const [rooms, setRooms] = useState<Room[]>([]);
  const [summary, setSummary] = useState<CommissioningSummary | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [page, counts] = await Promise.all([listRooms(propertyCode), getCommissioning(propertyCode)]);
    setRooms(page.items);
    setSummary(counts);
  }, [propertyCode]);

  useEffect(() => {
    load().catch((err: ApiError) => setError(err.message));
  }, [load]);

  async function mark(room: Room, point: RoomPoint, result: "passed" | "failed") {
    setError(null);
    const id = `${room.code}/${point.key}`;
    const note = notes[id]?.trim();
    try {
      await commissionPoint(propertyCode, room.code, point.key, result === "failed" && note ? { result, note } : { result });
      setNotes((n) => ({ ...n, [id]: "" }));
      await load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      {summary && (
        <ul aria-label="Inbetriebnahme" className="flex gap-6 rounded-lg bg-white p-4 text-sm shadow-sm">
          <li>{`${summary.passed} von ${summary.total} bestanden`}</li>
          <li className={summary.failed ? "text-burgundy" : ""}>{`${summary.failed} Fehler`}</li>
          <li className="text-ink/60">{`${summary.open} offen`}</li>
        </ul>
      )}
      {rooms.map((room) => (
        <section key={room.code} aria-label={`Inbetriebnahme Zimmer ${room.code}`} className="rounded-lg bg-white p-4 shadow-sm">
          <h3 className="mb-2 font-semibold">Zimmer {room.code}</h3>
          <table className="w-full text-sm">
            <tbody>
              {room.points.map((point) => {
                const id = `${room.code}/${point.key}`;
                return (
                  <tr key={point.key} aria-label={`${point.label} ${room.code}`} className="border-t border-ink/10">
                    <td className="py-1">{point.label}</td>
                    <td className="font-mono text-xs text-ink/50">{point.device_code ?? ""}</td>
                    <td className={point.commissioning === "failed" ? "text-burgundy" : point.commissioning === "passed" ? "" : "text-ink/50"}>
                      {stateOf(point)}
                    </td>
                    <td className="w-48">
                      <input
                        aria-label={`Notiz ${point.label}`}
                        className={inputClass}
                        value={notes[id] ?? ""}
                        placeholder="Notiz bei Fehler"
                        onChange={(e) => setNotes((n) => ({ ...n, [id]: e.target.value }))}
                      />
                    </td>
                    <td className="whitespace-nowrap text-right">
                      <button type="button" className={`${small} hover:bg-burgundy-light`} onClick={() => void mark(room, point, "passed")}>
                        OK
                      </button>
                      <button type="button" className={`${small} text-burgundy hover:bg-burgundy-light`} onClick={() => void mark(room, point, "failed")}>
                        Fehler
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      ))}
      {rooms.length === 0 && <p className="text-sm text-ink/60">Noch keine Zimmer ausgerollt.</p>}
      {error && (
        <p role="alert" className="text-burgundy">
          {error}
        </p>
      )}
    </div>
  );
}
