"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, KeyRound, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { NavSection, ProviderInfo } from "@/lib/types";

interface UsageSummary {
  total_estimated_cost_usd: number;
  by_provider: Record<string, { calls: number; units: number; cost_usd: number; failures: number }>;
  recent_logs: Array<{
    id: string;
    provider: string;
    operation: string;
    units: number;
    estimated_cost_usd: number;
    status: string;
    details: string;
  }>;
}

export function AIModelsView({
  providers,
  onRefresh,
  onNavigate,
}: {
  providers: ProviderInfo[];
  onRefresh: () => Promise<void>;
  onNavigate: (section: NavSection) => void;
}) {
  const [usage, setUsage] = useState<UsageSummary | null>(null);

  useEffect(() => {
    apiFetch<UsageSummary>("/api/models/usage").then(setUsage).catch(() => {});
  }, []);

  const groups: Array<{ title: string; category: "llm" | "visual" | "tts" }> = [
    { title: "Script & Story LLM Providers", category: "llm" },
    { title: "Roblox Visual & Video Generation Providers", category: "visual" },
    { title: "AI Voice & Text-to-Speech Providers", category: "tts" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white">Modular AI Models & Quotas</h2>
          <p className="text-xs text-slate-400">
            Swap local, self-hosted, or cloud AI providers without changing the pipeline. Failures are reported honestly.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={onRefresh}
            className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Check Provider Health
          </button>
          <button
            onClick={() => onNavigate("settings")}
            className="px-3.5 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            <KeyRound className="w-3.5 h-3.5" /> Configure API Keys
          </button>
        </div>
      </div>

      {groups.map((grp) => (
        <div key={grp.category} className="space-y-3">
          <h3 className="text-sm font-bold text-violet-300 uppercase tracking-wider">{grp.title}</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {providers
              .filter((p) => p.category === grp.category)
              .map((p) => (
                <div key={p.id} className="glass-panel rounded-2xl p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Cpu className="w-4 h-4 text-blue-400" />
                      <h4 className="text-sm font-bold text-white">{p.name}</h4>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                          p.is_paid
                            ? "bg-amber-500/20 text-amber-300"
                            : "bg-emerald-500/20 text-emerald-300"
                        }`}
                      >
                        {p.is_paid ? "Paid API" : p.self_hosted ? "Self-Hosted / Local" : "Free"}
                      </span>
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                          p.status === "ready"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        {p.status}
                      </span>
                    </div>
                  </div>
                  <p className="text-xs text-slate-300">{p.description}</p>
                  <div className="text-[11px] text-slate-400 flex items-center justify-between pt-1 border-t border-slate-800/80">
                    <span className="flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5 text-violet-400" /> {p.status_detail}
                    </span>
                    <span>{p.quota_note}</span>
                  </div>
                </div>
              ))}
          </div>
        </div>
      ))}

      {usage && (
        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              Provider Usage & Quota Accounting
            </h3>
            <span className="text-xs font-mono text-emerald-300">
              Total Estimated External Spend: ${usage.total_estimated_cost_usd.toFixed(4)}
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {Object.entries(usage.by_provider).map(([prov, stats]) => (
              <div key={prov} className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 text-xs">
                <p className="font-bold text-white">{prov}</p>
                <p className="text-slate-400 mt-1">
                  Calls: {stats.calls} • Units: {stats.units} • Failures: {stats.failures} • $
                  {stats.cost_usd.toFixed(4)}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
