"use client";
import { useState } from "react";
import { Sidebar } from "./components/Sidebar";
import { ChatArea } from "./components/ChatArea";

// Mock Tokens (Ideally these come from Phase 4 Auth)
const MOCK_TOKENS: Record<string, string> = {
  admin: "ey...admin_token", // In reality, fetch from AuthManager
  sales_rep: "ey...sales_token",
  accountant: "ey...accountant_token",
};

export default function Home() {
  const [role, setRole] = useState<string | null>(null);
  const [domain, setDomain] = useState("general");

  // Simple Login Screen
  if (!role) {
    return (
      <div className="h-screen flex items-center justify-center bg-slate-100">
        <div className="bg-white p-8 rounded-xl shadow-lg w-96">
          <h1 className="text-2xl font-bold mb-6 text-center text-slate-800">
            Enterprise Login
          </h1>
          <div className="space-y-3">
            {["admin", "sales_rep", "accountant"].map((r) => (
              <button
                key={r}
                onClick={() => setRole(r)}
                className="w-full p-3 bg-slate-100 hover:bg-brand-50 text-brand-700 font-semibold rounded-lg capitalize border border-slate-200"
              >
                Login as {r.replace("_", " ")}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar currentDomain={domain} setDomain={setDomain} userRole={role} />
      <ChatArea
        domain={domain}
        token={role} // Passing role as token for Mock Security Gate
      />
    </div>
  );
}
