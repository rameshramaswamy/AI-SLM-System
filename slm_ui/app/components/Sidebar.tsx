import React from "react";
import {
  LayoutDashboard,
  Receipt,
  DollarSign,
  ShieldAlert,
  Megaphone,
} from "lucide-react";

const domains = [
  { id: "general", name: "General Assistant", icon: LayoutDashboard },
  { id: "accounting", name: "Accounting", icon: Receipt },
  { id: "sales", name: "Sales & CRM", icon: DollarSign },
  { id: "auditing", name: "Audit & Compliance", icon: ShieldAlert },
  { id: "marketing", name: "Marketing", icon: Megaphone },
];

export function Sidebar({ currentDomain, setDomain, userRole }: any) {
  return (
    <div className="w-64 bg-slate-900 text-white h-screen p-4 flex flex-col">
      <div className="text-xl font-bold mb-8 text-brand-500">
        Enterprise SLM
      </div>

      <div className="space-y-2">
        <div className="text-xs uppercase text-slate-500 font-semibold mb-2">
          Domains
        </div>
        {domains.map((d) => (
          <button
            key={d.id}
            onClick={() => setDomain(d.id)}
            className={`w-full flex items-center gap-3 p-3 rounded-lg transition-colors ${
              currentDomain === d.id
                ? "bg-brand-600 text-white"
                : "hover:bg-slate-800 text-slate-300"
            }`}
          >
            <d.icon size={18} />
            <span className="text-sm font-medium">{d.name}</span>
          </button>
        ))}
      </div>

      <div className="mt-auto pt-4 border-t border-slate-700">
        <div className="text-xs text-slate-500">Logged in as</div>
        <div className="font-mono text-sm text-brand-300">{userRole}</div>
      </div>
    </div>
  );
}
