export type NavSection =
  | "home"
  | "create"
  | "scripts"
  | "agent"
  | "editor"
  | "projects"
  | "script_library"
  | "voice_library"
  | "ai_models"
  | "settings";

export interface User {
  id: string;
  email: string;
  username: string;
  created_at: string;
}

export interface Scene {
  id: string;
  project_id: string;
  order_index: number;
  title: string;
  visual_prompt: string;
  camera_motion: string;
  environment: string;
  speaker: string;
  dialogue: string;
  emotion: string;
  voice_preset_id: string | null;
  voice_speed: number;
  voice_volume: number;
  sfx_asset_id: string | null;
  transition: string;
  duration_sec: number;
  trim_start_sec: number;
  trim_end_sec: number;
  visual_path: string | null;
  audio_path: string | null;
  clip_path: string | null;
  status: string;
  error_message: string | null;
}

export interface Project {
  id: string;
  script_id: string | null;
  title: string;
  prompt: string;
  genre: string;
  style: string;
  aspect_ratio: "9:16" | "16:9" | "1:1";
  status: "queued" | "running" | "awaiting_approval" | "completed" | "failed" | "cancelled";
  current_stage: string;
  progress: number;
  llm_provider: string;
  visual_provider: string;
  tts_provider: string;
  bgm_asset_id: string | null;
  bgm_volume: number;
  subtitle_style: string;
  video_path: string | null;
  thumbnail_path: string | null;
  duration_sec: number;
  error_message: string | null;
  render_logs: Array<{ stage: string; progress: number; message: string }>;
  metadata_json: Record<string, unknown>;
  created_at: string | null;
  updated_at: string | null;
  scene_count: number;
  scenes?: Scene[];
}

export interface ScriptItem {
  id: string;
  title: string;
  prompt: string;
  genre: string;
  format_type: string;
  target_duration_sec: number;
  hook: string;
  plot_twist: string;
  description: string;
  tags: string[];
  hashtags: string[];
  characters: Array<{ name: string; role: string }>;
  scenes_json: Array<Record<string, unknown>>;
  full_text: string;
  source: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface VoicePreset {
  id: string;
  name: string;
  provider: string;
  provider_voice_id: string;
  gender: string;
  accent: string;
  style: string;
  default_speed: number;
  default_pitch: string;
  sample_text: string;
  description: string;
}

export interface CharacterPreset {
  id: string;
  user_id: string | null;
  name: string;
  role: string;
  appearance_json: Record<string, string>;
  default_voice_preset_id: string | null;
  backstory: string;
}

export interface AudioAsset {
  id: string;
  name: string;
  kind: "bgm" | "sfx";
  genre: string;
  duration_sec: number;
  license_info: string;
}

export interface TemplateItem {
  id: string;
  name: string;
  category: string;
  description: string;
  prompt_template: string;
  default_style: string;
  default_aspect_ratio: "9:16" | "16:9" | "1:1";
  default_duration_sec: number;
  scenes_hint: number;
}

export interface ProviderInfo {
  id: string;
  name: string;
  category: "llm" | "visual" | "tts";
  is_paid: boolean;
  requires_key: boolean;
  self_hosted: boolean;
  description: string;
  quota_note: string;
  status: string;
  status_detail: string;
}

export interface AgentRun {
  id: string;
  instruction: string;
  mode: "single" | "batch";
  topics_json: string[];
  status: string;
  requires_paid_approval: boolean;
  paid_services_requested: string[];
  approved_paid: boolean;
  trace_json: Array<{ timestamp: string; step: string; detail: string; status: string }>;
  created_project_ids: string[];
  error_message: string | null;
  created_at: string | null;
}

export interface JobItem {
  id: string;
  project_id: string | null;
  agent_run_id: string | null;
  job_type: string;
  status: string;
  attempts: number;
  max_attempts: number;
  error_message: string | null;
  approval_reason: string | null;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
}

export interface UserSettingsData {
  default_llm_provider: string;
  default_visual_provider: string;
  default_tts_provider: string;
  default_aspect_ratio: "9:16" | "16:9" | "1:1";
  max_concurrency: number;
  max_retries: number;
  auto_approve_paid: boolean;
  autonomous_script_enabled: boolean;
  autonomous_script_interval_sec: number;
  autonomous_script_topic: string;
  storage_quota_mb: number;
}

export interface ApiKeyItem {
  id: string;
  provider: string;
  key_hint: string;
  extra_config: Record<string, unknown>;
  is_enabled: boolean;
  updated_at: string;
}

export interface StorageStats {
  backend: string;
  total_bytes: number;
  total_mb: number;
  by_folder_mb: Record<string, number>;
}
