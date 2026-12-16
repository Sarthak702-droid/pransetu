import Dexie, { type Table } from "dexie";

export interface CachedIncident {
  id: string;
  snapshot?: import("./types").IncidentItem;
  case_code: string;
  district: string;
  lat: number;
  lng: number;
  trauma_type: string;
  state: string;
  route_eta_min: number;
  route_source: string;
  route_polyline: number[][];
  hospital_name: string;
  hospital_lat?: number;
  hospital_lng?: number;
  updated_at: number;
}

export interface OfflineVitalsMutation {
  id?: number;
  incident_id: string;
  payload: {
    mutation_id?: string;
    trauma_type: string;
    gcs_score: number;
    bp: string;
    spo2: number;
    hospital_rating?: number;
    notes: string;
  };
  created_at: number;
  synced: number;
}

class PranaOfflineDB extends Dexie {
  cachedIncidents!: Table<CachedIncident, string>;
  offlineMutations!: Table<OfflineVitalsMutation, number>;

  constructor() {
    super("pranasetu_offline_v1");
    this.version(1).stores({
      cachedIncidents: "id, case_code, updated_at",
      offlineMutations: "++id, incident_id, synced, created_at",
    });
  }
}

export const offlineDb = new PranaOfflineDB();

export interface PendingSensor { id?: number; payload: Record<string, unknown>; created_at: number; }
class SensorDB extends Dexie {
  sensors!: Table<PendingSensor, number>;
  constructor() { super("prana_pending_sensors"); this.version(1).stores({sensors:"++id,created_at"}); }
}
export const sensorDb = new SensorDB();
