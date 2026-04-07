/**
 * API client — handles all communication with the FastAPI backend.
 * Manages JWT tokens, auto-refresh, and provides typed methods for every endpoint.
 */

// In development, the frontend (port 3000) calls the backend (port 8000) directly.
// In production, set NEXT_PUBLIC_API_URL to your backend URL.
const API_BASE = (typeof window !== 'undefined'
  ? (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000')
  : 'http://localhost:8000'
) + '/api/v1';

// ─── Types ───

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface Vehicle {
  id: number;
  plate_number: string;
  vin: string;
  chassis_number: string | null;
  make: string;
  model: string;
  year: number;
  color: string | null;
  seating_capacity: number;
  battery_capacity_kwh: number | null;
  range_km: number | null;
  motor_type: string | null;
  charger_type: string | null;
  status: string;
  current_soc: number | null;
  current_mileage_km: number;
  assigned_driver_id: number | null;
  registration_date: string | null;
  insurance_expiry: string | null;
  inspection_expiry: string | null;
  permit_number: string | null;
  notes: string | null;
  created_at: string;
}

export interface VehicleStats {
  total_vehicles: number;
  available: number;
  in_service: number;
  charging: number;
  maintenance: number;
  out_of_service: number;
  average_soc: number | null;
}

export interface Driver {
  id: number;
  first_name: string;
  last_name: string;
  phone: string;
  email: string | null;
  date_of_birth: string | null;
  address: string | null;
  nin: string | null;
  drivers_license_number: string | null;
  drivers_license_expiry: string | null;
  nin_verified: boolean;
  license_verified: boolean;
  status: string;
  contract_type: string | null;
  contract_start_date: string | null;
  contract_end_date: string | null;
  monthly_rental_amount: number | null;
  credit_score: number;
  total_trips: number;
  total_distance_km: number;
  average_rating: number;
  created_at: string;
}

export interface DriverStats {
  total_drivers: number;
  active: number;
  pending: number;
  suspended: number;
  inactive: number;
}

export interface VehicleLocation {
  vehicle_id: number;
  plate_number: string;
  make: string;
  model: string;
  status: string;
  latitude: number;
  longitude: number;
  speed_kmh: number | null;
  soc_percent: number | null;
  heading: number | null;
  is_charging: boolean;
  driver_name: string | null;
  last_update: string;
}

export interface FleetOverview {
  total_vehicles: number;
  vehicles_in_service: number;
  vehicles_charging: number;
  vehicles_available: number;
  vehicles_maintenance: number;
  average_fleet_soc: number | null;
  total_drivers: number;
  active_drivers: number;
  alerts_today: number;
}

export interface Geofence {
  id: number;
  name: string;
  description: string | null;
  fence_type: string;
  center_lat: number | null;
  center_lng: number | null;
  radius_km: number | null;
  alert_on_entry: boolean;
  alert_on_exit: boolean;
  is_active: boolean;
  created_at: string;
}

// ─── Token Management ───

let accessToken: string | null = null;
let refreshToken: string | null = null;

export function setTokens(access: string, refresh: string) {
  accessToken = access;
  refreshToken = refresh;
  if (typeof window !== 'undefined') {
    localStorage.setItem('ev_access_token', access);
    localStorage.setItem('ev_refresh_token', refresh);
  }
}

export function loadTokens() {
  if (typeof window !== 'undefined') {
    accessToken = localStorage.getItem('ev_access_token');
    refreshToken = localStorage.getItem('ev_refresh_token');
  }
}

export function clearTokens() {
  accessToken = null;
  refreshToken = null;
  if (typeof window !== 'undefined') {
    localStorage.removeItem('ev_access_token');
    localStorage.removeItem('ev_refresh_token');
  }
}

export function getAccessToken() {
  // Always read from localStorage to survive page navigations
  if (typeof window !== 'undefined') {
    accessToken = localStorage.getItem('ev_access_token');
  }
  return accessToken;
}

function getRefreshToken() {
  if (typeof window !== 'undefined') {
    refreshToken = localStorage.getItem('ev_refresh_token');
  }
  return refreshToken;
}

// ─── HTTP Helpers ───

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  // Handle both 401 and 403 — FastAPI's HTTPBearer returns 403 when header is missing
  if ((res.status === 401 || res.status === 403) && getRefreshToken()) {
    // Try refresh
    const refreshRes = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: getRefreshToken() }),
    });

    if (refreshRes.ok) {
      const data = await refreshRes.json();
      setTokens(data.access_token, data.refresh_token);
      headers['Authorization'] = `Bearer ${data.access_token}`;

      const retryRes = await fetch(`${API_BASE}${path}`, { ...options, headers });
      if (!retryRes.ok) throw new ApiError(retryRes.status, await retryRes.text());
      if (retryRes.status === 204) return undefined as T;
      return retryRes.json();
    } else {
      clearTokens();
      if (typeof window !== 'undefined') window.location.href = '/login';
      throw new ApiError(401, 'Session expired');
    }
  }

  if (!res.ok) {
    const body = await res.text();
    throw new ApiError(res.status, body);
  }

  if (res.status === 204) return undefined as T;
  return res.json();
}

export class ApiError extends Error {
  status: number;
  body: string;
  constructor(status: number, body: string) {
    super(`API Error ${status}: ${body}`);
    this.status = status;
    this.body = body;
  }
}

// ─── Auth ───

export const auth = {
  async login(email: string, password: string) {
    const data = await request<{ access_token: string; refresh_token: string }>(
      '/auth/login',
      { method: 'POST', body: JSON.stringify({ email, password }) }
    );
    setTokens(data.access_token, data.refresh_token);
    return data;
  },

  async me(): Promise<User> {
    return request('/auth/me');
  },

  logout() {
    clearTokens();
  },
};

// ─── Vehicles ───

export const vehicles = {
  async list(params?: { skip?: number; limit?: number; status?: string; search?: string }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.status) query.set('status', params.status);
    if (params?.search) query.set('search', params.search);
    const qs = query.toString();
    return request<{ vehicles: Vehicle[]; total: number }>(`/vehicles/${qs ? `?${qs}` : ''}`);
  },

  async get(id: number): Promise<Vehicle> {
    return request(`/vehicles/${id}`);
  },

  async create(data: Partial<Vehicle>): Promise<Vehicle> {
    return request('/vehicles/', { method: 'POST', body: JSON.stringify(data) });
  },

  async update(id: number, data: Partial<Vehicle>): Promise<Vehicle> {
    return request(`/vehicles/${id}`, { method: 'PUT', body: JSON.stringify(data) });
  },

  async delete(id: number): Promise<void> {
    return request(`/vehicles/${id}`, { method: 'DELETE' });
  },

  async stats(): Promise<VehicleStats> {
    return request('/vehicles/stats');
  },
};

// ─── Drivers ───

export const drivers = {
  async list(params?: { skip?: number; limit?: number; status?: string; search?: string }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.status) query.set('status', params.status);
    if (params?.search) query.set('search', params.search);
    const qs = query.toString();
    return request<{ drivers: Driver[]; total: number }>(`/drivers/${qs ? `?${qs}` : ''}`);
  },

  async get(id: number): Promise<Driver> {
    return request(`/drivers/${id}`);
  },

  async create(data: Partial<Driver>): Promise<Driver> {
    return request('/drivers/', { method: 'POST', body: JSON.stringify(data) });
  },

  async update(id: number, data: Partial<Driver>): Promise<Driver> {
    return request(`/drivers/${id}`, { method: 'PUT', body: JSON.stringify(data) });
  },

  async activate(id: number): Promise<Driver> {
    return request(`/drivers/${id}/activate`, { method: 'PUT' });
  },

  async suspend(id: number): Promise<Driver> {
    return request(`/drivers/${id}/suspend`, { method: 'PUT' });
  },

  async stats(): Promise<DriverStats> {
    return request('/drivers/stats');
  },
};

// ─── Tracking ───

export const tracking = {
  async fleetLocations(): Promise<VehicleLocation[]> {
    return request('/tracking/fleet/locations');
  },

  async vehicleHistory(vehicleId: number, start?: string, end?: string) {
    const query = new URLSearchParams();
    if (start) query.set('start', start);
    if (end) query.set('end', end);
    const qs = query.toString();
    return request<any[]>(`/tracking/vehicle/${vehicleId}/history${qs ? `?${qs}` : ''}`);
  },

  async fleetOverview(): Promise<FleetOverview> {
    return request('/tracking/fleet/overview');
  },

  async listGeofences(): Promise<Geofence[]> {
    return request('/tracking/geofences');
  },

  async createGeofence(data: Partial<Geofence>): Promise<Geofence> {
    return request('/tracking/geofences', { method: 'POST', body: JSON.stringify(data) });
  },

  connectWebSocket(onMessage: (data: any) => void): WebSocket | null {
    if (typeof window === 'undefined') return null;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const ws = new WebSocket(`${protocol}//${window.location.hostname}:8000/api/v1/tracking/ws/fleet`);
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        onMessage(data);
      } catch (e) {
        console.error('WebSocket parse error:', e);
      }
    };
    ws.onerror = (e) => console.error('WebSocket error:', e);
    return ws;
  },
};

// ─── Users ───

export const users = {
  async list(params?: { skip?: number; limit?: number }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    const qs = query.toString();
    return request<{ users: User[]; total: number }>(`/users/${qs ? `?${qs}` : ''}`);
  },

  async create(data: { email: string; full_name: string; password: string; role: string; phone?: string }): Promise<User> {
    return request('/users/', { method: 'POST', body: JSON.stringify(data) });
  },

  async update(id: number, data: Partial<User>): Promise<User> {
    return request(`/users/${id}`, { method: 'PUT', body: JSON.stringify(data) });
  },
};

// ─── Assignments ───

export interface Assignment {
  id: number;
  vehicle_id: number;
  driver_id: number;
  start_date: string;
  expected_end_date: string | null;
  actual_end_date: string | null;
  is_active: boolean;
  assignment_notes: string | null;
  end_reason: string | null;
  end_notes: string | null;
  assigned_by_user_id: number | null;
  ended_by_user_id: number | null;
  created_at: string;
  vehicle_plate: string | null;
  vehicle_make_model: string | null;
  driver_name: string | null;
  driver_phone: string | null;
}

export const assignments = {
  async list(params?: { active_only?: boolean; skip?: number; limit?: number }) {
    const query = new URLSearchParams();
    if (params?.active_only) query.set('active_only', 'true');
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    const qs = query.toString();
    return request<{ assignments: Assignment[]; total: number }>(`/assignments/${qs ? `?${qs}` : ''}`);
  },

  async active(): Promise<Assignment[]> {
    return request('/assignments/active');
  },

  async create(data: {
    vehicle_id: number;
    driver_id: number;
    start_date: string;
    expected_end_date?: string;
    assignment_notes?: string;
  }): Promise<Assignment> {
    return request('/assignments/', { method: 'POST', body: JSON.stringify(data) });
  },

  async end(id: number, data: { end_reason: string; end_notes?: string }): Promise<Assignment> {
    return request(`/assignments/${id}/end`, { method: 'PUT', body: JSON.stringify(data) });
  },

  async vehicleHistory(vehicleId: number): Promise<Assignment[]> {
    return request(`/assignments/vehicle/${vehicleId}`);
  },

  async driverHistory(driverId: number): Promise<Assignment[]> {
    return request(`/assignments/driver/${driverId}`);
  },
};

// ─── Trips ───

export interface Trip {
  id: number;
  status: string;
  rider_name: string | null;
  rider_phone: string | null;
  pickup_address: string | null;
  pickup_lat: number;
  pickup_lng: number;
  destination_address: string | null;
  destination_lat: number;
  destination_lng: number;
  driver_id: number | null;
  vehicle_id: number | null;
  estimated_distance_km: number | null;
  estimated_fare: number | null;
  actual_distance_km: number | null;
  actual_fare: number | null;
  payment_method: string | null;
  payment_status: string;
  notes: string | null;
  cancellation_reason: string | null;
  cancellation_fee: number | null;
  created_by: string;
  requested_at: string | null;
  dispatched_at: string | null;
  driver_en_route_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  driver_name: string | null;
  vehicle_plate: string | null;
}

export interface TripStats {
  total_trips: number;
  requested: number;
  dispatched: number;
  in_progress: number;
  completed_today: number;
  cancelled_today: number;
  revenue_today: number;
}

export interface EligibleDriver {
  driver_id: number;
  driver_name: string;
  vehicle_id: number;
  vehicle_plate: string;
  vehicle_make_model: string;
  current_soc: number | null;
  distance_to_pickup_km: number | null;
}

export interface FareEstimate {
  estimated_distance_km: number;
  estimated_fare: number;
  base_fare: number;
  per_km_rate: number;
  min_fare: number;
  fare_config_name: string;
}

export const trips = {
  async list(params?: { status?: string; skip?: number; limit?: number }) {
    const query = new URLSearchParams();
    if (params?.status) query.set('status', params.status);
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    const qs = query.toString();
    return request<{ trips: Trip[]; total: number }>(`/trips/${qs ? `?${qs}` : ''}`);
  },

  async active(): Promise<Trip[]> {
    return request('/trips/active');
  },

  async get(id: number): Promise<Trip> {
    return request(`/trips/${id}`);
  },

  async create(data: {
    rider_name?: string;
    rider_phone?: string;
    pickup_lat: number;
    pickup_lng: number;
    pickup_address?: string;
    destination_lat: number;
    destination_lng: number;
    destination_address?: string;
    payment_method?: string;
    notes?: string;
    driver_id?: number;
  }): Promise<Trip> {
    return request('/trips/', { method: 'POST', body: JSON.stringify(data) });
  },

  async dispatch(tripId: number, driverId: number): Promise<Trip> {
    return request(`/trips/${tripId}/dispatch`, { method: 'PUT', body: JSON.stringify({ driver_id: driverId }) });
  },

  async updateStatus(tripId: number, status: string, actualDistanceKm?: number): Promise<Trip> {
    return request(`/trips/${tripId}/status`, {
      method: 'PUT',
      body: JSON.stringify({ status, actual_distance_km: actualDistanceKm }),
    });
  },

  async cancel(tripId: number, reason: string): Promise<Trip> {
    return request(`/trips/${tripId}/cancel`, { method: 'PUT', body: JSON.stringify({ cancellation_reason: reason }) });
  },

  async stats(): Promise<TripStats> {
    return request('/trips/stats');
  },

  async estimateFare(pickup_lat: number, pickup_lng: number, dest_lat: number, dest_lng: number): Promise<FareEstimate> {
    return request('/trips/estimate-fare', {
      method: 'POST',
      body: JSON.stringify({ pickup_lat, pickup_lng, destination_lat: dest_lat, destination_lng: dest_lng }),
    });
  },

  async eligibleDrivers(pickup_lat: number, pickup_lng: number): Promise<EligibleDriver[]> {
    return request('/trips/eligible-drivers', {
      method: 'POST',
      body: JSON.stringify({ pickup_lat, pickup_lng, destination_lat: pickup_lat, destination_lng: pickup_lng }),
    });
  },
};
// Add these types and exports to your existing api.ts

// ============ TYPES ============

export interface BankInstitution {
  id: number;
  bank_name: string;
  bank_code?: string;
  bank_short_name?: string;
  contact_email?: string;
  contact_phone?: string;
  contact_person_name?: string;
  business_address?: string;
  partnership_status: string;
  partnership_start_date?: string;
  commission_rate?: number;
  notes?: string;
  created_at: string;
  updated_at: string;
}

export interface BankUser {
  id: number;
  bank_institution_id: number;
  bank_name?: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  role: string;
  is_active: boolean;
  notes?: string;
  created_at: string;
}

export interface BankCustomer {
  id: number;
  bank_institution_id: number;
  bank_name?: string;
  onboarded_by_bank_user_id: number;
  onboarded_by_name?: string;
  first_name: string;
  last_name: string;
  phone: string;
  email?: string;
  date_of_birth?: string;
  address?: string;
  nin?: string;
  bvn?: string;
  nin_verified: boolean;
  bvn_verified: boolean;
  verification_status: string;
  application_status: string;
  product_type?: string;
  emergency_contact_name?: string;
  emergency_contact_phone?: string;
  notes?: string;
  created_at: string;
}

export interface BankCustomerStats {
  total_customers: number;
  verified: number;
  pending: number;
  rejected: number;
  by_bank: Array<{ bank_name: string; count: number }>;
}

// ============ API FUNCTIONS ============

// Bank Institutions
export const bankInstitutions = {
  async list(params?: { skip?: number; limit?: number; status?: string; search?: string }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.status) query.set('status', params.status);
    if (params?.search) query.set('search', params.search);
    const qs = query.toString();
    return request<{ institutions: BankInstitution[]; total: number }>(
      `/admin/bank-institutions/${qs ? `?${qs}` : ''}`
    );
  },

  async get(id: number): Promise<BankInstitution> {
    return request(`/admin/bank-institutions/${id}`);
  },

  async create(data: any): Promise<BankInstitution> {
    return request('/admin/bank-institutions/', { method: 'POST', body: JSON.stringify(data) });
  },

  async update(id: number, data: any): Promise<BankInstitution> {
    return request(`/admin/bank-institutions/${id}`, { method: 'PUT', body: JSON.stringify(data) });
  },
};

// Bank Users
export const bankUsers = {
  async list(params?: { skip?: number; limit?: number; bank_id?: number; is_active?: boolean; search?: string }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.bank_id) query.set('bank_id', String(params.bank_id));
    if (params?.is_active !== undefined) query.set('is_active', String(params.is_active));
    if (params?.search) query.set('search', params.search);
    const qs = query.toString();
    return request<{ users: BankUser[]; total: number }>(`/admin/bank-users/${qs ? `?${qs}` : ''}`);
  },

  async create(data: any): Promise<BankUser> {
    return request('/admin/bank-users/', { method: 'POST', body: JSON.stringify(data) });
  },

  async toggleStatus(id: number): Promise<BankUser> {
    return request(`/admin/bank-users/${id}/toggle-status`, { method: 'PUT' });
  },
};

// Bank Customers
export const bankCustomers = {
  async list(params?: { 
    skip?: number; 
    limit?: number; 
    bank_id?: number; 
    verification_status?: string;
    application_status?: string;
    search?: string;
  }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.bank_id) query.set('bank_id', String(params.bank_id));
    if (params?.verification_status) query.set('verification_status', params.verification_status);
    if (params?.application_status) query.set('application_status', params.application_status);
    if (params?.search) query.set('search', params.search);
    const qs = query.toString();
    return request<{ customers: BankCustomer[]; total: number }>(`/admin/bank-customers/${qs ? `?${qs}` : ''}`);
  },

  async get(id: number): Promise<BankCustomer> {
    return request(`/admin/bank-customers/${id}`);
  },

  async stats(): Promise<BankCustomerStats> {
    return request('/admin/bank-customers/stats');
  },
};
// Add this to your frontend/src/lib/api.ts file

// ============ Bank Customer Types ============
// Find the Bank interface and update it to include all fields
export interface Bank {
  id: number;
  first_name: string;
  last_name: string;
  phone: string;
  email: string | null;
  bank_name: string;
  nin: string | null;
  bvn: string | null;
  nin_verified: boolean;
  date_of_birth?: string | null;      // Add this
  address?: string | null;            // Add this (fixes the error)
  profile_photo_url?: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  notes: string | null;
  created_at: string;
}

export interface BankListResponse {
  banks: Bank[];
  total: number;
}

// frontend/src/lib/api.ts - Add this
export interface VerifiedCustomer {
  id: number;
  first_name: string;
  last_name: string;
  phone: string;
  email: string | null;
  bank_name: string;
  onboarded_by: string;
  verified_by: string | null;
  verification_date: string | null;
  created_at: string;
}

export interface VerifiedCustomerListResponse {
  customers: VerifiedCustomer[];
  total: number;
}

export const banks = {
  async list(params?: { skip?: number; limit?: number; bank_id?: number; search?: string }) {
    const query = new URLSearchParams();
    if (params?.skip) query.set('skip', String(params.skip));
    if (params?.limit) query.set('limit', String(params.limit));
    if (params?.bank_id) query.set('bank_id', String(params.bank_id));
    if (params?.search) query.set('search', params.search);
    const qs = query.toString();
    return request<VerifiedCustomerListResponse>(`/banks/${qs ? `?${qs}` : ''}`);
  },
  
  async getStats(): Promise<any> {
    return request('/banks/stats');
  }
};