/** TypeScript domain types for unified Aanchal Portal pages integrated with :8020 backend. */

export type PortalRoute = 'landing' | 'mother' | 'asha' | 'doctor' | 'maps' | 'hospital';

export type UserRole = 'MOTHER' | 'ASHA' | 'DOCTOR' | 'ADMIN';

export interface AuthUser {
  id: string;
  fullName: string;
  mobileNumber: string;
  email?: string | null;
  role: UserRole;
  villageOrLocation: string;
  assignedAshaId?: string | null;
  isActive: boolean;
}

export interface PregnancySummary {
  id: string;
  motherId: string;
  gravida: number;
  para: number;
  eddDate?: string | null;
  gestationalWeeks: number;
  status: string;
  currentRiskLevel: 'URGENT' | 'MONITOR' | 'ROUTINE';
  currentRiskScore?: number | null;
}

export interface MotherProfile {
  id: string;
  userId?: string | null;
  careCardId: string;
  fullName: string;
  ageYears: number;
  mobileNumber: string;
  village: string;
  block?: string | null;
  district?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  bloodGroup?: string | null;
  preferredLanguage: string;
  assignedAshaId?: string | null;
  activePregnancy?: PregnancySummary | null;
}

export interface CheckupRecord {
  id: string;
  motherId: string;
  visitedAt: string;
  gestationalWeeks: number;
  systolicBp: number;
  diastolicBp: number;
  hemoglobinGdl: number;
  weightKg?: number | null;
  dangerSigns: string[];
  ashaNotes: string;
  aiRiskLevel: 'URGENT' | 'MONITOR' | 'ROUTINE';
  aiRiskScore?: number | null;
  aiTriggeredFactors: string[];
  aiRecommendedNextStep?: string | null;
  aiClinicalDisclaimer?: string | null;
}

export interface CheckupHistoryResponse {
  motherId: string;
  totalVisits: number;
  visits: CheckupRecord[];
}

export interface CareInstructionItem {
  id: string;
  referralId?: string | null;
  motherId: string;
  doctorId: string;
  instructionText: string;
  followUpWithinHours?: number | null;
  approvedByClinician: boolean;
  acknowledgedByAshaAt?: string | null;
  acknowledgedByMotherAt?: string | null;
  createdAt: string;
}

export interface HandoffBullet {
  section: string;
  summary: string;
}

export interface ReferralItem {
  id: string;
  motherId: string;
  motherName?: string | null;
  checkupId?: string | null;
  targetFacilityId?: string | null;
  targetFacilityName?: string | null;
  priority: 'URGENT' | 'MONITOR' | 'ROUTINE';
  status: string;
  triggerReason: string;
  aiRiskScore?: number | null;
  aiHandoffBullets?: HandoffBullet[] | null;
  aiFormattedBrief?: string | null;
  aiClinicalDisclaimer?: string | null;
  ashaNotes: string;
  distanceKm?: number | null;
  careInstructions: CareInstructionItem[];
  createdAt: string;
}

export interface VaccinationItem {
  id: string;
  motherId: string;
  newbornId?: string | null;
  vaccineName: string;
  doseLabel: string;
  dueDate: string;
  administeredAt?: string | null;
  status: 'UPCOMING' | 'COMPLETED' | 'OVERDUE' | 'SKIPPED';
  notes?: string | null;
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  category: string;
  isRead: boolean;
  createdAt: string;
}

export interface OfflineClinicalMutation {
  clientMutationId: string;
  entityType: 'checkup' | 'mother';
  clientUpdatedAt: string;
  summaryLabel: string;
  payload: Record<string, unknown>;
}
