import { useEffect, useState } from "react";
import { listAccessKeys } from "../services/access";
import type { AccessKey, ApiError } from "../types";

interface AccessTabProps {
  propertyCode: string;
}

const when = new Intl.DateTimeFormat("de-DE", { dateStyle: "short", timeStyle: "short" });

/** Room keys: the Hotel OS decides who may enter, Smart Building issues the key (d45). */
export default function AccessTab({ propertyCode }: AccessTabProps) {
  const [keys, setKeys] = useState<AccessKey[]>([]);
  const [showRevoked, setShowRevoked] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listAccessKeys(propertyCode, showRevoked)
      .then((page) => setKeys(page.items))
      .catch((err: ApiError) => setError(err.message));
  }, [propertyCode, showRevoked]);

  return (
    <div className="flex flex-col gap-3 rounded-lg bg-white p-4 shadow-sm">
      <p className="text-sm text-ink/70">
        Schlüssel werden vom Hotel OS angefordert und hier am Schließsystem ausgestellt. Name des Gastes und PIN sind
        nur dem Hotel OS bekannt.
      </p>
      <label className="flex items-center gap-2 text-xs text-ink/70">
        <input
          type="checkbox"
          aria-label="Entzogene Schlüssel zeigen"
          checked={showRevoked}
          onChange={(e) => setShowRevoked(e.target.checked)}
        />
        Entzogene Schlüssel zeigen
      </label>
      {keys.length === 0 ? (
        <p className="text-sm text-ink/60">Keine Schlüssel.</p>
      ) : (
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-ink/50">
            <tr>
              <th className="py-1">Zimmer</th>
              <th>Reservierung</th>
              <th>Gültig ab</th>
              <th>Gültig bis</th>
              <th>Schließsystem</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((key) => (
              <tr key={key.id} aria-label={`Schlüssel ${key.room_code}`} className="border-t border-ink/10">
                <td className="py-1 font-medium">{key.room_code}</td>
                <td>{key.reservation_code}</td>
                <td>{when.format(new Date(key.valid_from))}</td>
                <td>{when.format(new Date(key.valid_until))}</td>
                <td className="text-ink/60">{key.lock_system}</td>
                <td className={key.status === "active" ? "" : "text-ink/50"}>{key.status === "active" ? "aktiv" : "entzogen"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {error && (
        <p role="alert" className="text-burgundy">
          {error}
        </p>
      )}
    </div>
  );
}
