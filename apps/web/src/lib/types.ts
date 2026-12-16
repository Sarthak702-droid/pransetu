export interface HospitalCap {
  hospital_id: string;
  name: string;
  district: string;
  tier: string;
  lat: number;
  lng: number;
  mappls_eloc: string;
  phone: string;
  ttl_valid: boolean;
  ttl_remaining_sec: number;
  ct_scan_active: boolean;
  blood_bank_active: boolean;
  anesthetist_on_duty: boolean;
  icu_beds_available: number;
  er_load_pct: number;
  pm_rahat_empanelled: boolean;
  crew_rating_avg: number;
}

export interface AmbulanceItem {
  id: string;
  call_sign: string;
  district: string;
  lat: number;
  lng: number;
  status: string;
  active_incident_id?: string | null;
}

export interface TimelineItem {
  id: number;
  stage: string;
  actor: string;
  message: string;
  created_at?: string;
}

export interface RakshakPing {
  volunteer_id: string;
  full_name: string;
  phone: string;
  distance_m: number;
  channel: string;
  token: string;
  magic_link: string;
}

export interface IncidentItem {
  id: string;
  case_code: string;
  source: string;
  device_id: string;
  district: string;
  lat: number;
  lng: number;
  mappls_eloc: string;
  g_force: number;
  trauma_type: string;
  gcs_score: number;
  victim_count: number;
  state: string;
  voice_transcript: string;
  voice_ai_bypassed: boolean;
  route_eta_min: number;
  route_source: string;
  route_polyline: number[][];
  routing_notes: string[];
  pm_rahat_admitted: boolean;
  pm_rahat_amount_inr: number;
  created_at?: string;
  hospital?: {
    id: string;
    name: string;
    tier: string;
    lat: number;
    lng: number;
    mappls_eloc: string;
    abdm_hfr_id: string;
  } | null;
  ambulance?: {
    id: string;
    call_sign: string;
    lat: number;
    lng: number;
    status: string;
  } | null;
  assigned_rakshak?: {
    id: string;
    full_name: string;
    phone: string;
  } | null;
  rakshak_pings: RakshakPing[];
  rah_veer_receipts: {
    id: string;
    responder_name: string;
    reward_amount_inr: number;
    qr_signature: string;
    pdf_url: string;
  }[];
  timeline: TimelineItem[];
}

export interface ChaosSwitches {
  kill_4g: boolean;
  kill_voice_ai: boolean;
  close_bhadrak_icu: boolean;
  kill_edar_server: boolean;
}
