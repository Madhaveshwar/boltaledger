import { useMemo } from "react";
import { LuCircleCheck, LuCircleDashed, LuInfo } from "react-icons/lu";
import { api } from "../lib/api";
import { emitLedgerChange, useLocal } from "../lib/bus";
import { useAuth } from "../lib/auth";
import { browserSpeechSupported } from "../lib/speech";
import { Link } from "../lib/router";
import { VoicePanel, type VoiceAdapter } from "../ui/VoicePanel";

const EXAMPLES: [string, string[]][] = [
  ["English", ["Add 500 rupees credit to Ramesh", "Ramesh paid 300 rupees", "How much does Ramesh owe?", "Show Sita's transaction history", "How much did I collect today?", "Show this month's outstanding payments"]],
  ["Hinglish", ["Ramesh ki 500 rupees udhaar likho", "Sita ne 200 jama kiye", "Ramesh ka baaki kitna hai?"]],
  ["Tanglish", ["Ramesh ki 500 rupees udhaar add cheyyi", "Sita 200 rupees ichindi", "Ramesh total balance entha?"]],
  ["हिन्दी / తెలుగు", ["रमेश की 500 रुपये उधार लिखो", "రమేష్ కి 500 రూపాయలు అప్పు రాయి"]],
];

export function VoicePage() {
  const { profile, caps } = useAuth();
  const [langId, setLangId] = useLocal<string>("bolta.voicelang", profile?.language === "hi" ? "hi" : profile?.language === "te" ? "te" : "en");
  const [spokenYes] = useLocal<boolean>("bolta.spokenYes", false);
  const adapter: VoiceAdapter = useMemo(() => ({
    interpret: (t, l, ctx, vc) => api.interpret(t, l, ctx, vc),
    confirm: (id, _s, dup) => api.confirm(id, dup),
    cancel: async (id) => (await api.cancel(id)).reply,
  }), []);
  const cloud = profile?.transcription === "cloud" && !!caps?.cloud_transcription;
  return (
    <div className="page voice-page">
      <div className="page-head"><div><h2>Voice Assistant</h2><p className="muted">Speak or type. Nothing is saved until you press Confirm.</p></div></div>
      <div className="voice-grid">
        <VoicePanel adapter={adapter} langId={langId} onLangChange={setLangId} voiceReplies={profile?.voice_replies ?? true} rate={profile?.voice_rate ?? 1}
          mode={cloud ? "cloud" : "browser"} voiceConfirm={spokenYes} serverTts={!!caps?.tts?.available} onSaved={emitLedgerChange}
          suggestions={["Add 500 rupees credit to Ramesh", "How much did I collect today?", "Show this month's outstanding payments"]} />
        <aside className="voice-side">
          <section className="card tight"><h4>Try saying</h4>
            {EXAMPLES.map(([h, list]) => <div key={h} className="ex"><small>{h}</small><ul>{list.map((x) => <li key={x}>“{x}”</li>)}</ul></div>)}
          </section>
          <section className="card tight"><h4>How this is set up</h4>
            <ul className="status-list">
              <li>{caps?.ai_provider === "gemini" ? <LuCircleCheck className="ok" /> : <LuCircleDashed />}<div><b>Understanding: {caps?.ai_label ?? "…"}</b><small>{caps?.ai_provider === "gemini" ? "Gemini reads your request on the server; amounts and customers are still validated before saving." : "No AI key configured, so a built-in rule-based parser handles the supported commands. Set GEMINI_API_KEY for free-form requests."}</small></div></li>
              <li>{cloud ? <LuCircleCheck className="ok" /> : <LuCircleDashed />}<div><b>Speech: {cloud ? "Cloud transcription" : browserSpeechSupported ? "Browser microphone" : "Typing only"}</b><small>{cloud ? "Recordings are sent to your server's Whisper integration." : browserSpeechSupported ? "Uses your browser's speech recognition (Chrome / Edge work best; it may send audio to the browser vendor)." : "This browser has no speech recognition. Typing works the same."}</small></div></li>
            </ul>
            <p className="muted small"><LuInfo className="inl" /> Change voice replies and speed in <Link to="/app/settings#voice" className="link">Settings</Link>.</p>
          </section>
        </aside>
      </div>
    </div>
  );
}
