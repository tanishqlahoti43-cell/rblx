"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AIModelsView } from "@/components/AIModelsView";
import { AuthModal } from "@/components/AuthModal";
import { AutonomousAgentView } from "@/components/AutonomousAgentView";
import { CreateVideoView } from "@/components/CreateVideoView";
import { HomeView } from "@/components/HomeView";
import { ProjectsView } from "@/components/ProjectsView";
import { ScriptGeneratorView } from "@/components/ScriptGeneratorView";
import { ScriptLibraryView } from "@/components/ScriptLibraryView";
import { SettingsView } from "@/components/SettingsView";
import { Sidebar } from "@/components/Sidebar";
import { VideoEditorView } from "@/components/VideoEditorView";
import { VoiceLibraryView } from "@/components/VoiceLibraryView";
import { apiFetch, connectEventsWS, getToken, setToken } from "@/lib/api";
import {
  AgentRun,
  ApiKeyItem,
  AudioAsset,
  CharacterPreset,
  JobItem,
  NavSection,
  Project,
  ProviderInfo,
  ScriptItem,
  StorageStats,
  TemplateItem,
  User,
  UserSettingsData,
  VoicePreset,
} from "@/lib/types";

export default function StudioApp() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [section, setSection] = useState<NavSection>("home");
  const [editorProjectId, setEditorProjectId] = useState<string | null>(null);

  const [projects, setProjects] = useState<Project[]>([]);
  const [scripts, setScripts] = useState<ScriptItem[]>([]);
  const [voices, setVoices] = useState<VoicePreset[]>([]);
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [templates, setTemplates] = useState<TemplateItem[]>([]);
  const [characters, setCharacters] = useState<CharacterPreset[]>([]);
  const [audioAssets, setAudioAssets] = useState<AudioAsset[]>([]);
  const [agentRuns, setAgentRuns] = useState<AgentRun[]>([]);
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [settings, setSettings] = useState<UserSettingsData | null>(null);
  const [apiKeys, setApiKeys] = useState<ApiKeyItem[]>([]);
  const [storage, setStorage] = useState<StorageStats | null>(null);

  const refreshProjects = useCallback(async () => {
    const data = await apiFetch<Project[]>("/api/projects");
    setProjects(data);
  }, []);

  const refreshScripts = useCallback(async () => {
    const data = await apiFetch<ScriptItem[]>("/api/scripts");
    setScripts(data);
  }, []);

  const refreshLibrary = useCallback(async () => {
    const data = await apiFetch<{
      templates: TemplateItem[];
      characters: CharacterPreset[];
      audio_assets: AudioAsset[];
      storage: StorageStats;
    }>("/api/library/overview");
    setTemplates(data.templates);
    setCharacters(data.characters);
    setAudioAssets(data.audio_assets);
    setStorage(data.storage);
  }, []);

  const refreshProviders = useCallback(async () => {
    const data = await apiFetch<ProviderInfo[]>("/api/models/providers");
    setProviders(data);
  }, []);

  const refreshAgent = useCallback(async () => {
    const [runsData, jobsData] = await Promise.all([
      apiFetch<AgentRun[]>("/api/agent/runs"),
      apiFetch<JobItem[]>("/api/agent/jobs"),
    ]);
    setAgentRuns(runsData);
    setJobs(jobsData);
  }, []);

  const refreshSettings = useCallback(async () => {
    const data = await apiFetch<{
      settings: UserSettingsData;
      api_keys: ApiKeyItem[];
      storage: StorageStats;
    }>("/api/settings");
    setSettings(data.settings);
    setApiKeys(data.api_keys);
    setStorage(data.storage);
  }, []);

  const bootstrapAll = useCallback(async () => {
    await Promise.all([
      refreshProjects(),
      refreshScripts(),
      refreshLibrary(),
      refreshProviders(),
      refreshAgent(),
      refreshSettings(),
      apiFetch<VoicePreset[]>("/api/voices").then(setVoices),
    ]);
  }, [
    refreshProjects,
    refreshScripts,
    refreshLibrary,
    refreshProviders,
    refreshAgent,
    refreshSettings,
  ]);

  useEffect(() => {
    const tok = getToken();
    if (!tok) {
      Promise.resolve().then(() => setCheckingAuth(false));
      return;
    }
    apiFetch<User>("/api/auth/me")
      .then((u) => {
        setUser(u);
        return bootstrapAll();
      })
      .catch(() => setToken(null))
      .finally(() => setCheckingAuth(false));
  }, [bootstrapAll]);

  useEffect(() => {
    if (!user) return;
    const ws = connectEventsWS((event, data) => {
      if (event === "project_progress") {
        const pid = String(data.project_id || "");
        setProjects((prev) =>
          prev.map((p) =>
            p.id === pid
              ? {
                  ...p,
                  status: (data.status as Project["status"]) || p.status,
                  current_stage: String(data.stage || p.current_stage),
                  progress: Number(data.progress ?? p.progress),
                  render_logs: [
                    ...(p.render_logs || []),
                    {
                      stage: String(data.stage || ""),
                      progress: Number(data.progress ?? 0),
                      message: String(data.message || ""),
                    },
                  ],
                }
              : p
          )
        );
        if (data.status === "completed" || data.status === "failed") {
          refreshProjects();
          refreshAgent();
        }
      } else if (event === "agent_update") {
        refreshAgent();
        refreshProjects();
      } else if (event === "autonomous_script_created") {
        refreshScripts();
      }
    });

    const poller = setInterval(() => {
      refreshProjects().catch(() => {});
    }, 5000);

    return () => {
      clearInterval(poller);
      ws?.close();
    };
  }, [user, refreshProjects, refreshAgent, refreshScripts]);

  function handleNavigate(target: NavSection, projectId?: string) {
    if (projectId) setEditorProjectId(projectId);
    setSection(target);
  }

  async function handleQuickGenerate(
    prompt: string,
    aspectRatio: "9:16" | "16:9" | "1:1"
  ): Promise<Project | null> {
    const proj = await apiFetch<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify({ prompt, aspect_ratio: aspectRatio }),
    });
    setProjects((prev) => [proj, ...prev]);
    return proj;
  }

  async function handleApprovePaidProject(projectId: string) {
    await apiFetch(`/api/projects/${projectId}/approve`, { method: "POST" });
    await refreshProjects();
  }

  if (checkingAuth) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-400">
        Loading Roblox AI Video Studio...
      </div>
    );
  }

  if (!user) {
    return (
      <AuthModal
        onAuthenticated={(u) => {
          setUser(u);
          bootstrapAll();
        }}
      />
    );
  }

  const activeJobsCount = projects.filter((p) => p.status === "running" || p.status === "queued").length;

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      <Sidebar
        active={section}
        onSelect={handleNavigate}
        user={user}
        activeJobsCount={activeJobsCount}
        onLogout={() => {
          setToken(null);
          setUser(null);
        }}
      />

      <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">
        {section === "home" && (
          <HomeView
            projects={projects}
            templates={templates}
            onQuickGenerate={handleQuickGenerate}
            onNavigate={handleNavigate}
            onApprovePaid={handleApprovePaidProject}
          />
        )}
        {section === "create" && (
          <CreateVideoView
            providers={providers}
            audioAssets={audioAssets}
            onCreated={(proj) => setProjects((prev) => [proj, ...prev])}
            onNavigate={handleNavigate}
          />
        )}
        {section === "scripts" && (
          <ScriptGeneratorView
            scripts={scripts}
            providers={providers}
            settings={settings}
            onScriptsCreated={(items) => setScripts((prev) => [...items, ...prev])}
            onScriptUpdated={(item) =>
              setScripts((prev) => prev.map((s) => (s.id === item.id ? item : s)))
            }
            onProjectCreated={(proj) => setProjects((prev) => [proj, ...prev])}
            onNavigate={handleNavigate}
            onSettingsUpdated={refreshSettings}
          />
        )}
        {section === "agent" && (
          <AutonomousAgentView
            runs={agentRuns}
            jobs={jobs}
            providers={providers}
            onRefresh={refreshAgent}
            onNavigate={handleNavigate}
          />
        )}
        {section === "editor" && (
          <VideoEditorView
            projects={projects}
            selectedProjectId={editorProjectId}
            onSelectProject={setEditorProjectId}
            audioAssets={audioAssets}
            voices={voices}
            onRefreshProjects={refreshProjects}
          />
        )}
        {section === "projects" && (
          <ProjectsView
            projects={projects}
            onRefresh={refreshProjects}
            onNavigate={handleNavigate}
          />
        )}
        {section === "script_library" && (
          <ScriptLibraryView
            scripts={scripts}
            characters={characters}
            audioAssets={audioAssets}
            templates={templates}
            onRefreshLibrary={refreshLibrary}
            onRefreshScripts={refreshScripts}
            onProjectCreated={(proj) => setProjects((prev) => [proj, ...prev])}
            onNavigate={handleNavigate}
          />
        )}
        {section === "voice_library" && <VoiceLibraryView voices={voices} />}
        {section === "ai_models" && (
          <AIModelsView
            providers={providers}
            onRefresh={refreshProviders}
            onNavigate={handleNavigate}
          />
        )}
        {section === "settings" && (
          <SettingsView
            settings={settings}
            apiKeys={apiKeys}
            storage={storage}
            onRefresh={refreshSettings}
          />
        )}
      </main>
    </div>
  );
}
