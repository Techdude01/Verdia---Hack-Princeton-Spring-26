"use client";

import { Shield, Lock, CheckCircle, Eye, EyeOff } from "lucide-react";

export function PrivacySplitPanel() {
  return (
    <div className="panel-glass p-8 transition-smooth">
      <div className="text-center mb-8">
        <div className="inline-flex items-center gap-2 px-4 py-2 bg-electric/10 border border-electric/30 rounded-full mb-4">
          <Shield className="w-4 h-4 text-electric" />
          <span className="text-xs uppercase tracking-wider text-electric font-semibold">
            Zero-Knowledge Verified
          </span>
        </div>
        <h2 className="text-2xl font-bold text-slate-200">
          Your Privacy Shield
        </h2>
        <p className="text-slate-400 text-sm mt-2">
          Complete transparency about what data is shared
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* What Insurer Sees */}
        <div className="bg-electric/5 border-2 border-electric/30 rounded-xl p-6">
          <div className="flex items-center gap-3 mb-6">
            <div className="w-10 h-10 rounded-full bg-electric/20 flex items-center justify-center">
              <Eye className="w-5 h-5 text-electric" />
            </div>
            <div>
              <h3 className="font-semibold text-slate-200">What Your Insurer Sees</h3>
              <p className="text-xs text-slate-400">Verified signals only</p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-start gap-3">
              <CheckCircle className="w-5 h-5 text-electric flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-200">Compliance Score</div>
                <div className="text-sm text-slate-400">Cryptographic proof of behavior</div>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <CheckCircle className="w-5 h-5 text-electric flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-200">Verified Status</div>
                <div className="text-sm text-slate-400">Green checkmark = authenticated</div>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <CheckCircle className="w-5 h-5 text-electric flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-200">Risk Band</div>
                <div className="text-sm text-slate-400">Normal / Prediabetic / Diabetic</div>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <CheckCircle className="w-5 h-5 text-electric flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-200">Premium Adjustment</div>
                <div className="text-sm text-slate-400">Calculated credit amount</div>
              </div>
            </div>
          </div>

          <div className="mt-6 p-4 bg-slate-900/50 rounded-lg border border-electric/20">
            <div className="text-xs uppercase tracking-wider text-electric mb-2">Example</div>
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-300">Member #4721</span>
              <CheckCircle className="w-6 h-6 text-electric" />
            </div>
            <div className="text-2xl font-bold text-electric mt-2">92.3</div>
            <div className="text-xs text-slate-400 mt-1">Compliance Score</div>
          </div>
        </div>

        {/* What Stays Private */}
        <div className="bg-slate-900/50 border-2 border-slate-700/50 rounded-xl p-6">
          <div className="flex items-center gap-3 mb-6">
            <div className="w-10 h-10 rounded-full bg-slate-700/50 flex items-center justify-center">
              <EyeOff className="w-5 h-5 text-slate-400" />
            </div>
            <div>
              <h3 className="font-semibold text-slate-200">What Stays Private</h3>
              <p className="text-xs text-slate-400">Never shared with insurer</p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="flex items-start gap-3">
              <Lock className="w-5 h-5 text-slate-500 flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-300">Specific Food Items</div>
                <div className="text-sm text-slate-500">Individual purchase details</div>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Lock className="w-5 h-5 text-slate-500 flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-300">Merchants & Stores</div>
                <div className="text-sm text-slate-500">Where you shop</div>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Lock className="w-5 h-5 text-slate-500 flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-300">Purchase Timestamps</div>
                <div className="text-sm text-slate-500">Exact transaction times</div>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Lock className="w-5 h-5 text-slate-500 flex-shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-slate-300">AI Reasoning</div>
                <div className="text-sm text-slate-500">Metabolic impact analysis</div>
              </div>
            </div>
          </div>

          <div className="mt-6 p-4 bg-slate-800/50 rounded-lg border border-slate-700/50 relative overflow-hidden">
            <div className="text-xs uppercase tracking-wider text-slate-500 mb-2">Example</div>
            <div className="filter blur-sm select-none">
              <div className="text-sm text-slate-400 mb-1">• 2x Organic Spinach - Whole Foods</div>
              <div className="text-sm text-slate-400 mb-1">• 1x Wild Salmon - Trader Joe&apos;s</div>
              <div className="text-sm text-slate-400 mb-1">• 3x Greek Yogurt - Target</div>
            </div>
            <div className="absolute inset-0 flex items-center justify-center bg-slate-900/70">
              <div className="flex items-center gap-2 text-slate-400">
                <Lock className="w-4 h-4" />
                <span className="text-xs font-semibold">ENCRYPTED</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-8 p-6 bg-slate-900/50 border border-electric/20 rounded-lg">
        <h4 className="font-semibold text-slate-200 mb-3">How It Works</h4>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div>
            <div className="text-electric font-semibold mb-1">1. You Purchase Food</div>
            <div className="text-slate-400">
              Connected accounts automatically sync transactions
            </div>
          </div>
          <div>
            <div className="text-electric font-semibold mb-1">2. AI Scores Locally</div>
            <div className="text-slate-400">
              Metabolic impact calculated in secure environment
            </div>
          </div>
          <div>
            <div className="text-electric font-semibold mb-1">3. Proof Shared</div>
            <div className="text-slate-400">
              Only compliance score transmitted to insurer
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
