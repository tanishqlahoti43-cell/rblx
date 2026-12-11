"use client";

import React from "react";
import {
  Bot,
  Clapperboard,
  Cpu,
  FileText,
  FolderKanban,
  Home,
  Library,
  LogOut,
  Mic,
  Settings,
  Sparkles,
  Wand2,
} from "lucide-react";
import { NavSection, User } from "@/lib/types";

interface SidebarProps {
  active: NavSection;
  onSelect: (section: NavSection) => void;
  user: User;
  onLogout: () => void;
  activeJobsCount: number;
}

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "home", label: "Home", icon: Home },
  { id: "create", label: "Create Video", icon: Wand2 },
  { id: "scripts", label: "AI Script Generator", icon: Sparkles },
  { id: "agent", label: "Autonomous Agent", icon: Bot },
  { id: "editor", label: "Video Editor", icon: Clapperboard },
  { id: "projects", label: "My Projects", icon: FolderKanban },
  { id: "script_library", label: "Script Library", icon: Library },
  { id: "voice_library", label: "Voice Library", icon: Mic },
  { id: "ai_models", label: "AI Models", icon: Cpu },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar({ active, onSelect, user, onLogout, activeJobsCount }: SidebarProps) {
  return (
    <aside className="w-full lg:w-64 shrink-0 glass-panel border-r border-slate-800/80 flex flex-col justify-between p-4">
      <div>
        <div className="flex items-center gap-3 px-2 py-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-blue-500 flex items-center justify-center shadow-lg shadow-violet-500/30">
            <FileText className="w-5 h-5 text-white" />
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-tight text-white">ROBLOX AI STUDIO</h1>
            <p className="text-[11px] text-violet-300/80">Autonomous Video Engine</p>
          </div>
        </div>

        <nav className="grid grid-cols-2 sm:grid-cols-5 lg:grid-cols-1 gap-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = active === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelect(item.id)}
                className={`flex items-center justify-between gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? "bg-gradient-to-r from-violet-600/80 to-blue-600/80 text-white shadow-md shadow-violet-600/20 border border-violet-400/30"
                    : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2.5 truncate">
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </span>
                {item.id === "projects" && activeJobsCount > 0 && (
                  <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-blue-500/30 text-blue-200 border border-blue-400/40">
                    {activeJobsCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="mt-6 pt-4 border-t border-slate-800/80 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-white truncate">{user.username}</p>
          <p className="text-[11px] text-slate-400 truncate">{user.email}</p>
        </div>
        <button
          onClick={onLogout}
          title="Sign out"
          className="p-2 rounded-lg text-slate-400 hover:text-rose-300 hover:bg-rose-500/10 transition"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </aside>
  );
}
