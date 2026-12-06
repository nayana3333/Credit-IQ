import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Send } from "lucide-react";

import { api, setAuthToken } from "../api";

const chips = ["Why was this decided?", "How do the two models compare?", "What could lower the risk?", "Explain the main factors"];

const SOURCE_NOTE = {
  local: "Rule-based answer from the stored decision",
  llm: "Language model answer, limited to the stored decision",
};

export default function Assistant() {
  const [params] = useSearchParams();
  const applicationId = params.get("application_id");
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    setMessages([
      {
        role: "assistant",
        content: applicationId
          ? `I have application #${applicationId} loaded. Ask me why it was decided, how the two models compare, or what could lower the risk.`
          : "Open an application and choose 'Ask the advisor' so I can explain that decision.",
        time: new Date(),
      },
    ]);
  }, [applicationId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const send = async (text = input) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    const next = [...messages, { role: "user", content: trimmed, time: new Date() }];
    setMessages(next);
    setInput("");
    setLoading(true);
    const token = localStorage.getItem("token");
    if (token) setAuthToken(token);
    try {
      const { data } = await api.post("/assistant/chat", {
        message: trimmed,
        application_id: applicationId ? Number(applicationId) : null,
        conversation_history: next.slice(1).map(({ role, content }) => ({ role, content })),
      });
      setMessages((current) => [...current, { role: "assistant", content: data.reply, source: data.source, time: new Date() }]);
    } catch (err) {
      const reason = err.response?.data?.error || "I could not reach the advisor. Please try again in a moment.";
      setMessages((current) => [...current, { role: "assistant", content: reason, time: new Date() }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-9rem)] flex-col overflow-hidden rounded-lg border border-[#E5E5E5] bg-white shadow-[0_1px_2px_rgba(17,17,17,0.04)]">
      <header className="border-b border-[#E5E5E5] p-5">
        <h1 className="text-xl font-semibold text-[#111111]">Advisor</h1>
        <p className="text-sm text-[#737373]">Explains one application's decision in plain language. It can explain the models' output but cannot change it.</p>
        {applicationId && <p className="mt-3 rounded-lg border border-[#C7D8F8] bg-[#EAF0FD] px-3 py-2 text-sm font-semibold text-[#2554C7]">Application #{applicationId} loaded</p>}
      </header>

      <main className="flex-1 space-y-4 overflow-y-auto bg-[#FFFCF7] p-5">
        {messages.map((message, index) => (
          <div key={`${message.time}-${index}`} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[78%] rounded-lg px-4 py-3 text-sm shadow-[0_1px_2px_rgba(17,17,17,0.04)] ${message.role === "user" ? "bg-[#2554C7] text-white" : "border border-[#E5E5E5] bg-white text-[#262626]"}`}>
              <p className="whitespace-pre-line">{message.content}</p>
              {message.source && <p className="mt-2 text-[11px] text-[#737373]">{SOURCE_NOTE[message.source]}</p>}
            </div>
          </div>
        ))}
        {loading && <div className="w-fit rounded-lg border border-[#E5E5E5] bg-white px-4 py-3 text-sm text-[#737373]">Thinking...</div>}
        <div ref={bottomRef} />
      </main>

      <footer className="border-t border-[#E5E5E5] p-4">
        <div className="mb-3 flex flex-wrap gap-2">
          {chips.map((chip) => (
            <button key={chip} onClick={() => send(chip)} disabled={!applicationId} className="rounded-full border border-[#E5E5E5] px-3 py-1.5 text-xs font-semibold text-[#525252] hover:border-[#2554C7] hover:text-[#2554C7] disabled:opacity-40">{chip}</button>
          ))}
        </div>
        <div className="flex gap-3">
          <input value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} maxLength={1000} placeholder="Ask about this decision..." className="flex-1 rounded-lg border border-[#E5E5E5] px-4 py-3 text-sm outline-none focus:border-[#2554C7] focus:ring-2 focus:ring-[#EAF0FD]" />
          <button onClick={() => send()} disabled={loading} aria-label="Send" className="rounded-lg bg-[#2554C7] px-4 py-3 text-white transition hover:bg-[#1E429F] disabled:opacity-50"><Send className="h-4 w-4" /></button>
        </div>
      </footer>
    </div>
  );
}
