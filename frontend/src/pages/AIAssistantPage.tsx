import React, { useEffect, useRef, useState } from 'react';
import { Send, Sparkles, Plus, ShieldCheck, Zap, Clock } from 'lucide-react';
import { api } from '../lib/api';
import { ChatMsg } from '../types';

interface AIAssistantPageProps {
  initialPrompt?: string | null;
  onClearInitial?: () => void;
}

const SUGGESTED_PROMPTS = [
  'Summarize my complete financial history across all months',
  'Which merchants and categories drive most of my spending?',
  'List all transactions from my earliest recorded month',
  'Give me a practical plan to increase my monthly savings rate',
];

export const AIAssistantPage: React.FC<AIAssistantPageProps> = ({ initialPrompt, onClearInitial }) => {
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [sessionId, setSessionId] = useState<string>(() => `session_${Date.now()}`);
  const [statusNote, setStatusNote] = useState<string>('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const consumedInitialRef = useRef<string | null>(null);

  useEffect(() => {
    api
      .request<{ messages: ChatMsg[] }>('/ai/chat/history?limit=30')
      .then((res) => {
        const list = res.messages || [];
        if (list.length > 0) {
          setMessages(list);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const sendMessage = async (text?: string) => {
    const prompt = (text ?? input).trim();
    if (!prompt || sending) return;

    const userMsg: ChatMsg = { role: 'user', content: prompt, timestamp: new Date().toISOString() };
    const assistantMsg: ChatMsg = { role: 'assistant', content: '', timestamp: new Date().toISOString() };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    if (!text) setInput('');
    setSending(true);
    setStatusNote('');

    let assembled = '';
    const t0 = performance.now();

    try {
      await api.streamChat(
        prompt,
        sessionId,
        (meta: any) => {
          if (meta?.session_id) setSessionId(meta.session_id);
        },
        (delta) => {
          assembled += delta;
          setMessages((prev) => {
            const copy = [...prev];
            copy[copy.length - 1] = { ...copy[copy.length - 1], content: assembled };
            return copy;
          });
        },
        () => {
          const elapsed = ((performance.now() - t0) / 1000).toFixed(2);
          setStatusNote(`Answered in ${elapsed}s using your full ledger`);
        },
      );
    } catch (err: any) {
      setMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = {
          ...copy[copy.length - 1],
          content: err?.message || 'Unable to reach your AI Financial Advisor right now. Please try again.',
        };
        return copy;
      });
    } finally {
      setSending(false);
    }
  };

  useEffect(() => {
    if (initialPrompt && initialPrompt !== consumedInitialRef.current) {
      consumedInitialRef.current = initialPrompt;
      onClearInitial?.();
      sendMessage(initialPrompt);
    }
  }, [initialPrompt]);

  const startNewChat = () => {
    setMessages([]);
    setSessionId(`session_${Date.now()}`);
    setStatusNote('');
  };

  return (
    <div className="max-w-5xl mx-auto h-[calc(100vh-145px)] flex flex-col gap-4 animate-fade-in">
      {/* Header Banner */}
      <div className="wealth-card p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-[#6366F1] to-[#4338CA] text-white flex items-center justify-center shadow-lg shadow-indigo-500/25">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-slate-900 dark:text-white tracking-tight">AI Financial Advisor</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Private advisor grounded in your complete transaction history, budgets, recurring bills, and savings goals
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-medium px-3 py-1.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border border-emerald-500/20">
            <ShieldCheck className="w-3.5 h-3.5" /> Full Ledger Access
          </span>
          <button onClick={startNewChat} className="wealth-btn-secondary text-xs flex items-center gap-1.5 py-2 px-3.5">
            <Plus className="w-3.5 h-3.5" /> New Chat
          </button>
        </div>
      </div>

      {/* Chat Transcript Card */}
      <div className="wealth-card flex-1 min-h-0 flex flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-xl mx-auto py-6">
              <div className="w-14 h-14 rounded-[20px] ai-gradient-card text-white flex items-center justify-center mb-4 shadow-xl shadow-indigo-500/25">
                <Sparkles className="w-7 h-7" />
              </div>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white mb-2">
                How can I help with your finances today?
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
                Ask about any month, merchant, category trend, savings rate, or cashflow optimization. Every answer reflects your full account ledger.
              </p>
              <div className="grid sm:grid-cols-2 gap-2.5 w-full">
                {SUGGESTED_PROMPTS.map((q) => (
                  <button
                    key={q}
                    onClick={() => sendMessage(q)}
                    className="text-left p-3.5 rounded-2xl bg-slate-100/80 dark:bg-[#1B1D24] hover:bg-slate-200/80 dark:hover:bg-[#232630] border border-slate-200 dark:border-white/[0.06] text-xs font-medium text-slate-700 dark:text-slate-200 transition flex items-start gap-2.5"
                  >
                    <Zap className="w-3.5 h-3.5 text-indigo-500 dark:text-indigo-400 shrink-0 mt-0.5" />
                    <span>{q}</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, idx) => {
              const isUser = m.role === 'user';
              return (
                <div key={idx} className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
                  <div
                    className={`max-w-[85%] sm:max-w-[78%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                      isUser
                        ? 'bg-gradient-to-br from-[#6366F1] to-[#4F46E5] text-white shadow-md shadow-indigo-500/20 rounded-br-sm'
                        : 'bg-slate-100 dark:bg-[#1B1D24] text-slate-800 dark:text-slate-100 border border-slate-200 dark:border-white/[0.06] rounded-bl-sm'
                    }`}
                  >
                    {m.content || (
                      <span className="inline-flex items-center gap-1.5 text-slate-400 dark:text-slate-400 text-xs">
                        <span className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse" />
                        Reviewing your ledger...
                      </span>
                    )}
                  </div>
                </div>
              );
            })
          )}
          <div ref={bottomRef} />
        </div>

        {/* Composer */}
        <div className="p-4 border-t border-slate-200 dark:border-white/[0.06] bg-slate-50/70 dark:bg-[#121318]">
          {statusNote && (
            <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400 mb-2 px-1">
              <Clock className="w-3 h-3 text-emerald-500" />
              <span>{statusNote}</span>
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="flex items-center gap-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about monthly spending, merchant totals, budgets, or savings goals..."
              className="wealth-input flex-1 rounded-full px-5 py-3 text-sm"
              disabled={sending}
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="w-11 h-11 rounded-full bg-gradient-to-br from-[#6366F1] to-[#4338CA] text-white flex items-center justify-center shadow-lg shadow-indigo-500/25 hover:brightness-110 disabled:opacity-40 transition shrink-0"
              aria-label="Send message"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
