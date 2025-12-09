import React, { useState, useRef, useEffect } from "react";
import { Send, ThumbsUp, ThumbsDown } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { sendChat, sendFeedback, ChatMessage } from "../lib/api";

export function ChatArea({ domain, token }: any) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId] = useState(() => Math.random().toString(36).substring(7));
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMsg: ChatMessage = { role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      // Optimistic Update
      setMessages((prev) => [...prev, { role: "assistant", content: "..." }]);

      await sendChat(sessionId, userMsg.content, token, domain, (text) => {
        setMessages((prev) => {
          const newMsgs = [...prev];
          newMsgs[newMsgs.length - 1] = {
            role: "assistant",
            content: text,
            metadata: { domain },
          };
          return newMsgs;
        });
      });
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Error: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col h-screen bg-slate-50">
      {/* Header */}
      <div className="p-4 border-b bg-white shadow-sm flex justify-between items-center">
        <h2 className="text-lg font-semibold capitalize text-slate-800">
          {domain} Workspace
        </h2>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex ${
              msg.role === "user" ? "justify-end" : "justify-start"
            }`}
          >
            <div
              className={`max-w-2xl p-4 rounded-xl shadow-sm ${
                msg.role === "user"
                  ? "bg-brand-600 text-white"
                  : "bg-white border border-slate-200 text-slate-800"
              }`}
            >
              <ReactMarkdown className="prose text-sm">
                {msg.content}
              </ReactMarkdown>

              {/* Metadata & Feedback (Only for Assistant) */}
              {msg.role === "assistant" && !loading && (
                <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between">
                  <span className="text-xs text-slate-400">
                    Source: {msg.metadata?.domain || "General"}
                  </span>
                  <div className="flex gap-2">
                    <button
                      onClick={() => sendFeedback(sessionId, 1)}
                      className="p-1 hover:text-green-600 text-slate-400"
                    >
                      <ThumbsUp size={14} />
                    </button>
                    <button
                      onClick={() => sendFeedback(sessionId, -1)}
                      className="p-1 hover:text-red-600 text-slate-400"
                    >
                      <ThumbsDown size={14} />
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="p-4 bg-white border-t">
        <div className="max-w-4xl mx-auto flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            placeholder={`Ask the ${domain} expert...`}
            className="flex-1 p-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500"
            disabled={loading}
          />
          <button
            onClick={handleSend}
            disabled={loading}
            className="p-3 bg-brand-600 text-white rounded-lg hover:bg-brand-700 disabled:opacity-50"
          >
            <Send size={20} />
          </button>
        </div>
      </div>
    </div>
  );
}
