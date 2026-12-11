"use client";

import React, { useState } from "react";
import { Lock, Sparkles } from "lucide-react";
import { apiFetch, setToken } from "@/lib/api";
import { User } from "@/lib/types";

interface AuthModalProps {
  onAuthenticated: (user: User) => void;
}

export function AuthModal({ onAuthenticated }: AuthModalProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const endpoint = mode === "login" ? "/api/auth/login" : "/api/auth/register";
      const body = mode === "login" ? { email, password } : { email, username, password };
      const res = await apiFetch<{ access_token: string; user: User }>(endpoint, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleQuickWorkspace() {
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: User }>("/api/auth/demo", {
        method: "POST",
      });
      setToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initialize workspace");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="glass-panel rounded-3xl p-8 max-w-md w-full shadow-2xl shadow-violet-950/50 border border-violet-500/20">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-violet-500 to-blue-500 flex items-center justify-center">
            <Sparkles className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Roblox AI Video Studio</h1>
            <p className="text-xs text-slate-400">Autonomous script-to-video production workspace</p>
          </div>
        </div>

        <button
          onClick={handleQuickWorkspace}
          disabled={loading}
          className="w-full mb-5 py-3 px-4 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 hover:from-violet-500 hover:to-blue-500 font-semibold text-sm text-white shadow-lg shadow-violet-600/30 transition disabled:opacity-50"
        >
          Enter Studio Creator Workspace (1-Click)
        </button>

        <div className="relative flex py-2 items-center mb-4">
          <div className="flex-grow border-t border-slate-700/70" />
          <span className="shrink mx-3 text-xs text-slate-400">or use your isolated account</span>
          <div className="flex-grow border-t border-slate-700/70" />
        </div>

        <div className="flex gap-2 mb-4 bg-slate-900/70 p-1 rounded-xl">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`flex-1 py-1.5 rounded-lg text-xs font-semibold ${
              mode === "login" ? "bg-violet-600 text-white" : "text-slate-400"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`flex-1 py-1.5 rounded-lg text-xs font-semibold ${
              mode === "register" ? "bg-violet-600 text-white" : "text-slate-400"
            }`}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {mode === "register" && (
            <input
              type="text"
              required
              placeholder="Creator Name"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white focus:outline-none focus:border-violet-500"
            />
          )}
          <input
            type="email"
            required
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white focus:outline-none focus:border-violet-500"
          />
          <input
            type="password"
            required
            minLength={6}
            placeholder="Password (min 6 chars)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white focus:outline-none focus:border-violet-500"
          />
          {error && (
            <p className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/30 rounded-lg px-3 py-2">
              {error}
            </p>
          )}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 text-sm font-semibold text-white flex items-center justify-center gap-2"
          >
            <Lock className="w-4 h-4" />
            {loading ? "Authenticating..." : mode === "login" ? "Sign In" : "Register & Enter"}
          </button>
        </form>
      </div>
    </div>
  );
}
