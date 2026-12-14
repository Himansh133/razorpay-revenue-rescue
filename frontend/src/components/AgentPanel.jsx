import React, { useState, useEffect, useRef } from 'react';
import { askAgent, getHealth } from '../api';
import { visitor } from '../preview';
import { TOKENS } from '../tokens';
import {
  Bot,
  Send,
  Sparkles,
  CheckCircle2,
  ExternalLink,
  ChevronRight,
  RefreshCw,
  AlertTriangle,
  Mail,
  MessageSquare
} from 'lucide-react';

export default function AgentPanel({ offline, invoiceId, merchantFloor, onRefresh }) {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      sender: 'agent',
      text: 'How can I help? I can explain an offer, compare payment terms or help you follow up.',
      toolCalls: [],
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [available, setAvailable] = useState(offline ? false : null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    if (offline) return;
    getHealth().then(data => setAvailable(data.deepseek_configured === true))
      .catch(() => setAvailable(false));
  }, [offline]);

  useEffect(() => {
    if (messages.length > 1) messagesEndRef.current?.scrollIntoView({ block: 'nearest' });
  }, [messages, loading]);

  const handleSend = async (textToSend) => {
    const queryText = (textToSend || input).trim();
    if (!available || !queryText || loading) return;

    const userMsg = {
      id: messages.length + '-user',
      sender: 'user',
      text: queryText,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setMessages(prev => [...prev, userMsg]);
    if (!textToSend) setInput('');
    setLoading(true);

    try {
      const conversation = messages.slice(1).filter((msg, index, turns) =>
        !msg.isError && !turns[index + 1]?.isError
      ).slice(-8).map(msg => ({
        role: msg.sender === 'user' ? 'user' : 'assistant',
        content: msg.text.slice(0, visitor ? 1500 : 4000),
      }));
      const res = await askAgent(queryText, invoiceId, merchantFloor, conversation);
      const agentMsg = {
        id: messages.length + '-agent',
        sender: 'agent',
        text: res.final_response || 'Evaluation completed.',
        toolCalls: res.tool_calls_made || [],
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      };
      setMessages(prev => [...prev, agentMsg]);

      // Trigger parent refresh if payment link or outreach was executed
      if (res.tool_calls_made?.some(t => ['create_payment_link', 'send_recovery_message'].includes(t.tool_name)) && onRefresh) {
        onRefresh();
      }
    } catch (err) {
      onRefresh?.();
      setMessages(prev => [
        ...prev,
        {
          id: messages.length + '-err',
          sender: 'agent',
          text: err.message || 'The agent could not respond.',
          isError: true,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        }
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const quickPrompts = visitor ? (invoiceId
    ? ['Explain this offer', 'Compare payment terms', 'Draft a payment reminder']
    : ['What does Revenue Rescue do?', 'Which invoices come first?']
  ) : [
    `What is the best offer for ${invoiceId || 'this invoice'}?`,
    `Explain this offer`,
    `Create Payment Link`,
    `Send Offer via Email + SMS`
  ];

  return (
    <div className={`p-4 md:p-8 ${TOKENS.radius.container} bg-neu-surface ${TOKENS.shadows.extruded} space-y-6 border border-neu transition-neumorphic`}>
      {/* Panel Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-neu pb-4">
        <div className="flex items-center gap-3">
          <div className={`p-3 ${TOKENS.radius.button} ${TOKENS.shadows.extrudedSmall} bg-brand text-on-brand`}>
            <Bot size={24} />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-xl font-semibold font-display text-neu-primary tracking-tight">
                Recovery agent
              </h2>
            </div>
            <p className="text-sm text-neu-secondary" role="status">
              {available === null ? 'Checking availability…' : available
                ? (visitor ? 'Ask DeepSeek about the sample data. Keep personal details out of chat.' : 'Compare offers and manage follow-ups')
                : offline ? 'Chat will connect when the server is ready. Explore the sample invoices in the meantime.' : 'Chat is unavailable. You can still explore invoices.'}
            </p>
          </div>
        </div>
      </div>

      {available && <>
      {/* Quick Prompts Bar */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold text-neu-secondary font-display mr-1">
          Quick Prompts:
        </span>
        {quickPrompts.map((prompt, idx) => (
          <button
            key={idx}
            onClick={() => handleSend(prompt)}
            disabled={loading}
            className={`px-3 py-1.5 ${TOKENS.radius.pill} bg-neu-surface ${TOKENS.shadows.extrudedSmall} hover:${TOKENS.shadows.extrudedHover} text-neu-primary font-semibold text-xs font-display flex items-center gap-1 transition-neumorphic active:translate-y-0.5 disabled:opacity-50 ${TOKENS.focus}`}
          >
            <ChevronRight size={13} className="text-brand" />
            {prompt}
          </button>
        ))}
      </div>

      {/* Message History Window */}
      <div className={`p-4 md:p-6 ${TOKENS.radius.inner} ${TOKENS.shadows.insetDeep} bg-neu-base max-h-[420px] overflow-y-auto space-y-4`}>
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.sender === 'user' ? 'items-end' : 'items-start'} space-y-2`}
          >
            <div className="flex items-center gap-2 text-xs font-semibold text-neu-secondary font-mono px-1">
              <span>{msg.sender === 'user' ? 'You' : (msg.isError ? 'Service notice' : 'Recovery agent')}</span>
              <span>•</span>
              <span>{msg.timestamp}</span>
            </div>

            <div
              className={`max-w-[90%] md:max-w-[80%] p-4 ${TOKENS.radius.button} text-sm font-medium leading-relaxed font-sans ${
                msg.sender === 'user'
                  ? `bg-brand text-on-brand ${TOKENS.shadows.extrudedSmall}`
                  : msg.isError
                  ? `bg-red-950/20 text-red-400 border border-red-500/30 ${TOKENS.shadows.insetSmall}`
                  : `bg-neu-surface text-neu-primary ${TOKENS.shadows.extrudedSmall}`
              }`}
            >
              <div className="whitespace-pre-wrap break-words">{msg.text}</div>

              {/* Tool Execution Trace Box */}
              {msg.toolCalls && msg.toolCalls.length > 0 && (
                <details open={msg.toolCalls.some(call => call.result?.payment_link_url || call.result?.error)}
                  className="mt-4 pt-3 border-t border-neu space-y-2">
                  <summary className="text-xs font-semibold text-brand cursor-pointer">
                    View details ({msg.toolCalls.length})
                  </summary>
                  <div className="space-y-2">
                    {msg.toolCalls.map((tCall, tIdx) => (
                      <div
                        key={tIdx}
                        className={`p-2.5 ${TOKENS.radius.inner} ${TOKENS.shadows.insetSmall} bg-neu-base text-xs space-y-1`}
                      >
                        <div className="flex items-center justify-between font-mono font-semibold text-neu-primary">
                          <span className="flex items-center gap-1 text-brand">
                            <CheckCircle2 size={13} className="text-recovered" /> {tCall.tool_name}
                          </span>
                          <span className="text-xs text-neu-secondary">Tool #{tIdx + 1}</span>
                        </div>
                        {tCall.input && (
                          <div className="font-mono text-xs text-neu-secondary truncate">
                            Input: {JSON.stringify(tCall.input)}
                          </div>
                        )}
                        {tCall.result?.payment_link_url && tCall.result?.status === 'success' && (
                          <div className="pt-1 flex items-center justify-between font-mono text-xs text-recovered font-semibold">
                            <span>Razorpay Payment Link Generated</span>
                            <a
                              href={tCall.result.payment_link_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-brand underline flex items-center gap-1"
                            >
                              Open <ExternalLink size={12} />
                            </a>
                          </div>
                        )}
                        {tCall.tool_name === 'send_recovery_message' && tCall.result?.status === 'success' && (
                          <div className="pt-1 flex items-center justify-between font-mono text-xs text-recovered font-semibold">
                            <span className="flex items-center gap-1"><Mail size={12} /> <MessageSquare size={12} /> Outreach Dispatched</span>
                            <span className="text-emerald-500 font-semibold ">Processed</span>
                          </div>
                        )}
                        {tCall.result?.status === 'error' && (
                          <div className="pt-1 text-red-500 font-mono text-xs font-semibold flex items-center gap-1">
                            <AlertTriangle size={12} /> {tCall.result.error || 'Execution Error'}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </details>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-3 p-3 text-xs font-semibold text-brand font-display ">
            <div className={`p-2 ${TOKENS.radius.pill} bg-neu-surface ${TOKENS.shadows.extrudedSmall}`}>
              <Sparkles size={16} className="animate-spin text-brand" />
            </div>
            <span>Waiting for a reply…</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Form */}
      <div className="flex items-center gap-3">
        <input
          type="text" maxLength={visitor ? 2000 : undefined}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={loading}
          aria-label="Ask the recovery agent" placeholder={invoiceId ? 'Ask about this invoice' : 'Ask about Revenue Rescue'}
          className={`min-w-0 flex-1 px-3 py-3.5 ${TOKENS.radius.button} bg-neu-input ${TOKENS.shadows.inset} text-neu-primary font-medium text-sm placeholder:text-neu-secondary ${TOKENS.focus} transition-neumorphic`}
        />
        <button
          onClick={() => handleSend()}
          disabled={loading || !input.trim()}
          className={`px-3 sm:px-6 py-3.5 ${TOKENS.radius.button} bg-brand text-on-brand font-semibold text-sm font-display ${TOKENS.shadows.extrudedSmall} hover:bg-brand-hover transition-neumorphic active:translate-y-0.5 flex items-center gap-2 disabled:opacity-50 ${TOKENS.focus}`}
        >
          {loading ? (
            <RefreshCw size={18} className="animate-spin" />
          ) : (
            <>
              <Send size={18} />
              <span className="sr-only sm:not-sr-only">Ask agent</span>
            </>
          )}
        </button>
      </div>
      </>}
    </div>
  );
}
