import { useState, useRef, useEffect } from 'react';
import { Mic, Square, RotateCcw, Volume2 } from 'lucide-react';
import { useVoiceLoop } from '../hooks/useVoiceLoop';

const STATE_LABEL: Record<string, string> = {
  idle: 'Tap the mic and speak',
  recording: 'Listening… tap to send',
  transcribing: 'Transcribing…',
  thinking: 'Claude Code is working…',
  speaking: 'Speaking…',
};

export function VoicePage() {
  const loop = useVoiceLoop();
  const [textInput, setTextInput] = useState('');
  const [workspaceInput, setWorkspaceInput] = useState('');
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setWorkspaceInput(loop.workspace);
  }, [loop.workspace]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [loop.turns, loop.state]);

  const busy = loop.state !== 'idle';
  const recording = loop.state === 'recording';

  const submitText = async () => {
    const text = textInput.trim();
    if (!text) return;
    setTextInput('');
    await loop.sendText(text);
  };

  return (
    <div className="flex flex-col h-full max-w-3xl mx-auto w-full px-4">
      {/* Header */}
      <div className="flex items-center gap-3 py-4 flex-wrap">
        <h1 className="text-lg font-semibold" style={{ color: 'var(--color-text)' }}>
          Voice
        </h1>
        <span
          className="text-xs px-2 py-1 rounded-lg"
          style={{
            background: 'var(--color-bg-secondary)',
            color: loop.sessionId ? 'var(--color-text-secondary)' : 'var(--color-text-tertiary)',
          }}
        >
          {loop.sessionId ? `session ${loop.sessionId.slice(0, 8)}` : 'no session'}
        </span>
        <div className="flex-1" />
        <input
          value={workspaceInput}
          onChange={(e) => setWorkspaceInput(e.target.value)}
          onBlur={() => loop.setWorkspace(workspaceInput.trim())}
          placeholder="Workspace directory (blank = server cwd)"
          className="text-xs px-3 py-2 rounded-lg outline-none w-72"
          style={{
            background: 'var(--color-bg-secondary)',
            color: 'var(--color-text)',
            border: '1px solid var(--color-border)',
          }}
        />
        <button
          onClick={loop.newSession}
          className="flex items-center gap-1.5 text-xs px-3 py-2 rounded-lg cursor-pointer"
          style={{ background: 'var(--color-bg-secondary)', color: 'var(--color-text-secondary)' }}
          title="Start a fresh Claude Code session"
        >
          <RotateCcw size={12} />
          New session
        </button>
      </div>

      {/* Warnings */}
      {!loop.sttAvailable && (
        <div
          className="text-xs px-3 py-2 rounded-lg mb-2"
          style={{ background: 'var(--color-bg-secondary)', color: 'var(--color-text-tertiary)' }}
        >
          Speech-to-text backend unavailable — you can still type below.
        </div>
      )}
      {!loop.ttsAvailable && (
        <div
          className="text-xs px-3 py-2 rounded-lg mb-2"
          style={{ background: 'var(--color-bg-secondary)', color: 'var(--color-text-tertiary)' }}
        >
          TTS backend unavailable — replies will be text-only. Is the Supertonic daemon running?
        </div>
      )}
      {loop.error && (
        <div
          className="text-xs px-3 py-2 rounded-lg mb-2"
          style={{ background: 'var(--color-error)', color: 'white', opacity: 0.9 }}
        >
          {loop.error}
        </div>
      )}

      {/* Transcript */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto py-2 space-y-3">
        {loop.turns.length === 0 && (
          <div
            className="text-sm text-center mt-16"
            style={{ color: 'var(--color-text-tertiary)' }}
          >
            Speak an instruction and Claude Code will run it in your workspace,
            then read the result back to you.
          </div>
        )}
        {loop.turns.map((turn, i) => (
          <div key={i} className={`flex ${turn.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className="max-w-[85%] px-4 py-2.5 rounded-2xl text-sm whitespace-pre-wrap"
              style={
                turn.role === 'user'
                  ? { background: 'var(--color-accent)', color: 'white' }
                  : {
                      background: 'var(--color-bg-secondary)',
                      color: turn.isError ? 'var(--color-error)' : 'var(--color-text)',
                    }
              }
            >
              {turn.text}
              {turn.audioUrl && (
                <button
                  onClick={() => new Audio(turn.audioUrl).play()}
                  className="ml-2 inline-flex align-middle cursor-pointer"
                  style={{ color: 'var(--color-text-tertiary)' }}
                  title="Replay"
                >
                  <Volume2 size={14} />
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Controls */}
      <div className="flex flex-col items-center gap-3 py-6">
        <button
          onClick={loop.state === 'speaking' ? loop.interrupt : loop.handleMicClick}
          disabled={loop.state === 'transcribing' || loop.state === 'thinking'}
          className="w-20 h-20 rounded-full flex items-center justify-center transition-all cursor-pointer"
          style={{
            background: recording
              ? 'var(--color-error)'
              : loop.state === 'thinking'
                ? 'var(--color-bg-tertiary)'
                : 'var(--color-accent)',
            color: 'white',
            opacity: loop.state === 'transcribing' || loop.state === 'thinking' ? 0.5 : 1,
            animation:
              recording || loop.state === 'thinking' ? 'pulse 1.5s ease-in-out infinite' : 'none',
          }}
          title={STATE_LABEL[loop.state]}
        >
          {recording || loop.state === 'speaking' ? <Square size={28} /> : <Mic size={28} />}
        </button>
        <div className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
          {STATE_LABEL[loop.state]}
        </div>

        {/* Typed fallback (Wispr Flow friendly) */}
        <div className="flex w-full gap-2">
          <input
            value={textInput}
            onChange={(e) => setTextInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                submitText();
              }
            }}
            disabled={busy}
            placeholder="Or type / dictate here and press Enter…"
            className="flex-1 text-sm px-4 py-2.5 rounded-xl outline-none"
            style={{
              background: 'var(--color-bg-secondary)',
              color: 'var(--color-text)',
              border: '1px solid var(--color-border)',
              opacity: busy ? 0.5 : 1,
            }}
          />
        </div>
      </div>
    </div>
  );
}
